from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
import jwt
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession
from uuid import UUID

from src.core.security import TokenType, decode_token
from src.db.session import get_db
from src.models.user import User, Role

# Create instance of OAuth2PasswordBearer to be used in the get_current_user dependency
auth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


async def get_current_user(
    token: str = Depends(auth2_scheme), db: AsyncSession = Depends(get_db)
) -> User:
    """
    This depandency will make sure that the user is authenticated by validating the access token sent in the request.
    If the token is valid, it will return the user object corresponding to the user id in the token. If the token is
    invalid or expired, it will raise an HTTPException with status code.
    """

    # Define the exception to be raised in case of any issues with the token
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        # Decode the token to get the payload and extract the user id from the "sub" field in the payload
        payload = decode_token(token, type=TokenType.access)
        user_id_str = payload.get("sub")

        # If the "sub" field is missing in the token payload, we cannot identify the user, so we raise an exception
        if user_id_str is None:
            raise credentials_exception

        # Will throw ValueError if string is not a valid UUID
        user_id = UUID(user_id_str)

    # Catching both JWT errors and UUID parsing errors in one clean sweep
    except (jwt.PyJWTError, ValueError):
        raise credentials_exception

    # Fetch the user from the database using the extracted user id and check if the user exists and is not marked as deleted
    result = await db.exec(
        select(User).where(User.id == user_id, User.is_deleted == False)
    )
    user = result.first()

    # If the user does not exist or is marked as deleted, we raise an exception indicating that the credentials are invalid
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found"
        )

    return user


async def require_auth_admin(current_user: User = Depends(get_current_user)) -> User:
    """
    This dependency will identify the current user using the get_current_user dependency and
    check if the user's role is admin. If the user is not an admin, it will raise an HTTPException
    with status code 403. If the user is an admin, it will return the user object.
    """

    # Check if the current user's role is admin, if not raise an exception
    if current_user.role != Role.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not have the required permissions",
        )
    return current_user


async def require_auth_manager(current_user: User = Depends(get_current_user)) -> User:
    """
    Similar to the require_auth_admin dependency, this dependency will check if the current user's role
    is manager, manager role will have access to all the endpoints including of members and admins, that's why
    Admin role is also added in this one.
    """

    # Check if the current user's role is manager or admin, if not raise an exception
    if current_user.role not in [Role.admin, Role.manager]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not have the required permissions",
        )
    return current_user
