import bcrypt
from datetime import timedelta, datetime, timezone
from enum import StrEnum
import jwt
from uuid import UUID, uuid4

from src.core.config import get_settings


# Mentioning the type of the tokens as enum
class TokenType(StrEnum):
    access = "access"
    refresh = "refresh"


# Getting the settings object to access the env variables
settings = get_settings()


def get_password_hash(password: str) -> str:
    """This function takes a plain password as input and returns the hashed password using
    bcrypt algorithm."""

    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """This function takes a plain password and a hashed password as input and returns True
    if the plain password matches the hashed password, otherwise returns False."""

    return bcrypt.checkpw(plain_password.encode(), hashed_password.encode())


def create_access_token(subject: UUID, expires_delta: timedelta | None = None) -> str:
    """This function takes the user id of the user and generates a JWT access token for that user.
    The token will have an expiration time defined by the expires_delta parameter or by the default
    expiration time defined in the settings."""

    if expires_delta is not None:
        # If the expiration time is provided as a parameter, we use that to calculate the expiration time of the token
        expiration_time = datetime.now(timezone.utc) + expires_delta
    else:
        # If the expiration time is not provided, we use the default expiration time defined in the settings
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
        # If the expiration time is provided as a parameter, we use that to calculate the expiration time of the token
        expiration_time = datetime.now(timezone.utc) + expires_delta
    else:
        # If the expiration time is not provided, we use the default expiration time defined in the settings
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

    # Select the appropriate secret key based on the token type (access or refresh) for decoding the token
    secret = (
        settings.JWT_SECRET_REFRESH
        if type == TokenType.refresh
        else settings.JWT_SECRET_ACCESS
    )

    try:
        # Decode the token using the selected secret key and the specified algorithm, and get the payload
        payload = jwt.decode(token, secret, algorithms=[settings.JWT_ALGORITHM])

        # Check for all the token validations and if passes return the payload, otherwise raise an exception
        if type is not None and payload["type"] != type:
            raise jwt.InvalidTokenError("Token type mismatch")
        else:
            return payload

    except (jwt.InvalidTokenError, jwt.ExpiredSignatureError):
        raise
