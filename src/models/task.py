from typing import TYPE_CHECKING, Optional

from sqlalchemy import Column, DateTime
from sqlmodel import Field, SQLModel, Relationship
from uuid import UUID

# Although uuid7 is built in available in Python 3.14, but it is not backwards compatible with Python 3.13
# so used the uuid6 package which provides uuid7 functionality.
from uuid6 import uuid7
from enum import StrEnum
from datetime import datetime

# Specifying the type checking for the User and Audit models to avoid circular imports
# when defining relationships in the Audit model.
if TYPE_CHECKING:
    from models.user import User
    from models.audit import Audit


class Status(StrEnum):
    """
    Enum for the status of a task.
    """

    pending = "pending"
    inprogress = "inprogress"
    inreview = "inreview"
    intesting = "intesting"
    completed = "completed"
    cancelled = "cancelled"
    approved = "approved"
    rejected = "rejected"


class Task(SQLModel, table=True):
    """
    Task model is used to store the tasks.

    It will store the title, description and status of the task,
    the information about the user to whom the task is assigned
    and the due date of the task.
    """

    id: UUID = Field(
        title="ID of the Task",
        description="""
        This is primary key of task and will store id in UUID version 7 format.
        """,
        default_factory=uuid7,
        primary_key=True,
    )
    title: str = Field(
        title="Title of the Task",
        description="""
        This field will store the title of the task and will take string value,
        It is a required field and cannot be null.
        """,
    )
    description: str | None = Field(
        title="Description of the Task",
        description="""
        This field will store the description of the task and will take string value,
        It is an optional field and can be null.
        """,
        default=None,
    )
    status: Status = Field(
        title="Status of the Task",
        description="""
        This field will store the status of the task.
        It accepts the predefined values from the Status enum defined above.
        It is a required field and cannot be null. The default value of this field is 'pending'.
        """,
        default=Status.pending,
    )
    assigned_to_id: UUID | None = Field(
        title="ID of the User to whom the Task is Assigned",
        description="""
        This field is a foreign key that references the `id` field in the `User` model.
        It indicates which user the task is assigned to.
        It is an optional field and can be null.
        """,
        default=None,
        foreign_key="user.id",
    )
    assigned_by_id: UUID | None = Field(
        title="ID of the User who Assigned the Task",
        description="""
        This field is a foreign key that references the `id` field in the `User` model.
        It indicates which user assigned the task.
        It is an optional field and can be null.
        """,
        default=None,
        foreign_key="user.id",
    )
    due_date: datetime = Field(
        title="Due Date of the Task",
        description="""
        This field will store the due date of the task.
        It will take the date and time value.
        It is a required field and cannot be null.
        """,
        sa_column=Column(DateTime(timezone=True)),
    )

    # String literal is not allowed with OR(|) operator, so imported the annotations from __future__
    # to use the string literal for forward reference of the User and Task models.

    # This will map the relationships between models
    audits: list["Audit"] = Relationship(back_populates="task")  # type: ignore

    # Map models for avoid the errors
    assignee: Optional["User"] = Relationship(
        back_populates="assigned_tasks",
        sa_relationship_kwargs={"foreign_keys": "[Task.assigned_to_id]"},
    )
    assigner: Optional["User"] = Relationship(
        back_populates="created_tasks",
        sa_relationship_kwargs={"foreign_keys": "[Task.assigned_by_id]"},
    )
