from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi_limiter import FastAPILimiter
import asyncio
import structlog
import time
import uuid

from src.core.config import get_settings
from src.core.exceptions import global_exception_handler
from src.core.logging import setup_logging
from src.core.rate_limit import init_rate_limiter

from src.api.v1.auth import router as auth_router
from src.api.v1.users import router as users_router
from src.api.v1.tasks import router as tasks_router
from src.api.v1.jobs import router as jobs_router
from src.api.v1.system import router as system_router

logger = structlog.get_logger()
settings = get_settings()


# This will define the lifespan of the application, which is used to initialize
# the rate limiter before the app starts handling requests.
@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_rate_limiter()
    # Initialize the auth semaphore for throttling
    app.state.auth_semaphore = asyncio.Semaphore(settings.AUTH_CONCURRENCY_LIMIT)

    try:
        yield  # The app will run and handle requests until it is shut down

    finally:
        await FastAPILimiter.close()  # Clean up the rate limiter's Redis connection when the app is shutting down


def create_app() -> FastAPI:
    """Initialize the FastAPI application and configure its dependencies."""
    # Run the structlog setup before the app starts handling requests
    setup_logging()

    # Create the FastAPI app instance with metadata and the defined lifespan for startup/shutdown events
    app = FastAPI(
        title=str(settings.PROJECT_NAME),
        version=str(settings.VERSION),
        description=str(settings.DESCRIPTION),
        lifespan=lifespan,
    )

    # Register the exception handler
    app.add_exception_handler(Exception, global_exception_handler)

    # Register routers
    app.include_router(auth_router)
    app.include_router(users_router)
    app.include_router(tasks_router)
    app.include_router(jobs_router)
    app.include_router(system_router)

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        """
        Custom middleware to:
        1. Generate a unique Request ID for every incoming request.
        2. Bind that ID to the structlog context so all subsequent logs include it.
        3. Measure how long the request took to process.
        4. Log the final result of the request.
        5. Inject the Request ID into the response headers.
        """
        # Clear contextvars so data doesn't leak between async requests
        structlog.contextvars.clear_contextvars()

        # Generate and bind the unique ID
        request_id = str(uuid.uuid4())
        structlog.contextvars.bind_contextvars(request_id=request_id)

        # Time the execution
        start_time = time.perf_counter()

        # Add the logger before the request
        logger.info(
            "request_started",
            method=request.method,
            path=request.url.path,
        )

        # Process the request through the rest of the application
        response = await call_next(request)

        # Measure duration
        process_time = time.perf_counter() - start_time
        duration_ms = round(process_time * 1000, 2)  # roundoff to 2 decimal places

        # Inject Header
        response.headers["X-Request-ID"] = request_id

        # Fetch client IP (if available) for logging purposes
        client_ip = request.client.host if request.client else None

        # Log the completed request
        logger.info(
            "request_completed",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=duration_ms,
            client_ip=client_ip,
        )

        return response

    return app


app = create_app()
