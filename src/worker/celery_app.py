from celery import Celery
from src.core.config import get_settings

from celery.signals import setup_logging as celery_setup_logging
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

# Optional but recommended configuration for robust serialization
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)
