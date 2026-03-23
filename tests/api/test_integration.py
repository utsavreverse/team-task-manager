import pytest
from httpx import AsyncClient
from sqlmodel import select
from src.models.user import User, Role
from sqlalchemy.ext.asyncio import AsyncSession

@pytest.mark.asyncio
async def test_full_user_and_task_lifecycle(client: AsyncClient, db_session: AsyncSession, mock_celery):
    """
    End-to-end integration test simulating a full real-world scenario.
    """
    
    # 1. Admin Registers
    admin_data = {
        "email": "superadmin@example.com",
        "password": "SuperSecurePass123!"
    }
    reg_res = await client.post("/auth/register", json=admin_data)
    assert reg_res.status_code == 200
    
    # Elevate this user to admin for testing purposes
    stmt = select(User).where(User.email == admin_data["email"])
    result = await db_session.execute(stmt)
    user = result.scalar_one()
    user.role = Role.admin
    db_session.add(user)
    await db_session.commit()
    
    # 2. Admin Logs in
    login_res = await client.post("/auth/login", data={"username": admin_data["email"], "password": admin_data["password"]})
    assert login_res.status_code == 200
    admin_token = login_res.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    
    # 3. Admin creates a member user
    member_data = {
        "email": "newmember@example.com",
        "password": "MemberSecurePass123!"
    }
    # Note: Currently open registration is allowed, so any user can register.
    # But let's assume registration is the way to create more users.
    reg_mem_res = await client.post("/auth/register", json=member_data)
    assert reg_mem_res.status_code == 200
    member_id = reg_mem_res.json()["id"]
    
    # 4. Admin creates a Task
    task_data = {
        "title": "Integration Task",
        "description": "Integration test description",
        "due_date": "2026-12-31T23:59:59+00:00"
    }
    task_res = await client.post("/tasks/", headers=admin_headers, json=task_data)
    assert task_res.status_code == 201
    task_id = task_res.json()["id"]
    
    # 5. Admin assigns task to member
    # This should trigger the assignment email mock
    assign_res = await client.patch(
        f"/tasks/{task_id}/assign",
        headers=admin_headers,
        json={"assignee_ids": [member_id]}
    )
    assert assign_res.status_code == 200
    # Verify Celery mock was called for the email
    assert mock_celery.called
    
    # 6. Member logs in
    mem_login_res = await client.post("/auth/login", data={"username": member_data["email"], "password": member_data["password"]})
    assert mem_login_res.status_code == 200
    member_token = mem_login_res.json()["access_token"]
    member_headers = {"Authorization": f"Bearer {member_token}"}
    
    # 7. Member updates task status
    # This should trigger an audit log entry
    update_res = await client.patch(
        f"/tasks/{task_id}",
        headers=member_headers,
        json={"status": "completed"}
    )
    assert update_res.status_code == 200
    assert update_res.json()["status"] == "completed"
    
    # 8. Admin checks system metrics
    metrics_res = await client.get("/system/metrics", headers=admin_headers)
    assert metrics_res.status_code == 200
    metrics = metrics_res.json()
    assert metrics["total_users"] >= 2
    assert metrics["total_tasks"] >= 1
    
    # 9. Verify health check
    health_res = await client.get("/system/health")
    assert health_res.status_code == 200
    assert health_res.json()["status"] == "healthy"
