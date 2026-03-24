from fastapi_limiter import FastAPILimiter
import redis.asyncio as redis

from src.core.config import get_settings


settings = get_settings()


async def init_rate_limiter() -> None:
    """
    This function initializes the FastAPILimiter with a Redis connection.
    It should be called during the application startup to ensure that the
    rate limiter is ready to handle incoming requests.
    """

    redis_conn = redis.from_url(
        str(settings.REDIS_URL),
        encoding="utf-8",
        decode_responses=True,
    )

    await FastAPILimiter.init(redis_conn)
