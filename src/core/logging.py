import logging
import sys

import structlog

from src.core.config import get_settings

settings = get_settings()


def setup_logging():
    """
    Configure structlog for the application.
    Uses JSON formatting in production, and human-readable formatting in development.
    """
    # Define processors that apply to all logs
    shared_processors = [
        structlog.contextvars.merge_contextvars,  # Merge context variables (like request_id)
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),  # ISO 8601 timestamps
        structlog.processors.StackInfoRenderer(),  # Render stack traces if present
    ]

    # Choose the renderer based on environment
    if settings.ENVIRONMENT.lower() == "production":
        processors = shared_processors + [
            structlog.processors.format_exc_info,  # Format exception into a string for JSON
            structlog.processors.JSONRenderer(),
        ]
    else:
        processors = shared_processors + [
            structlog.dev.ConsoleRenderer(
                colors=True
            )  # Console renderer handles exceptions prettily on its own
        ]

    # Configure structlog
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Configure standard logging library to use structlog
    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=logging.INFO)
