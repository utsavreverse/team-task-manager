from pydantic import BaseModel, EmailStr, Field, field_validator
import re
from zxcvbn import zxcvbn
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


class UserRoleUpdate(BaseModel):
    """
    Schema for updating the role of the user
    """

    role: Role
