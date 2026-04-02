import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import structlog
import sys
import os

from src.core.config import get_settings

# Load settings
settings = get_settings()


def setup_logging():
    """
    Configure structlog to multiplex logs.
    Terminal gets colored output in dev (JSON in prod).
    The file /app/logs/api_permanent.log ALWAYS gets JSON.
    """
    # Make sure the logs directory exists inside the container
    log_dir = Path(settings.LOGGING_PATH)
    os.makedirs(log_dir, exist_ok=True)

    # Define processors that apply to ALL logs (No renderers here!)
    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    # Configure structlog to pass dictionaries to the standard logging module
    structlog.configure(
        processors=shared_processors
        + [structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    # Create the Formatter for the Console (Docker Desktop)
    if settings.ENVIRONMENT.lower() == "production":
        console_formatter = structlog.stdlib.ProcessorFormatter(
            processor=structlog.processors.JSONRenderer(),
        )
    else:
        console_formatter = structlog.stdlib.ProcessorFormatter(
            processor=structlog.dev.ConsoleRenderer(colors=True),
        )

    # Create the Formatter for the File (Always JSON for easy searching later)
    file_formatter = structlog.stdlib.ProcessorFormatter(
        processor=structlog.processors.JSONRenderer(),
    )

    # Set up the Handlers
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(console_formatter)

    # Use RotatingFileHandler instead of standard FileHandler
    file_handler = RotatingFileHandler(
        filename=str(log_dir / settings.LOGGING_FILE_NAME),
        maxBytes=10 * 1024 * 1024,  # Rotates when the file hits 10 Megabytes
        backupCount=5,  # Keeps a maximum of 5 old log files
        encoding="utf-8",
        delay=True,
    )
    file_handler.setFormatter(file_formatter)

    # Attach handlers to the root logger
    root_logger = logging.getLogger()
    root_logger.handlers.clear()  # Clear any default handlers
    root_logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper()))
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    # Edit the third-party loggers to force them through our structlog root
    intercept_loggers = [
        "uvicorn",
        "uvicorn.error",
        "sqlalchemy.engine.Engine",
        "sqlalchemy.pool",
    ]

    for logger_name in intercept_loggers:
        third_party_logger = logging.getLogger(logger_name)
        third_party_logger.handlers.clear()  # Strip their default plain-text handlers
        third_party_logger.propagate = True  # Send the raw data up to our root logger

    # Completely silence Uvicorn's access logs (since your main.py middleware handles it better!)
    logging.getLogger("uvicorn.access").handlers.clear()
    logging.getLogger("uvicorn.access").propagate = False
