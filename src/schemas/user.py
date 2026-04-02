from pydantic import BaseModel, EmailStr, Field
from uuid import UUID

# Importing the role from the user model
from src.models.user import Role
from src.utils.password import PasswordStrength


class UserCreate(BaseModel):
    """
    This schema is for the creation of a new user.
    It will take the email and password from the fronted and validate it
    """

    email: EmailStr = Field(description="User's email address")
    # bcypt can only encrypt the password upto 72 chars and truncate after it
    password: PasswordStrength = Field(
        min_length=8, max_length=72, description="User's password"
    )


class UserRead(BaseModel):
    """
    Schema for returning user data to the frontend (hiding password)
    """

    id: UUID
    email: EmailStr
    role: Role
    is_deleted: bool


class UserRoleUpdate(BaseModel):
    """
    Schema for updating the role of the user
    """

    role: Role


class UserPasswordReset(BaseModel):
    """
    Schema for a user to reset their own password
    """

    old_password: str = Field(description="User's current password")
    # bcypt can only encrypt the password upto 72 chars and truncate after it
    new_password: PasswordStrength = Field(
        min_length=8, max_length=72, description="User's new password"
    )


class UserForgotPassword(BaseModel):
    """
    Schema for a user to request a forgot password email
    """

    email: EmailStr = Field(description="User's email address")
