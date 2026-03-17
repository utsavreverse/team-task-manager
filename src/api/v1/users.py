from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel import select
from uuid import UUID

from src.db.session import get_db
from src.api.dependencies import require_admin, require_manager
from src.models.user import User, Role

router = APIRouter(prefix="/users", tags=["users"])


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: UUID,
    # Manager check before the process begains
    current_user: User = Depends(require_manager),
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

    # Perform the deletion
    await db.delete(user_to_delete)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
