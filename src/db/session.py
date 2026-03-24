from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlmodel.ext.asyncio.session import AsyncSession
from typing import AsyncGenerator


# importing setting module
from src.core.config import get_settings

# creating instance of settings
settings = get_settings()

# setting up async engine
engine = create_async_engine(
    url=str(settings.DATABASE_URL),
    echo=settings.DEBUG,  # so that each sql query will get logged
)

# creating session collection, this will return new session on requirements
async_session_maker = async_sessionmaker(
    bind=engine, class_=AsyncSession, expire_on_commit=False
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    This session generator will return an async session
    """
    async with async_session_maker() as crr_session:
        yield crr_session
