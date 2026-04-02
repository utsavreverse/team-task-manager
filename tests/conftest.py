import asyncio
from httpx import ASGITransport, AsyncClient
import os
import pytest
import pytest_asyncio
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch


def pytest_configure(config):
    # Ignore known structlog warning emitted when ConsoleRenderer + format_exc_info are both active.
    config.addinivalue_line(
        "filterwarnings",
        "ignore:Remove `format_exc_info` from your processor chain if you want pretty exceptions.",
    )


# Set logging path to a local directory for tests to avoid PermissionError in /app/logs
os.environ["LOGGING_PATH"] = "logs"

from src.db.session import get_db
from src.main import app
from src.core.security import create_access_token
from src.models.user import User, Role

# The monkeypatch later handles module resolution via strings.
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlmodel import SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession

# In-memory SQLite for testing isolation.
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function")
async def db_engine(monkeypatch):
    """Set up the test database engine and create tables for EACH test."""
    engine = create_async_engine(TEST_DATABASE_URL)

    # Patch the global engine in relevant modules to use the test database
    monkeypatch.setattr("src.db.session.engine", engine)
    monkeypatch.setattr("src.worker.tasks.engine", engine)

    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def db_session(db_engine) -> AsyncGenerator[AsyncSession, None]:
    """Provide a clean database session for each test."""
    async_session = sessionmaker(db_engine, class_=AsyncSession, expire_on_commit=False)
    async with async_session() as session:
        yield session


@pytest_asyncio.fixture(scope="function")
async def client(db_session) -> AsyncGenerator[AsyncClient, None]:
    """Provide an AsyncClient for testing FastAPI endpoints."""

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    # Manually inject the semaphore into the app state for testing.
    app.state.auth_semaphore = asyncio.Semaphore(10)

    # 1 Setup the mock redis
    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value=None)
    mock_redis.set = AsyncMock(return_value=None)
    mock_redis.eval = AsyncMock(return_value=1)
    mock_redis.close = AsyncMock() 

    # Patch the rate limiter initialization BEFORE starting the app
    # This prevents the lifespan from trying to connect to real Redis and crashing
    with patch("src.main.init_rate_limiter", new_callable=AsyncMock):
        
        from fastapi_limiter import FastAPILimiter
        FastAPILimiter.redis = mock_redis
        FastAPILimiter.identifier = AsyncMock(return_value="test-user")
        FastAPILimiter.http_callback = AsyncMock(return_value=None)

        # Mock the redis client in the system API
        import src.api.v1.system
        src.api.v1.system.redis_client = mock_redis

        # Start the client. 
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as ac:
            yield ac

    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function")
async def admin_user(db_session: AsyncSession) -> User:
    """Create an admin user."""
    from src.core.security import get_password_hash

    user = User(
        email="admin@example.com",
        hashed_password=get_password_hash("AdminPass123!"),
        role=Role.admin,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture(scope="function")
async def member_user(db_session: AsyncSession) -> User:
    """Create a regular member user."""
    from src.core.security import get_password_hash

    user = User(
        email="member@example.com",
        hashed_password=get_password_hash("MemberPass123!"),
        role=Role.member,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
def admin_token(admin_user: User) -> str:
    return create_access_token(subject=admin_user.id)


@pytest.fixture
def member_token(member_user: User) -> str:
    return create_access_token(subject=member_user.id)


@pytest.fixture
def admin_headers(admin_token: str) -> dict:
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture
def member_headers(member_token: str) -> dict:
    return {"Authorization": f"Bearer {member_token}"}


@pytest.fixture(autouse=True)
def mock_celery(monkeypatch):
    mock_delay = MagicMock()
    # Mocking all potential background tasks
    monkeypatch.setattr("src.worker.tasks.send_task_assignment_email.delay", mock_delay)
    monkeypatch.setattr("src.worker.tasks.create_audit_log_entry.delay", mock_delay)
    monkeypatch.setattr("src.worker.tasks.send_daily_digest.delay", mock_delay)
    monkeypatch.setattr("src.worker.tasks.send_temporary_password_email.delay", mock_delay)
    return mock_delay
