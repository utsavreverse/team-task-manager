from datetime import timedelta
from passlib.context import CryptContext
from datetime import datetime, timezone
import jwt
from uuid import uuid4
from enum import StrEnum
from uuid import UUID
from src.core.config import get_settings


# Mentioning the type of the tokens as enum
class TokenType(StrEnum):
    access = "access"
    refresh = "refresh"


# Getting the settings object to access the env variables
settings = get_settings()

# Using bcrypt for hashing the passwords and setting the deprecated to auto
# to handle the deprecation warnings in future versions of passlib.
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def get_password_hash(password: str) -> str:
    """This function takes a plain password as input and returns the hashed password using
    bcrypt algorithm."""

    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """This function takes a plain password and a hashed password as input and returns True
    if the plain password matches the hashed password, otherwise returns False."""

    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(subject: UUID, expires_delta: timedelta | None = None) -> str:
    """This function takes the user id of the user and generates a JWT access token for that user.
    The token will have an expiration time defined by the expires_delta parameter or by the default
    expiration time defined in the settings."""

    if expires_delta is not None:
        expiration_time = datetime.now(timezone.utc) + expires_delta
    else:
        expiration_time = datetime.now(timezone.utc) + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )

    return jwt.encode(
        {
            "sub": str(subject),
            "exp": expiration_time,
            "type": TokenType.access,
            "jti": str(uuid4()),
        },
        settings.JWT_SECRET_ACCESS,
        algorithm=settings.JWT_ALGORITHM,
    )


def create_refresh_token(subject: UUID, expires_delta: timedelta | None = None) -> str:
    """This function takes the user id of the user and generates a JWT refresh token for that user.
    The token will have an expiration time defined by the expires_delta parameter or by the default
    expiration time defined in the settings."""

    if expires_delta is not None:
        expiration_time = datetime.now(timezone.utc) + expires_delta
    else:
        expiration_time = datetime.now(timezone.utc) + timedelta(
            days=settings.REFRESH_TOKEN_EXPIRE_DAYS
        )

    return jwt.encode(
        {
            "sub": str(subject),
            "exp": expiration_time,
            "type": TokenType.refresh,
            "jti": str(uuid4()),
        },
        settings.JWT_SECRET_REFRESH,
        algorithm=settings.JWT_ALGORITHM,
    )


def decode_token(token: str, type: TokenType | None = None) -> dict:
    """This function takes a JWT token and decodes it to get the payload. It also checks if
    the token is of the expected type (access or refresh) if the type parameter is provided.
    If the token is valid and of the expected type, it returns the payload as a dictionary.
    And if the token is invalid or expired, it raises an exception."""

    secret = (
        settings.JWT_SECRET_REFRESH
        if type == TokenType.refresh
        else settings.JWT_SECRET_ACCESS
    )

    try:
        payload = jwt.decode(token, secret, algorithms=[settings.JWT_ALGORITHM])

        if type is not None and payload["type"] != type:
            raise jwt.InvalidTokenError("Token type mismatch")
        else:
            return payload

    except (jwt.InvalidTokenError, jwt.ExpiredSignatureError):
        raise
