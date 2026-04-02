from httpx import AsyncClient
import pytest
import pytest_asyncio
from uuid import uuid4

from src.core.security import get_password_hash, create_access_token
from src.models.user import User, Role


@pytest_asyncio.fixture(scope="function")
async def manager_user(db_session) -> User:
    """Creating a manager user."""
    user = User(
        email="manager@example.com",
        hashed_password=get_password_hash("ManagerPass123!"),
        role=Role.manager,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
def manager_headers(manager_user: User) -> dict:
    """Generate auth headers for the manager user."""
    token = create_access_token(subject=manager_user.id)
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
@pytest.mark.healthcheck
async def test_admin_delete_user(client: AsyncClient, admin_headers: dict, member_user):
    """Test that an admin can delete a user."""
    response = await client.delete(f"/users/{member_user.id}", headers=admin_headers)
    assert response.status_code == 204


@pytest.mark.asyncio
async def test_member_cannot_delete_user(
    client: AsyncClient, member_headers: dict, admin_user
):
    """Test that a regular member cannot call delete users endpoint due to dependency."""
    response = await client.delete(f"/users/{admin_user.id}", headers=member_headers)
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_delete_user_not_found(client: AsyncClient, admin_headers: dict):
    """Test deleting a user that does not exist."""
    response = await client.delete(f"/users/{uuid4()}", headers=admin_headers)
    assert response.status_code == 404
    assert response.json()["detail"] == "User not found"


@pytest.mark.asyncio
async def test_delete_self(client: AsyncClient, admin_headers: dict, admin_user):
    """Test that an admin/manager cannot delete their own account."""
    response = await client.delete(f"/users/{admin_user.id}", headers=admin_headers)
    assert response.status_code == 400
    assert (
        response.json()["detail"] == "Admins/Managers cannot delete their own account"
    )


@pytest.mark.asyncio
async def test_manager_cannot_delete_admin(
    client: AsyncClient, manager_headers: dict, admin_user
):
    """Test that a manager cannot delete an admin user."""
    response = await client.delete(f"/users/{admin_user.id}", headers=manager_headers)
    assert response.status_code == 403
    assert (
        response.json()["detail"]
        == "Not have the enough permission to perform this action"
    )


@pytest.mark.asyncio
@pytest.mark.healthcheck
async def test_assign_role_success(
    client: AsyncClient, admin_headers: dict, member_user
):
    """Test that an admin can successfully change a user's role."""
    response = await client.patch(
        f"/users/role/{member_user.id}", headers=admin_headers, json={"role": "manager"}
    )
    assert response.status_code == 200
    assert response.json()["role"] == "manager"


@pytest.mark.asyncio
async def test_assign_role_not_found(client: AsyncClient, admin_headers: dict):
    """Test assigning a role to a user that does not exist."""
    response = await client.patch(
        f"/users/role/{uuid4()}", headers=admin_headers, json={"role": "manager"}
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_assign_role_self(client: AsyncClient, admin_headers: dict, admin_user):
    """Test that an admin/manager cannot change their own role."""
    response = await client.patch(
        f"/users/role/{admin_user.id}", headers=admin_headers, json={"role": "member"}
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "You cannot change your own role"


@pytest.mark.asyncio
async def test_manager_cannot_grant_admin(
    client: AsyncClient, manager_headers: dict, member_user
):
    """Test that a manager cannot grant admin privileges to another user."""
    response = await client.patch(
        f"/users/role/{member_user.id}", headers=manager_headers, json={"role": "admin"}
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Managers cannot grant Admin privileges"


@pytest.mark.asyncio
async def test_manager_cannot_modify_admin(
    client: AsyncClient, manager_headers: dict, admin_user
):
    """Test that a manager cannot modify an admin user."""
    response = await client.patch(
        f"/users/role/{admin_user.id}", headers=manager_headers, json={"role": "member"}
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Managers cannot modify Admin accounts"


@pytest.mark.asyncio
@pytest.mark.healthcheck
async def test_reset_password_success(client: AsyncClient, member_headers: dict):
    """Test successful password reset."""
    response = await client.post(
        "/users/reset-password",
        headers=member_headers,
        json={"old_password": "MemberPass123!", "new_password": "NewStrong!Pass123"},
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Password updated successfully"


@pytest.mark.asyncio
async def test_reset_password_incorrect_old(client: AsyncClient, member_headers: dict):
    """Test password reset with incorrect old password."""
    response = await client.post(
        "/users/reset-password",
        headers=member_headers,
        json={"old_password": "WrongPassword123!", "new_password": "NewStrong!Pass123"},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Incorrect old password"


@pytest.mark.asyncio
async def test_reset_password_weak_new(client: AsyncClient, member_headers: dict):
    """Test password reset with weak new password."""
    response = await client.post(
        "/users/reset-password",
        headers=member_headers,
        json={"old_password": "MemberPass123!", "new_password": "weak"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
@pytest.mark.healthcheck
async def test_forgot_password_success(client: AsyncClient, member_user, mock_celery):
    """Test forgot password with valid email queues celery task."""
    response = await client.post(
        "/users/forgot-password", json={"email": member_user.email}
    )
    assert response.status_code == 202
    assert "temporary password has been sent" in response.json()["message"]
    mock_celery.assert_called()


@pytest.mark.asyncio
async def test_forgot_password_not_found(client: AsyncClient, mock_celery):
    """Test forgot password with invalid email returns 202 but does not queue task."""
    mock_celery.reset_mock()
    response = await client.post(
        "/users/forgot-password", json={"email": "nonexistent@example.com"}
    )
    assert response.status_code == 202
    assert "temporary password has been sent" in response.json()["message"]
    mock_celery.assert_not_called()
