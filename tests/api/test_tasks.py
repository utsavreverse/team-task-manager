from httpx import AsyncClient
import pytest
from uuid import uuid4


@pytest.mark.asyncio
@pytest.mark.healthcheck
async def test_create_task_admin(client: AsyncClient, admin_headers: dict):
    """Test task creation by an admin."""
    response = await client.post(
        "/tasks/",
        headers=admin_headers,
        json={
            "title": "Admin Task",
            "description": "Created by admin",
            "due_date": "2026-12-30T12:00:00+00:00",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Admin Task"
    assert "id" in data


@pytest.mark.asyncio
async def test_create_task_member_denied(client: AsyncClient, member_headers: dict):
    """Test that a member cannot create a task."""
    response = await client.post(
        "/tasks/",
        headers=member_headers,
        json={"title": "Member Task", "due_date": "2026-12-30T12:00:00+00:00"},
    )
    assert response.status_code == 403


@pytest.mark.asyncio
@pytest.mark.healthcheck
async def test_get_tasks_authenticated(client: AsyncClient, member_headers: dict):
    """Test fetching tasks as an authenticated user."""
    response = await client.get("/tasks/", headers=member_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_get_tasks_admin(client: AsyncClient, admin_headers: dict):
    """Test fetching tasks as an admin (covers else branch)."""
    response = await client.get("/tasks/", headers=admin_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
@pytest.mark.healthcheck
async def test_get_assigned_tasks(
    client: AsyncClient, admin_headers: dict, member_user
):
    """Test fetching tasks assigned by the admin."""
    # Create task
    task_res = await client.post(
        "/tasks/",
        headers=admin_headers,
        json={"title": "T1", "due_date": "2026-12-30T12:00:00+00:00"},
    )
    t_id = task_res.json()["id"]
    # Assign task
    await client.patch(
        f"/tasks/{t_id}/assign",
        headers=admin_headers,
        json={"assignee_ids": [str(member_user.id)]},
    )

    response = await client.get("/tasks/assigned", headers=admin_headers)
    assert response.status_code == 200
    assert any(t["id"] == t_id for t in response.json())


@pytest.mark.asyncio
async def test_update_task_not_found(client: AsyncClient, admin_headers: dict):
    """Test updating a non-existent task."""
    response = await client.patch(
        f"/tasks/{uuid4()}", headers=admin_headers, json={"status": "completed"}
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_update_task_member_unassigned(
    client: AsyncClient, admin_headers: dict, member_headers: dict
):
    """Test that a member cannot update a task they are not assigned to."""
    task_res = await client.post(
        "/tasks/",
        headers=admin_headers,
        json={"title": "T2", "due_date": "2026-12-30T12:00:00+00:00"},
    )
    t_id = task_res.json()["id"]
    response = await client.patch(
        f"/tasks/{t_id}", headers=member_headers, json={"status": "completed"}
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Not enough permissions to update this task"


@pytest.mark.asyncio
async def test_update_task_member_restricted_status(
    client: AsyncClient, admin_headers: dict, member_headers: dict, member_user
):
    """Test that a member cannot set restricted status values."""
    task_res = await client.post(
        "/tasks/",
        headers=admin_headers,
        json={"title": "T3", "due_date": "2026-12-30T12:00:00+00:00"},
    )
    t_id = task_res.json()["id"]
    await client.patch(
        f"/tasks/{t_id}/assign",
        headers=admin_headers,
        json={"assignee_ids": [str(member_user.id)]},
    )

    response = await client.patch(
        f"/tasks/{t_id}", headers=member_headers, json={"status": "approved"}
    )
    assert response.status_code == 403
    assert "cannot set task status to" in response.json()["detail"]


@pytest.mark.asyncio
async def test_update_task_member_restricted_fields(
    client: AsyncClient, admin_headers: dict, member_headers: dict, member_user
):
    """Test that a member cannot update restricted fields."""
    task_res = await client.post(
        "/tasks/",
        headers=admin_headers,
        json={"title": "T4", "due_date": "2026-12-30T12:00:00+00:00"},
    )
    t_id = task_res.json()["id"]
    await client.patch(
        f"/tasks/{t_id}/assign",
        headers=admin_headers,
        json={"assignee_ids": [str(member_user.id)]},
    )

    response = await client.patch(
        f"/tasks/{t_id}", headers=member_headers, json={"title": "New Title"}
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "You can only update the status of the task."


@pytest.mark.asyncio
@pytest.mark.healthcheck
async def test_assign_task_by_admin(
    client: AsyncClient, admin_headers: dict, member_user
):
    """Test assigning a task to a user by an admin."""
    task_res = await client.post(
        "/tasks/",
        headers=admin_headers,
        json={"title": "T5", "due_date": "2026-12-30T12:00:00+00:00"},
    )
    t_id = task_res.json()["id"]

    response = await client.patch(
        f"/tasks/{t_id}/assign",
        headers=admin_headers,
        json={"assignee_ids": [str(member_user.id)]},
    )

    assert response.status_code == 200
    assert len(response.json()["assignments"]) == 1
    assert response.json()["assignments"][0]["user_id"] == str(member_user.id)


@pytest.mark.asyncio
async def test_assign_task_not_found(
    client: AsyncClient, admin_headers: dict, member_user
):
    """Test assigning a task that does not exist."""
    response = await client.patch(
        f"/tasks/{uuid4()}/assign",
        headers=admin_headers,
        json={"assignee_ids": [str(member_user.id)]},
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_assign_task_user_not_found(client: AsyncClient, admin_headers: dict):
    """Test assigning a task to a user that does not exist."""
    task_res = await client.post(
        "/tasks/",
        headers=admin_headers,
        json={"title": "T5", "due_date": "2026-12-30T12:00:00+00:00"},
    )
    response = await client.patch(
        f"/tasks/{task_res.json()['id']}/assign",
        headers=admin_headers,
        json={"assignee_ids": [str(uuid4())]},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "One or more target users not found"


@pytest.mark.asyncio
@pytest.mark.healthcheck
async def test_unassign_task(client: AsyncClient, admin_headers: dict, member_user):
    """Test unassigning a user from a task."""
    task_res = await client.post(
        "/tasks/",
        headers=admin_headers,
        json={"title": "T6", "due_date": "2026-12-30T12:00:00+00:00"},
    )
    t_id = task_res.json()["id"]
    await client.patch(
        f"/tasks/{t_id}/assign",
        headers=admin_headers,
        json={"assignee_ids": [str(member_user.id)]},
    )

    # Successful unassignment
    unassign_res = await client.patch(
        f"/tasks/{t_id}/unassign",
        headers=admin_headers,
        json={"assignee_ids": [str(member_user.id)]},
    )
    assert unassign_res.status_code == 200
    assert len(unassign_res.json()["assignments"]) == 0

    # Try removing someone not assigned
    unassign_err = await client.patch(
        f"/tasks/{t_id}/unassign",
        headers=admin_headers,
        json={"assignee_ids": [str(member_user.id)]},
    )
    assert unassign_err.status_code == 400
    assert "not currently assigned" in unassign_err.json()["detail"]


@pytest.mark.asyncio
async def test_unassign_task_not_found(
    client: AsyncClient, admin_headers: dict, member_user
):
    """Test unassigning from a task that does not exist."""
    response = await client.patch(
        f"/tasks/{uuid4()}/unassign",
        headers=admin_headers,
        json={"assignee_ids": [str(member_user.id)]},
    )
    assert response.status_code == 404


@pytest.mark.asyncio
@pytest.mark.healthcheck
async def test_delete_task(client: AsyncClient, admin_headers: dict):
    """Test deleting a task."""
    task_res = await client.post(
        "/tasks/",
        headers=admin_headers,
        json={"title": "T7", "due_date": "2026-12-30T12:00:00+00:00"},
    )
    t_id = task_res.json()["id"]

    # Delete success
    del_res = await client.delete(f"/tasks/{t_id}", headers=admin_headers)
    assert del_res.status_code == 204

    # Delete not found
    del_err = await client.delete(f"/tasks/{t_id}", headers=admin_headers)
    assert del_err.status_code == 404


@pytest.mark.asyncio
@pytest.mark.healthcheck
async def test_update_task_status_as_admin(client: AsyncClient, admin_headers: dict):
    """Test updating task status as an admin."""
    create_res = await client.post(
        "/tasks/",
        headers=admin_headers,
        json={"title": "Status Task", "due_date": "2026-12-30T12:00:00+00:00"},
    )
    task_id = create_res.json()["id"]

    update_res = await client.patch(
        f"/tasks/{task_id}", headers=admin_headers, json={"status": "completed"}
    )
    assert update_res.status_code == 200
    assert update_res.json()["status"] == "completed"
