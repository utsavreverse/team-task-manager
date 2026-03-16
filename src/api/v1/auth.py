from fastapi import APIRouter, Depends, HTTPException, status, Response
from fastapi_limiter.depends import RateLimiter
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlmodel import select
from src.db.session import get_db
from src.schemas.user import UserCreate, UserRead
from src.schemas.token import Token, LoginRequest, RefreshRequest
from src.core.security import (
    get_password_hash,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
    TokenType,
)
from src.models.user import User
from src.models.token import Token as DBToken
from uuid import UUID

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserRead,
    dependencies=[Depends(RateLimiter(times=5, seconds=3600))],
)
async def register(user_in: UserCreate, db: AsyncSession = Depends(get_db)):
    """
    This endpoint is used to register a new user. It takes the email and password from the frontend,
    validates the password strength, checks if the email is already registered, and then creates a
    new user in the database.
    """

    # Check if user already exists or not
    stmt = select(User).where(User.email == user_in.email)
    result = await db.exec(stmt)
    if result.first():
        raise HTTPException(status_code=400, detail="Email already registered")

    # Get the encrypted password
    hashed_password = get_password_hash(user_in.password)

    # Add new user to the database
    new_user = User(email=user_in.email, hashed_password=hashed_password)
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    return new_user


@router.post(
    "/login",
    response_model=Token,
    dependencies=[Depends(RateLimiter(times=5, seconds=300))],
)
async def login(user_in: LoginRequest, db: AsyncSession = Depends(get_db)):
    """
    This endpoint is used to login a user. It takes the email and password from the frontend, verifies the
    credentials, revokes any existing tokens for the user, generates new access and refresh tokens,
    stores the refresh token's JTI in the database, and returns the tokens to the frontend.
    """

    # Drag the user from the database using the email provided in the login request
    stmt_verify = select(User).where(User.email == user_in.email)
    result_user = await db.exec(stmt_verify)
    user = result_user.first()

    # Validate user existence
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    # Validate user's email and password correctness
    if not verify_password(user_in.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    # If user have any existing valid tokens, revoke them
    stmt_token = select(DBToken).where(
        DBToken.user_id == user.id, DBToken.revoked_status == False
    )
    result_tokens = await db.exec(stmt_token)
    existing_tokens = result_tokens.all()

    for token in existing_tokens:
        token.revoked_status = True
        db.add(token)

    await db.commit()

    # Creates new access and refresh tokens for the user
    access_token = create_access_token(subject=user.id)
    refresh_token = create_refresh_token(subject=user.id)

    # Decoded to get jti for storage
    payload = decode_token(refresh_token, type=TokenType.refresh)

    # Store the JTI of the refresh token in the database for future revocation checks
    db_token = DBToken(user_id=user.id, jti=UUID(payload["jti"]))
    db.add(db_token)
    await db.commit()

    # Return the access and refresh tokens to the frontend
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }


@router.post(
    "/refresh",
    response_model=Token,
    dependencies=[Depends(RateLimiter(times=20, seconds=60))],
)
async def refresh(refresh_token: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """
    This endpoint is used to refresh the access token using a valid refresh token. It takes the refresh token
    from the frontend, validates it, revokes the old refresh token, generates new access and refresh tokens,
    stores the new refresh token's JTI in the database, and returns the new tokens to the frontend
    """

    # Decode the refresh token to get the payload and extract the JTI from it
    payload = decode_token(refresh_token.refresh_token, type=TokenType.refresh)
    jti = UUID(payload["jti"])

    # Fetch the token from the database using the JTI and check if it exists and is not revoked
    stmt = select(DBToken).where(DBToken.jti == jti)
    result = await db.exec(stmt)
    existing_token = result.first()

    # If the token does not exist or is already revoked, raise an error
    if not existing_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Token."
        )

    if existing_token.revoked_status:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Token."
        )

    # Revoke the old refresh token
    existing_token.revoked_status = True
    db.add(existing_token)
    await db.commit()

    # Generate new access and refresh tokens for the user
    new_access_token = create_access_token(subject=existing_token.user_id)
    new_refresh_token = create_refresh_token(subject=existing_token.user_id)

    # Get jti for the new refresh token
    new_payload = decode_token(new_refresh_token, type=TokenType.refresh)

    # Store the JTI of the new refresh token in the database for future revocation checks
    db_token = DBToken(user_id=existing_token.user_id, jti=UUID(new_payload["jti"]))
    db.add(db_token)
    await db.commit()

    # Return the new access and refresh tokens to the frontend
    return {
        "access_token": new_access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer",
    }


@router.post("/logout")
async def logout(refresh_request: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """
    This endpoint is used to logout a user by revoking the refresh token. It takes the refresh token from the frontend,
    validates it, and revokes it in the database so that it can no longer be used to refresh access tokens.
    """

    # Decode the refresh token to get the payload and extract the JTI from it
    payload = decode_token(refresh_request.refresh_token, type=TokenType.refresh)
    jti = UUID(payload["jti"])

    # Fetch the token from the database using the JTI and check if it exists and is not revoked
    stmt = select(DBToken).where(DBToken.jti == jti)
    result = await db.exec(stmt)
    existing_token = result.first()

    # If the token does not exist or is already revoked, raise an error
    if not existing_token or existing_token.revoked_status:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Token."
        )

    # Revoke the refresh token to logout the user
    existing_token.revoked_status = True
    db.add(existing_token)
    await db.commit()

    # Return a successful response with no content
    return Response(status_code=status.HTTP_204_NO_CONTENT)
