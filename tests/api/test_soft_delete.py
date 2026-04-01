from httpx import AsyncClient
import pytest
from src.models.user import User, Role
from src.core.security import create_access_token
from sqlmodel import select

@pytest.mark.asyncio
async def test_soft_delete_user_success(client: AsyncClient, admin_headers: dict, member_user: User, db_session):
    """Test that a user can be soft-deleted and their email is anonymized."""
    user_id = member_user.id
    original_email = member_user.email

    # Soft delete the user
    response = await client.delete(f"/users/{user_id}", headers=admin_headers)
    assert response.status_code == 204

    # Verify in DB
    # We need to refresh/re-fetch because db_session might be stale or handled differently in client
    result = await db_session.exec(select(User).where(User.id == user_id))
    db_user = result.first()
    assert db_user.is_deleted is True
    assert db_user.email.startswith("deleted_")
    assert original_email in db_user.email

    # Try to login with the deleted user (should fail)
    login_response = await client.post(
        "/auth/login", data={"username": original_email, "password": "MemberPass123!"}
    )
    assert login_response.status_code == 401
    assert login_response.json()["detail"] == "Incorrect email or password"

@pytest.mark.asyncio
async def test_register_after_soft_delete(client: AsyncClient, admin_headers: dict, db_session):
    """Test that a deleted email can be reused for a new registration."""
    email = "reusable@example.com"
    password = "StrongPassword123!"

    # 1. Register
    await client.post("/auth/register", json={"email": email, "password": password})
    
    # Get user id
    result = await db_session.exec(select(User).where(User.email == email))
    user = result.first()
    user_id = user.id

    # 2. Soft delete
    await client.delete(f"/users/{user_id}", headers=admin_headers)

    # 3. Register again with same email
    response = await client.post("/auth/register", json={"email": email, "password": password})
    assert response.status_code == 200
    assert response.json()["email"] == email
    assert response.json()["id"] != str(user_id)

@pytest.mark.asyncio
async def test_get_current_user_deleted(client: AsyncClient, admin_headers: dict, member_user: User, member_token: str):
    """Test that an active token for a user that gets deleted becomes invalid."""
    user_id = member_user.id
    headers = {"Authorization": f"Bearer {member_token}"}

    # Verify token works
    resp = await client.get("/tasks/", headers=headers)
    assert resp.status_code == 200

    # Soft delete the user
    await client.delete(f"/users/{user_id}", headers=admin_headers)

    # Verify token now fails
    resp = await client.get("/tasks/", headers=headers)
    assert resp.status_code == 401
    assert resp.json()["detail"] == "User not found"

@pytest.mark.asyncio
async def test_assign_task_to_deleted_user(client: AsyncClient, admin_headers: dict, member_user: User, db_session, admin_user: User):
    """Test that a task cannot be assigned to a soft-deleted user."""
    # Create a task
    from src.models.task import Task
    task = Task(title="Test Task", description="Test Desc", created_by_id=admin_user.id)
    db_session.add(task)
    await db_session.commit()
    await db_session.refresh(task)

    # Soft delete the user
    await client.delete(f"/users/{member_user.id}", headers=admin_headers)

    # Try to assign the task to the deleted user
    response = await client.patch(
        f"/tasks/{task.id}/assign",
        json={"assignee_ids": [str(member_user.id)]},
        headers=admin_headers
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "One or more target users not found"

@pytest.mark.asyncio
async def test_assign_role_to_deleted_user(client: AsyncClient, admin_headers: dict, member_user: User):
    """Test that role cannot be updated for a soft-deleted user."""
    # Soft delete the user
    await client.delete(f"/users/{member_user.id}", headers=admin_headers)

    # Try to update their role
    response = await client.patch(
        f"/users/role/{member_user.id}",
        json={"role": "manager"},
        headers=admin_headers
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "User not found"

@pytest.mark.asyncio
async def test_user_read_schema_includes_is_deleted(client: AsyncClient, admin_headers: dict, member_user: User):
    """Test that UserRead schema includes is_deleted field."""
    # Use assign_role or any endpoint that returns UserRead
    # Actually, we can just check any user response
    # Let's use a Dummy register or something, or better, the admin can't list users yet?
    # Actually we can use the register endpoint response
    email = "schematest@example.com"
    response = await client.post("/auth/register", json={"email": email, "password": "StrongPassword123!"})
    assert response.status_code == 200
    data = response.json()
    assert "is_deleted" in data
    assert data["is_deleted"] is False
