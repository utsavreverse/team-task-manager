from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
import json
import redis.asyncio as redis
from sqlalchemy import case
from sqlmodel import select, func
from sqlmodel.ext.asyncio.session import AsyncSession
import structlog
import time

from src.api.dependencies import require_auth_admin
from src.core.config import get_settings
from src.db.session import get_db
from src.models.task import Task, Status
from src.models.user import User

# Load settings
settings = get_settings()

# Initialize structlog logger for structured logging
logger = structlog.get_logger()

# Create the API router for system endpoints
router = APIRouter(prefix="/system", tags=["system"])

# To track app uptime
START_TIME = time.time()

# Initialize Redis globally to reuse the connection pool across requests
redis_client = redis.from_url(
    str(settings.REDIS_URL), encoding="utf-8", decode_responses=True, socket_timeout=2
)


@router.get("/health")
async def health_check(session: AsyncSession = Depends(get_db)):
    """
    Check the health of the API, Database, and Redis.
    """

    health = {"status": "healthy", "details": {}}

    # Database Check
    try:
        await session.exec(select(1))
        health["details"]["database"] = "up"
    except Exception as e:
        logger.error("Database health check failed", error=str(e))
        health["status"] = "unhealthy"
        health["details"]["database"] = "down"

    # Redis Check
    try:
        await redis_client.ping()
        health["details"]["redis"] = "up"
    except Exception as e:
        logger.error("Redis health check failed", error=str(e))
        health["status"] = "unhealthy"
        health["details"]["redis"] = "down"

    # API Check
    try:
        # Check the latest API test results stored in Redis to determine API health
        raw = await redis_client.get(str(settings.REDIS_KEY_HEALTH))

        if raw:
            # If we have test results, parse them and determine API health based on the status and age of the results
            tests_status = json.loads(raw)
            health["details"]["api_tests"] = tests_status
            status_check = tests_status.get("status")
            last_run_at = tests_status.get("last_run_at")

            # If the latest test run did not pass, mark API as unhealthy
            if status_check != "pass":
                health["status"] = "unhealthy"

            # If the latest test run is too old, mark API as unhealthy due to stale results
            if last_run_at:
                dt = datetime.fromisoformat(last_run_at)
                age = datetime.now(timezone.utc) - dt
                if age > settings.HEALTH_TESTS_MAX_AGE:
                    health["details"]["api_tests"]["stale"] = True

        # If we don't have any test results, we can't determine API health, so we mark it as unknown
        else:
            health["details"]["api_tests"] = {"status": "unknown"}

    # If there's an error reading from Redis, log the error and mark API health as unknown
    except Exception as e:
        logger.error("Failed to read API test health from Redis", error=str(e))
        health["details"]["api_tests"] = {"status": "unknown"}

    # Checking whether health status is healthy or unhealthy
    if health["status"] == "unhealthy":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=health
        )

    return health


@router.get("/metrics")
async def get_metrics(
    session: AsyncSession = Depends(get_db), admin: User = Depends(require_auth_admin)
):
    """
    Get system metrics. Only accessible by admins.
    """

    # User Count
    user_count = (await session.exec(select(func.count(User.id)))).one()

    # Task Counts (Optimized into a single query to prevent sequential blocking)
    task_stmt = select(
        func.count(Task.id).label("total"),
        func.coalesce(
            func.sum(case((Task.status == Status.pending, 1), else_=0)), 0
        ).label("pending"),
        func.coalesce(
            func.sum(case((Task.status == Status.completed, 1), else_=0)), 0
        ).label("completed"),
    )
    task_result = await session.exec(task_stmt)
    task_metrics = task_result.one()

    # Uptime
    uptime_seconds = time.time() - START_TIME

    return {
        "total_users": user_count,
        "total_tasks": int(task_metrics.total),
        "pending_tasks": int(task_metrics.pending),
        "completed_tasks": int(task_metrics.completed),
        "uptime_seconds": round(uptime_seconds, 2),
        "uptime_human": f"{round(uptime_seconds / 3600, 2)} hours",
    }
