from httpx import AsyncClient
from uuid import uuid4
import pytest


@pytest.mark.asyncio
@pytest.mark.healthcheck
async def test_register_user(client: AsyncClient):
    """Test successful user registration."""

    test_email = f"test_{uuid4()}@example.com"
    response = await client.post(
        "/auth/register",
        json={f"email": test_email, "password": "StrongPassword123!"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == test_email
    assert "id" in data
    assert data["role"] == "member"


@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient):
    """Test registration with an email that already exists."""
    await client.post(
        "/auth/register",
        json={"email": "duplicate@example.com", "password": "StrongPassword123!"},
    )
    response = await client.post(
        "/auth/register",
        json={"email": "duplicate@example.com", "password": "StrongPassword123!"},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
@pytest.mark.healthcheck
async def test_login_success(client: AsyncClient):
    """Test successful login and token issuance."""

    email = f"login_{uuid4()}@example.com"
    password = "StrongPassword123!"
    await client.post("/auth/register", json={"email": email, "password": password})

    response = await client.post(
        "/auth/login", data={"username": email, "password": password}
    )
    assert response.status_code == 200
    assert "access_token" in response.json()


@pytest.mark.asyncio
async def test_login_invalid_credentials(client: AsyncClient):
    """Test login with incorrect password."""

    email = "wrongpass@example.com"
    await client.post(
        "/auth/register", json={"email": email, "password": "StrongPassword123!"}
    )

    response = await client.post(
        "/auth/login", data={"username": email, "password": "WrongPassword!"}
    )
    assert response.status_code == 401


@pytest.mark.asyncio
@pytest.mark.healthcheck
async def test_refresh_token_success(client: AsyncClient):
    """Test successful token refresh."""

    email = f"refresh_{uuid4()}@example.com"
    password = "StrongPassword123!"
    await client.post("/auth/register", json={"email": email, "password": password})

    login_res = await client.post(
        "/auth/login", data={"username": email, "password": password}
    )
    refresh_token = login_res.json()["refresh_token"]

    refresh_res = await client.post(
        "/auth/refresh",
        data={"grant_type": "refresh_token", "refresh_token": refresh_token},
    )
    assert refresh_res.status_code == 200
    assert "access_token" in refresh_res.json()
    assert "refresh_token" in refresh_res.json()


@pytest.mark.asyncio
async def test_refresh_token_invalid(client: AsyncClient):
    """Test token refresh with an invalid token."""
    refresh_res = await client.post(
        "/auth/refresh",
        data={"grant_type": "refresh_token", "refresh_token": "invalid.jwt.token"},
    )
    assert refresh_res.status_code == 401


@pytest.mark.asyncio
@pytest.mark.healthcheck
async def test_logout_success(client: AsyncClient):
    """Test successful logout and token revocation."""

    email = f"logout_{uuid4()}@example.com"
    password = "StrongPassword123!"
    await client.post("/auth/register", json={"email": email, "password": password})

    login_res = await client.post(
        "/auth/login", data={"username": email, "password": password}
    )
    refresh_token = login_res.json()["refresh_token"]

    logout_res = await client.post("/auth/logout", data={"token": refresh_token})
    assert logout_res.status_code == 204

    # Refresh should fail now
    refresh_res = await client.post(
        "/auth/refresh",
        data={"grant_type": "refresh_token", "refresh_token": refresh_token},
    )
    assert refresh_res.status_code == 401


@pytest.mark.asyncio
async def test_logout_invalid(client: AsyncClient):
    """Test logout with an invalid token."""
    logout_res = await client.post("/auth/logout", data={"token": "invalid.jwt.token"})
    assert logout_res.status_code == 401
