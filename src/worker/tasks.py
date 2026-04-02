import asyncio
from datetime import datetime
from jinja2 import Template
from pydantic import EmailStr
from sqlalchemy.sql import func
from sqlmodel import select, func, delete, or_, col
from sqlmodel.ext.asyncio.session import AsyncSession
import structlog
from uuid import UUID
from zoneinfo import ZoneInfo

from src.core.config import get_settings
from src.core.health_check import main as run_health_check
from src.db.session import engine
from src.models.audit import Audit
from src.models.task import Task, Status
from src.models.task_assignment import TaskAssignment
from src.models.token import Token as DBToken
from src.models.user import User
from src.utils import send_email
from src.worker.celery_app import celery_app

# Load settings
settings = get_settings()

# Initialize structlog logger for structured logging
logger = structlog.get_logger()


async def _create_audit_sync(
    task_id: str, user_id: str, previous_status: str | None, new_status: str
):
    """To write entries inside of the audit table"""

    # Create a new audit log entry with the provided details and commit it to the database
    async with AsyncSession(engine) as session:
        audit = Audit(
            user_id=UUID(user_id),
            task_id=UUID(task_id),
            previous_status=Status(previous_status) if previous_status else None,
            new_status=Status(new_status),
        )
        session.add(audit)
        await session.commit()


@celery_app.task(name="tasks.create_audit_log_entry", bind=True, max_retries=3)
def create_audit_log_entry(
    self, user_id: str, task_id: str, previous_status: str | None, new_status: str
):
    """
    Background job to create an audit log.
    It catches exceptions and retries up to 3 times.
    """
    try:
        # Log the start of the task execution with relevant details for better traceability
        logger.info("Executing audit log background task", task_id=task_id)

        # Run the celerty task to create an audit log entry in the database with the provided details
        asyncio.run(_create_audit_sync(task_id, user_id, previous_status, new_status))

        return "Audit log entry created successfully."

    except Exception as exc:
        # Log the error with relevant details to help with debugging and monitoring
        logger.error("Failed to create a log, retrying ...", error=str(exc))

        raise self.retry(
            exc=exc, countdown=5
        )  # Retry the task after a delay of 5 seconds in case of failure


@celery_app.task(name="tasks.send_task_assignment_email", bind=True, max_retries=3)
def send_task_assignment_email(
    self,
    assignee_email: EmailStr,
    assigner_email: EmailStr,
    task_name: str,
    due_date: str,
    description: str,
):
    """
    Background job to send an HTML email to the assignee using a direct Jinja2 Template.
    It catches exceptions and retries up to 3 times.
    """
    try:
        # Locate and read the HTML file as a string
        template_path = settings.TASK_TEMPLATE_PATH

        with open(template_path, "r", encoding="utf-8") as file:
            html_string = file.read()

        # Parse the ISO string back into a datetime object before timezone conversion
        parsed_date = datetime.fromisoformat(due_date)
        ist_due_date = parsed_date.astimezone(ZoneInfo("Asia/Kolkata"))
        formatted_date = ist_due_date.strftime("%d %B, %Y at %I:%M %p")

        template = Template(html_string)
        html_content = template.render(
            assigner_email=assigner_email,
            task_name=task_name,
            due_date=formatted_date,
            description=description or "No description provided.",
        )

        # Create Email Message
        send_email(
            subject="A New Task Assigned!",
            recipient=assignee_email,
            html_content=html_content,
            text_content=f"Task {task_name} has been assigned to you. Due: {formatted_date}",
        )
        return f"Email successfully sent to {assignee_email}."

    except Exception as exc:
        logger.error("Failed to send email, retrying...", error=str(exc))
        raise self.retry(exc=exc, countdown=3)


async def _get_digest_data():
    async with AsyncSession(engine) as session:
        # Get today's date in IST
        today_ist = datetime.now(ZoneInfo("Asia/Kolkata")).date()

        # Join Task, TaskAssignment, and User to find tasks due today for each assignee
        query = (
            select(Task, User.email)
            .join(TaskAssignment, Task.id == TaskAssignment.task_id)
            .join(User, TaskAssignment.user_id == User.id)
            .where(func.date(func.timezone("Asia/Kolkata", Task.due_date)) == today_ist)
        )

        # Execute the query and return the results as a list of tuples
        result = await session.exec(query)
        logger.info("Retrieved digest data", count=len(result.all()))

        return result.all()


@celery_app.task(name="tasks.send_daily_digest")
def send_daily_digest():
    """Scheduled task to send daily summaries to users."""
    try:
        logger.info("Generating daily task digests")

        # Fetch tasks
        data = asyncio.run(_get_digest_data())

        # If there are no tasks due today, log the information and return early to avoid sending unnecessary emails
        if not data:
            logger.info("No tasks due today.")
            return "No tasks due today."

        # Group data by user email
        user_tasks = {}
        for task, email in data:
            if email not in user_tasks:
                user_tasks[email] = []

            # Convert the due date to IST and format it for display in the email
            ist_due = task.due_date.astimezone(ZoneInfo("Asia/Kolkata"))
            user_tasks[email].append(
                {
                    "title": task.title,
                    "description": task.description,
                    "due_time": ist_due.strftime("%I:%M %p"),
                }
            )

        # Render and send
        with open(settings.TASK_DIGEST_TEMPLATE_PATH, "r") as f:
            template = Template(f.read())

        # Get today's date in IST and format it for display in the email
        today_str = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%d %B, %Y")

        # Iterate over each user and their corresponding tasks, and send the email
        for email, tasks in user_tasks.items():
            html = template.render(date=today_str, tasks=tasks)
            send_email(
                f"Your Task Digest for {today_str}",
                email,
                html,
                "Please enable HTML in your email client to view this email.",
            )
            logger.info(f"Digest sent to {email}")

        return f"Daily digest successfully sent to {len(user_tasks)} users."

    except Exception as exc:
        logger.error("Daily digest failed", error=str(exc))

        return "Failed to send daily digest."


async def _cleanup_revoked_tokens_sync():
    """To delete revoked tokens from the database"""

    # Create a new database session, execute a delete query to remove revoked tokens or tokens that have expired,
    async with AsyncSession(engine) as session:
        stmt = delete(DBToken).where(
            or_(DBToken.revoked_status == True, col(DBToken.expires_at) < func.now())
        )
        result = await session.exec(stmt)
        deleted_count = result.rowcount
        await session.commit()

        return deleted_count


@celery_app.task(name="tasks.cleanup_revoked_tokens", bind=True, max_retries=3)
def cleanup_revoked_tokens(self):
    """
    Background job to delete revoked tokens from the database.
    """

    try:
        logger.info("Executing token cleanup background task")
        deleted_count = asyncio.run(_cleanup_revoked_tokens_sync())
        return f"Successfully cleaned up {deleted_count} revoked tokens."

    except Exception as exc:
        logger.error("Failed to clean up revoked tokens, retrying ...", error=str(exc))
        raise self.retry(exc=exc, countdown=60)


@celery_app.task(name="tasks.api_health_status", bind=True, max_retries=3)
def api_health_status(self):
    """
    Background job to check the health status of the API.
    """

    try:
        logger.info("Executing API health status check")

        # Run the health check function and get the return code
        return_code = run_health_check()

        # If the return code is 0, it means the API is healthy
        if return_code == 0:
            logger.info("API health check passed")
            return "API is healthy."

        else:
            logger.warning("API health check failed")
            return "API health check failed."

    except Exception as exc:
        logger.error("Failed to check API health status, retrying ...", error=str(exc))

        raise self.retry(exc=exc, countdown=60)


@celery_app.task(name="tasks.send_temporary_password_email", bind=True, max_retries=3)
def send_temporary_password_email(self, email: str, raw_password: str):
    """
    Background job to send an HTML email containing a temporary password.
    It catches exceptions and retries up to 3 times.
    """

    try:
        # Locate and read the HTML file as a string, render it with the temporary password
        template_path = settings.RESET_PASSWORD_TEMPLATE_PATH

        with open(template_path, "r", encoding="utf-8") as file:
            html_string = file.read()

        template = Template(html_string)
        html_content = template.render(password=raw_password)

        # Create Email Message and send the email to the user with the temporary password
        send_email(
            subject="Your Temporary Password",
            recipient=email,
            html_content=html_content,
            text_content=f"Your temporary password is: {raw_password}. Please login and change it immediately.",
        )
        logger.info(f"Temporary password email successfully sent", recipient=email)
        return f"Temporary password email successfully sent to {email}."

    except Exception as exc:
        logger.error(
            "Failed to send temporary password email, retrying...",
            error=str(exc),
            recipient=email,
        )

        raise self.retry(exc=exc, countdown=3)
