from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession
from uuid import UUID
from datetime import datetime

from src.api.dependencies import require_auth_manager
from src.db.session import get_db
from src.models.user import User, Role
from src.schemas.user import UserRead, UserRoleUpdate

router = APIRouter(prefix="/users", tags=["users"])


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: UUID,
    # Manager check before the process begains
    current_user: User = Depends(require_auth_manager),
    db: AsyncSession = Depends(get_db),
):
    """
    This endpoint have functionality to delete a user from the system.

    - `Manager` can delete any members
    - `Admin` can delete any members, managers and admins except themselves
    """

    # Fetch the user to be deleted
    stmt = select(User).where(User.id == user_id)
    result = await db.exec(stmt)
    user_to_delete = result.first()

    # Return 404 if the user doesn't exist
    if not user_to_delete:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    # Prevent the current admin/manager from deleting themselves
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admins/Managers cannot delete their own account",
        )

    if current_user.role == Role.manager:
        # Prevent the manager from deleting another admin or manager
        if user_to_delete.role in [Role.admin, Role.manager]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not have the enough permission to perform this action",
            )

    # Anonymize email and perform soft-delete
    timestamp = int(datetime.now().timestamp())
    user_to_delete.email = f"deleted_{timestamp}_{user_to_delete.email}"
    user_to_delete.is_deleted = True

    db.add(user_to_delete)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/role/{user_id}", response_model=UserRead)
async def assign_role(
    user_id: UUID,
    role_update: UserRoleUpdate,
    current_user: User = Depends(require_auth_manager),
    db: AsyncSession = Depends(get_db),
):
    """
    This endpoint is used to assign or update the role of a user. It takes the user ID and the new role as input,
    checks the permissions of the current user, and updates the role of the target user accordingly.

    - `Manager` can assign/update role of any members to either `member` or `manager`
    - `Admin` can assign/update role of any members, managers and admins to any role except they cannot change
    their own role.
    """

    # Fetch the target user
    stmt = select(User).where(User.id == user_id)
    result = await db.exec(stmt)
    target_user = result.first()

    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    # Prevent modifying deleted users
    if target_user.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    # Admins/Managers cannot assign roles to themselves
    if current_user.id == target_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot change your own role",
        )

    # Managers cannot grant Admin role
    if current_user.role == Role.manager and role_update.role == Role.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Managers cannot grant Admin privileges",
        )

    # Managers cannot modify existing Admins
    if current_user.role == Role.manager and target_user.role == Role.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Managers cannot modify Admin accounts",
        )

    # Apply the update
    target_user.role = role_update.role
    db.add(target_user)
    await db.commit()
    await db.refresh(target_user)

    return target_user
