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
