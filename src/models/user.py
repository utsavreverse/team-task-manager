from typing import TYPE_CHECKING

from sqlmodel import Field, SQLModel, Relationship
from pydantic import EmailStr
from enum import StrEnum
from uuid import UUID

# Although uuid7 is built in available in Python 3.14, but it is not backwards compatible with Python 3.13
# so used the uuid6 package which provides uuid7 functionality.
from uuid6 import uuid7

# Specifying the type checking for the User model to avoid circular imports
# when defining relationships in the Audit model.
if TYPE_CHECKING:
    from models.task import Task
    from models.token import Token
    from models.audit import Audit
    from models.task_assignment import TaskAssignment


class Role(StrEnum):
    """
    Enum for the role of a user.
    """

    admin = "admin"
    manager = "manager"
    member = "member"


class User(SQLModel, table=True):
    """
    User model is used to store the users.

    It will store the email, hashed password and role of the user.
    """

    id: UUID = Field(
        title="ID of the User",
        description="""
        This is primary key of user and will store id in UUID version 7 format.
        """,
        default_factory=uuid7,
        primary_key=True,
    )
    email: EmailStr = Field(
        title="Email of the User",
        description="""
        This field will store the email of the user.
        It is a required and unique field that cannot be null.
        It accepts only valid email addresses as input and will raise a validation error
        if the input is not a valid email address.
        """,
        unique=True,
        index=True,
    )
    hashed_password: str = Field(
        title="Hashed Password of the User",
        description="""
        This field will store the hashed password of the user.
        It is a required field that cannot be null.
        """,
    )
    role: Role = Field(
        title="Role of the User",
        description="""
        This field will store the role of the user.
        It accepts the predefined values from the Role enum defined above.
        It is a required field and cannot be null. The default value of this field is 'member'.
        """,
        default=Role.member,
    )

    # String literal is not allowed with OR(|) operator, so imported the annotations from __future__
    # to use the string literal for forward reference of the User and Task models.

    # This will map relationship, add this to avoid errors

    # Updated tracking of created tasks
    created_tasks: list["Task"] = Relationship(
        back_populates="creator",
        sa_relationship_kwargs={"foreign_keys": "[Task.created_by_id]", "lazy": "selectin"},
    )
    # New task assignments track!
    assignments: list["TaskAssignment"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"foreign_keys": "[TaskAssignment.user_id]", "lazy": "selectin", "cascade": "all, delete-orphan"},
    )

    # This will map the relationships between models
    tokens: list["Token"] = Relationship(
        back_populates="user", sa_relationship_kwargs={"lazy": "selectin"}
    )  # type: ignore
    audits: list["Audit"] = Relationship(
        back_populates="user", sa_relationship_kwargs={"lazy": "selectin"}
    )  # type: ignore
