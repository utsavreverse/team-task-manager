from pydantic import BaseModel, EmailStr, Field, field_validator
import re
from zxcvbn import zxcvbn
from uuid import UUID

# Importing the role from the user model
from src.models.user import Role


class UserCreate(BaseModel):
    """
    This schema is for the creation of a new user.
    It will take the email and password from the fronted and validate it
    """

    email: EmailStr = Field(description="User's email address")
    # bcypt can only encrypt the password upto 72 chars and truncate after it
    password: str = Field(min_length=8, max_length=72, description="User's password")

    @field_validator("password")
    @classmethod
    def password_strength(cls, password: str) -> str:
        """
        This particular method is used to validate the strength of the password using
        both manual regex and zxcvbn library.
        """

        # Manual validation
        regex_pattern = (
            r"^(?=.*[A-Z])(?=.*[a-z])(?=.*\d)(?=.*[!@#$%^&*(),.?\":{}|<>]).+$"
        )

        if not re.match(regex_pattern, password):
            raise ValueError(
                "Password must contain at least one uppercase, lowercase, number, and special character."
            )

        # zxcvbn validation
        result = zxcvbn(password)
        # Using .get() to prevent KeyErrors
        score = result.get("score", 0)

        if score < 3:
            feedback = result.get("feedback", {})
            suggestions = feedback.get("suggestions", [])
            msg = "Password is too weak. " + (
                " ".join(suggestions)
                if suggestions
                else "Please add unexpected words or phrases."
            )
            raise ValueError(msg.strip())

        return password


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
