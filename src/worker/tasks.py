import asyncio
from uuid import UUID
from datetime import datetime, timezone
import structlog
import smtplib
from email.message import EmailMessage
import ssl
from zoneinfo import ZoneInfo
from jinja2 import Template
from sqlmodel.ext.asyncio.session import AsyncSession
from pydantic import EmailStr

from src.worker.celery_app import celery_app
from src.db.session import engine
from src.models.audit import Audit
from src.models.task import Status
from src.core.config import get_settings

settings = get_settings()

logger = structlog.get_logger()


async def _create_audit_sync(
    task_id: str, user_id: str, previous_status: str | None, new_status: str
):
    """To write entries inside of the audit table"""
    async with AsyncSession(engine) as session:
        audit = Audit(
            user_id=UUID(user_id),
            task_id=UUID(task_id),
            previous_status=Status(previous_status) if previous_status else None,
            new_status=Status(new_status),
            timestamp=datetime.now(timezone.utc),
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
        logger.info("Executing audit log background task", task_id=task_id)
        asyncio.run(_create_audit_sync(task_id, user_id, previous_status, new_status))

    except Exception as exc:
        logger.error("Failed to create a log, retrying ...", error=str(exc))
        raise self.retry(exc=exc, countdown=5)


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

        # Convert the time to IST
        ist_due_date = due_date.astimezone(ZoneInfo("Asia/Kolkata"))
        formatted_date = ist_due_date.strftime("%d %B, %Y at %I:%M %p")

        template = Template(html_string)
        html_content = template.render(
            assignee_email=assigner_email,
            task_name=task_name,
            due_date=formatted_date,
            description=description or "No description provided.",
        )

        # Create Email Message
        msg = EmailMessage()
        msg["Subject"] = "A New Task Assigned!"
        msg["From"] = str(settings.SMTP_EMAIL)
        msg["To"] = assignee_email

        # Set the plain-text fallback, then attach the rich HTML
        msg.set_content(f"Task {task_name} has been assigned to you. Due: {due_date}")
        msg.add_alternative(html_content, subtype="html")

        # Connect to Server and Send
        logger.info(f"Connecting to {settings.SMTP_SERVER}:{settings.SMTP_PORT}...")
        context = ssl.create_default_context()

        with smtplib.SMTP(settings.SMTP_SERVER, settings.SMTP_PORT) as server:
            server.starttls(context=context)
            server.login(settings.SMTP_EMAIL, settings.SMTP_PASSWORD)
            server.send_message(msg)

        logger.info("The email has been sent successfully.")

    except Exception as exc:
        logger.error("Failed to send email, retrying...", error=str(exc))
        raise self.retry(exc=exc, countdown=3)
