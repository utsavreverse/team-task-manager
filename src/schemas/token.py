from pydantic import BaseModel, EmailStr


class Token(BaseModel):
    """
    Schema of the token contains the access token and refresh token
    This will be used to return the tokens to the frontend after successful login or token refresh
    """

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    """
    Schema for the data contained inside the JWT
    This will be used to decode the JWT and extract the user information from it
    """

    sub: str | None = None
    exp: int | None = None
    jti: str | None = None


class LoginRequest(BaseModel):
    """
    This schema is used to take the login request data from the frontend
    """
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    """
    This schema is used to take the refresh token from the frontend
    """
    refresh_token: str
