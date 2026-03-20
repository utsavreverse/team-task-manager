import time
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import case
from sqlmodel import select, func
from sqlmodel.ext.asyncio.session import AsyncSession
import redis.asyncio as redis
import structlog

from src.db.session import get_session
from src.api.dependencies import require_admin
from src.models.user import User
from src.models.task import Task, Status
from src.core.config import get_settings

settings = get_settings()
logger = structlog.get_logger()
router = APIRouter(prefix="/system", tags=["system"])

# To track app uptime
START_TIME = time.time()

# Initialize Redis globally to reuse the connection pool across requests
redis_client = redis.from_url(
    str(settings.REDIS_URL), encoding="utf-8", decode_responses=True, socket_timeout=2
)


@router.get("/health")
async def health_check(session: AsyncSession = Depends(get_session)):
    """
    Check the health of the API, Database, and Redis.
    """

    health = {"status": "healthy", "details": {}}

    # Database Check
    try:
        await session.execute(select(1))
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

    if health["status"] == "unhealthy":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=health
        )

    return health


@router.get("/metrics")
async def get_metrics(
    session: AsyncSession = Depends(get_session), admin: User = Depends(require_admin)
):
    """
    Get system metrics. Only accessible by admins.
    """
    
    # User Count
    user_count = (await session.execute(select(func.count(User.id)))).scalar()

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
    task_result = await session.execute(task_stmt)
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
