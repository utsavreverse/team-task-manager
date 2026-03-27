from datetime import timedelta
from celery import Celery
from celery.schedules import crontab
from celery.signals import setup_logging as celery_setup_logging

from src.core.config import get_settings
from src.core.logging import setup_logging


settings = get_settings()


@celery_setup_logging.connect
def configure_celery_logging(**kwargs):
    """
    Hook into Celery's logging setup configuration to enforce
    the exact same structlog formatting and log file destinations
    used by the main FastAPI application.
    """
    setup_logging()


# Configuring Celery
celery_app = Celery(
    "team_tasks",
    broker=str(settings.REDIS_URL),
    backend=str(settings.REDIS_URL),
    # Pre-register our tasks file so Celery knows about them
    include=["src.worker.tasks"],
)

# For robust serialization
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)

celery_app.conf.beat_schedule = {
    "morning-task-digest": {
        "task": "tasks.send_daily_digest",
        "schedule": crontab(hour=5, minute=0),  # Runs at 5:00 AM UTC (10:30 AM IST)
    },
    "cleanup-revoked-tokens": {
        "task": "tasks.cleanup_revoked_tokens",
        "schedule": crontab(
            hour=6, minute=30
        ),  # Runs daily at 6:30 PM UTC (12:00 AM IST)
    },
    "api-health-status": {
        "task": "tasks.api_health_status",
        "schedule": timedelta(minutes=5),  # Runs every 5 minutes
    },
}
