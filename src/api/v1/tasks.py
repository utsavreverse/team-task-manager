from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel import select
from uuid import UUID

from src.db.session import get_db
from src.api.dependencies import get_current_user, require_manager
from src.models.user import User, Role
from src.models.task import Task, Status
from src.schemas.task import TaskCreate, TaskRead, TaskUpdate, TaskAssign

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post("/", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
async def create_task(
    task_in: TaskCreate,
    current_user: User = Depends(
        require_manager
    ),  # Only Managers/Admins can create tasks
    db: AsyncSession = Depends(get_db),
):
    """
    This endpoint allows Managers and Admins to create new tasks.
    The `assigned_by_id` field is automatically set to the current user's ID, ensuring that
    the creator of the task is properly recorded, and `assigned_to_id` is by default set to None.
    """

    # Dictionary dump to the Task model and set the assigned by id to current user id
    new_task = Task(**task_in.model_dump(), assigned_by_id=current_user.id)

    db.add(new_task)
    await db.commit()
    await db.refresh(new_task)
    return new_task


@router.get("/", response_model=list[TaskRead])
async def list_tasks(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    This endpoint returns a list of tasks based on the role of the current user:
    - If the user is a Member, it returns only the tasks that are assigned to them.
    - If the user is a Manager or Admin, it returns all tasks in the system.
    """

    # If the current user is member return only tasks assigned to them
    # If it is admin or manager return list of all tasks
    if current_user.role == Role.member:
        stmt = select(Task).where(Task.assigned_to_id == current_user.id)
    else:
        stmt = select(Task)

    result = await db.exec(stmt)
    return result.all()


@router.get("/assigned", response_model=list[TaskRead])
async def list_assigned_tasks(
    current_user: User = Depends(require_manager),
    db: AsyncSession = Depends(get_db),
):
    """
    This endpoint allows Managers and Admins to see the tasks they have assigned
    to other users.
    """

    # Managers/Admins see tasks they assigned to other people
    stmt = select(Task).where(Task.assigned_by_id == current_user.id)
    result = await db.exec(stmt)
    return result.all()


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

    stmt = select(Task).where(Task.id == task_id)
    result = await db.exec(stmt)
    task = result.first()

    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Task not found"
        )

    if current_user.role == Role.member:
        # Members can only update their own assigned tasks
        if task.assigned_to_id != current_user.id:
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
        if task_update.title is not None or task_update.description is not None or task_update.due_date is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update the status of the task.",
            )

    update_data = task_update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(task, key, value)

    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task


@router.patch("/{task_id}/assign", response_model=TaskRead)
async def assign_task(
    task_id: UUID,
    assignment: TaskAssign,
    current_user: User = Depends(require_manager),
    db: AsyncSession = Depends(get_db),
):
    """
    This endpoint allows Managers and Admins to assign a task to a user.
    """

    # Fetch Task
    stmt = select(Task).where(Task.id == task_id)
    result = await db.exec(stmt)
    task = result.first()

    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Task not found"
        )

    # Fetch User to see if they exist
    user_stmt = select(User).where(User.id == assignment.assigned_to_id)
    user_result = await db.exec(user_stmt)
    target_user = user_result.first()

    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Target user not found"
        )

    # Apply assignment
    task.assigned_to_id = assignment.assigned_to_id
    task.assigned_by_id = current_user.id

    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    task_id: UUID,
    current_user: User = Depends(require_manager),
    db: AsyncSession = Depends(get_db),
):
    """
    This endpoint allows Managers and Admins to delete a task.
    """

    stmt = select(Task).where(Task.id == task_id)
    result = await db.exec(stmt)
    task = result.first()

    # If no such task exists return 404
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Task not found"
        )

    await db.delete(task)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
