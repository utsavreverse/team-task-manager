from fastapi import Request
from fastapi.responses import JSONResponse
import structlog

# Initialize structlog logger for structured logging
logger = structlog.get_logger()


async def global_exception_handler(request: Request, exc: Exception):
    """
    Catch any unhandled exceptions traversing up the middleware stack,
    log the full traceback using structlog, and return a sanitized 500 error
    to the client so we never expose internal system logic.
    """
    # exc_info=exc ensures structlog grabs the full traceback and formats it
    logger.error("Unhandled Exception Caught", exc_info=exc, path=request.url.path)

    # but also ensure to send just internal server error to the user
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal Server Error"},
    )
