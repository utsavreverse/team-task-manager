from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession
from uuid import UUID
from sqlalchemy.orm import selectinload

from src.api.dependencies import get_current_user, require_auth_manager
from src.db.session import get_db
from src.models.task import Task, Status
from src.models.task_assignment import TaskAssignment
from src.models.user import User, Role
from src.schemas.task import TaskCreate, TaskRead, TaskUpdate, TaskAssign
from src.worker.tasks import create_audit_log_entry, send_task_assignment_email

# Create the API router for task endpoints
router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post("/", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
async def create_task(
    task_in: TaskCreate,
    current_user: User = Depends(
        require_auth_manager
    ),  # Only Managers/Admins can create tasks
    db: AsyncSession = Depends(get_db),
):
    """
    This endpoint allows Managers and Admins to create new tasks.
    The `assigned_by_id` field is automatically set to the current user's ID, ensuring that
    the creator of the task is properly recorded, and `assigned_to_id` is by default set to None.
    """

    # Dictionary dump to the Task model and set the assigned by id to current user id
    new_task = Task(**task_in.model_dump(), created_by_id=current_user.id)

    # Add the new task to the database session and commit to save it
    db.add(new_task)
    await db.commit()

    # Refresh the instance to get the generated ID and other default fields
    stmt = (
        select(Task)
        .where(Task.id == new_task.id)
        .options(selectinload(Task.assignments))
    )
    new_task = (await db.exec(stmt)).unique().first()

    return new_task


@router.get("/", response_model=list[TaskRead])
async def list_tasks(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    This endpoint returns a list of tasks based on the role of the current user:
    - If the user is a Member, it returns only the tasks that are assigned to them.
    - If the user is a Manager, return tasks that assigned by them or assigned to them or created by them.
    - If the user is a Admin, it returns all tasks in the system.
    """

    if current_user.role == Role.member:
        # Fetch only tasks where the member has a TaskAssignment associated with it
        stmt = (
            select(Task)
            .where(Task.assignments.any(TaskAssignment.user_id == current_user.id))
            .options(selectinload(Task.assignments))
        )

    elif current_user.role == Role.manager:
        # Fetch tasks where the manager is either the assigner or assignee
        stmt = (
            select(Task)
            .where(
                (Task.assignments.any(TaskAssignment.assigned_by_id == current_user.id))
                | (Task.assignments.any(TaskAssignment.user_id == current_user.id))
                | (Task.created_by_id == current_user.id)
            )
            .options(selectinload(Task.assignments))
        )

    else:
        # Admins can see all tasks
        stmt = select(Task).options(selectinload(Task.assignments))

    # Execute the query and return the results
    result = await db.exec(stmt)
    return result.unique().all()


@router.get("/assigned", response_model=list[TaskRead])
async def list_assigned_tasks(
    current_user: User = Depends(require_auth_manager),
    db: AsyncSession = Depends(get_db),
):
    """
    This endpoint allows Managers and Admins to see the tasks they have assigned
    to other users.
    """

    # Managers/Admins see tasks they assigned to other people
    stmt = (
        select(Task)
        .where(Task.assignments.any(TaskAssignment.assigned_by_id == current_user.id))
        .options(selectinload(Task.assignments))
    )

    # Execute the query and return the results
    result = await db.exec(stmt)
    return result.unique().all()


@router.patch("/{task_id}", response_model=TaskRead)
async def update_task(
    task_id: UUID,
    task_update: TaskUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    This endpoint is responsible for updating a status of a task. The permissions for
    updating a task are as follows:
    - Members can only update the status of tasks that are assigned to them, and they
    cannot set the status to "approved", "rejected", or "cancelled".
    - Managers and Admins can update any task and set any status.
    """

    # Fetch the task from the database using the provided task_id, and include the assignments in the query
    stmt = (
        select(Task).where(Task.id == task_id).options(selectinload(Task.assignments))
    )
    result = await db.exec(stmt)
    task = result.unique().first()

    # If no such task exists return 404
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Task not found"
        )

    if current_user.role == Role.member:
        # Verify the user exists inside the task's assignment records
        is_assigned = any(
            assignment.user_id == current_user.id for assignment in task.assignments
        )

        if not is_assigned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions to update this task",
            )

        # Members cannot set these restricted statuses
        restricted_statuses = [Status.approved, Status.rejected, Status.cancelled]
        if task_update.status in restricted_statuses:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Members cannot set task status to {task_update.status}",
            )

        # Add logic to prevent members from updating task info
        if (
            task_update.title is not None
            or task_update.description is not None
            or task_update.due_date is not None
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update the status of the task.",
            )

    old_status = task.status

    # Update the task's attributes based on the provided data, excluding any unset fields
    update_data = task_update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(task, key, value)

    # Add the updated task to the database session and commit to save changes
    db.add(task)
    await db.commit()

    # Refetch the task to get the updated data along with the relationships
    stmt = (
        select(Task).where(Task.id == task_id).options(selectinload(Task.assignments))
    )
    task = (await db.exec(stmt)).unique().first()

    if "status" in update_data and old_status != task.status:
        # Firing background job
        create_audit_log_entry.delay(
            user_id=str(current_user.id),
            task_id=str(task.id),
            previous_status=old_status,
            new_status=task.status,
        )

    return task


@router.patch("/{task_id}/assign", response_model=TaskRead)
async def assign_task(
    task_id: UUID,
    assignment: TaskAssign,
    current_user: User = Depends(require_auth_manager),
    db: AsyncSession = Depends(get_db),
):
    """
    This endpoint allows Managers and Admins to assign a task to a user.
    """

    # Fetch Task
    stmt = (
        select(Task).where(Task.id == task_id).options(selectinload(Task.assignments))
    )
    result = await db.exec(stmt)
    task = result.unique().first()

    # If no such task exists return 404
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Task not found"
        )

    # Fetch Users to ensure all requested users are valid

    # As a safer side checking if they all exist and are not deleted
    user_stmt = select(User).where(
        User.id.in_(assignment.assignee_ids), User.is_deleted == False
    )
    user_result = await db.exec(user_stmt)
    found_users = user_result.all()

    # De duplication using set
    requested_ids = set(assignment.assignee_ids)

    # If the number of found users is not equal to the number of requested IDs, it means one or more IDs are invalid
    if len(found_users) != len(requested_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more target users not found",
        )

    # Preserve current assignments, only add new ones
    current_assignee_ids = {a.user_id for a in task.assignments}

    # Keep track of which users are newly assigned so we can fire background jobs for them after commit
    newly_assigned_uids = []

    # Append all new assignments to the ORM model
    for uid in requested_ids:
        if uid not in current_assignee_ids:
            new_assignment = TaskAssignment(
                task_id=task.id, user_id=uid, assigned_by_id=current_user.id
            )
            task.assignments.append(new_assignment)
            newly_assigned_uids.append(uid)

    # Commit all database changes at once
    db.add(task)
    await db.commit()

    stmt = (
        select(Task).where(Task.id == task_id).options(selectinload(Task.assignments))
    )
    task = (await db.exec(stmt)).unique().first()

    # Fire background jobs for the successfully committed new assignments
    for uid in newly_assigned_uids:
        # found_users contains the users because it fetched earlier
        user_email = next((u.email for u in found_users if u.id == uid), str(uid))

        send_task_assignment_email.delay(
            assignee_email=user_email,
            assigner_email=current_user.email,
            task_name=task.title,
            due_date=task.due_date.isoformat(),
            description=task.description,
        )

    return task


@router.patch("/{task_id}/unassign", response_model=TaskRead)
async def unassign_task(
    task_id: UUID,
    unassignment: TaskAssign,  # We can reuse the same schema!
    current_user: User = Depends(require_auth_manager),
    db: AsyncSession = Depends(get_db),
):
    """
    This endpoint allows Managers and Admins to unassign users from a task.
    """

    # Fetch Task
    stmt = (
        select(Task).where(Task.id == task_id).options(selectinload(Task.assignments))
    )
    result = await db.exec(stmt)
    task = result.unique().first()

    # If no such task exists return 404
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Task not found"
        )

    # De-duplicate IDs
    ids_to_remove = set(unassignment.assignee_ids)

    # Fetch the IDs of all users CURRENTLY assigned to the task
    current_assignee_ids = {assignment.user_id for assignment in task.assignments}

    # Check if the provided IDs are actually a subset of the currently assigned IDs
    if not ids_to_remove.issubset(current_assignee_ids):

        # Figure out exactly which IDs aren't assigned to put in the error!
        missing_ids = ids_to_remove - current_assignee_ids
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot unassign. The following users are not currently assigned to this task: {missing_ids}",
        )

    # Filter the assignments array to keep only the ones NOT in ids_to_remove
    # Find assignments to keep
    assignments_to_keep = [
        assignment
        for assignment in task.assignments
        if assignment.user_id not in ids_to_remove
    ]

    # Update the object's relationships
    task.assignments = assignments_to_keep

    # Commit all database changes at once
    db.add(task)
    await db.commit()

    # Refetch the task to get the updated data along with the relationships
    stmt = (
        select(Task).where(Task.id == task_id).options(selectinload(Task.assignments))
    )
    task = (await db.exec(stmt)).unique().first()

    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    task_id: UUID,
    current_user: User = Depends(require_auth_manager),
    db: AsyncSession = Depends(get_db),
):
    """
    This endpoint allows Managers and Admins to delete a task.
    """

    # Fetch the task from the database using the provided task_id
    stmt = select(Task).where(Task.id == task_id)
    result = await db.exec(stmt)
    task = result.first()

    # If no such task exists return 404
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Task not found"
        )

    # Deleting a task should also delete all its assignments due to the cascade delete rule defined in the ORM model
    await db.delete(task)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
