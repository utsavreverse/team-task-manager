from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
import jwt
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession
from uuid import UUID

from src.db.session import get_db
from src.models.user import User, Role

from src.core.security import TokenType, decode_token

auth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


async def get_current_user(
    token: str = Depends(auth2_scheme), db: AsyncSession = Depends(get_db)
) -> User:
    """
    This depandency will make sure that the user is authenticated by validating the access token sent in the request.
    If the token is valid, it will return the user object corresponding to the user id in the token. If the token is
    invalid or expired, it will raise an HTTPException with status code.
    """

    try:
        payload = decode_token(token, type=TokenType.access)
        user_id_str = payload.get("sub")
        if user_id_str is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
        user_id = UUID(user_id_str)

    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired or is invalid",
            headers={"WWW-Authenticate": "Bearer"},
        )

    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    result = await db.exec(select(User).where(User.id == user_id))
    user = result.first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found"
        )
    return user


async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """
    This dependency will identify the current user using the get_current_user dependency and
    check if the user's role is admin. If the user is not an admin, it will raise an HTTPException
    with status code 403. If the user is an admin, it will return the user object.
    """

    if current_user.role != Role.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not have the required permissions",
        )
    return current_user


async def require_manager(current_user: User = Depends(get_current_user)) -> User:
    """
    Similar to the require_admin dependency, this dependency will check if the current user's role
    is manager, manager role will have access to all the endpoints including of members and admins, that's why
    Admin role is also added in this one.
    """

    if current_user.role not in [Role.admin, Role.manager]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not have the required permissions",
        )
    return current_user
