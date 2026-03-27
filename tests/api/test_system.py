from httpx import AsyncClient
import pytest


@pytest.mark.asyncio
@pytest.mark.healthcheck
async def test_health_check(client: AsyncClient):
    """Test system health check endpoint."""
    response = await client.get("/system/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "database" in data["details"]
    assert "redis" in data["details"]


@pytest.mark.asyncio
@pytest.mark.healthcheck
async def test_metrics_admin(client: AsyncClient, admin_headers: dict):
    """Test system metrics endpoint as an admin."""
    response = await client.get("/system/metrics", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    assert "total_users" in data
    assert "total_tasks" in data
    assert "uptime_seconds" in data


@pytest.mark.asyncio
async def test_metrics_member_denied(client: AsyncClient, member_headers: dict):
    """Test that a regular member cannot access metrics."""
    response = await client.get("/system/metrics", headers=member_headers)
    assert response.status_code == 403
