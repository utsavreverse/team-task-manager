from typing import TYPE_CHECKING, Optional

from sqlalchemy import Column, DateTime
from sqlmodel import SQLModel, Field, Relationship
from uuid import UUID

# Although uuid7 is built in available in Python 3.14, but it is not backwards compatible with Python 3.13
# so used the uuid6 package which provides uuid7 functionality.
from uuid6 import uuid7
from datetime import datetime, timezone

# Importing the Status enum from task model to use it in the Audit model for previous_status and new_status fields.
from src.models.task import Status

# Specifying the type checking for the User and Task models to avoid circular imports
# when defining relationships in the Audit model.
if TYPE_CHECKING:
    from models.user import User
    from models.task import Task


class Audit(SQLModel, table=True):
    """
    Audit model is used to track the changes in the status of the tasks.

    It will store the user who made the change, the task that was changed,
    previous status of that task, new status of that task and the timestamp of when the change was made.
    """

    id: UUID = Field(
        title="ID of the audit entry",
        description="""
        This is primary key of audit and will store id in UUID version 7 format.
        """,
        default_factory=uuid7,
        primary_key=True,
    )
    # mapping with id of the user model
    user_id: UUID = Field(
        title="ID of the User",
        description="""
        This field is a foreign key that references the `id` field in the `User` model,
        It indicates which user made the change.
        """,
        foreign_key="user.id",
    )
    # mapping with id of the task model
    task_id: UUID = Field(
        title="ID of the Task",
        description="""
        This field is a foreign key that references the `id` field in the `Task` model,
        It indicates which task was changed.
        """,
        foreign_key="task.id",
    )
    previous_status: Status | None = Field(
        title="Previous Status of the Task",
        description="""
        This field will indicate the previous status of the task before the change was made.
        It accepts the predefined values from the Status enum imported from the task model.
        It can be null if the task is being created for the first time (the default value of this field is also None)      
        """,
        default=None,
    )
    new_status: Status = Field(
        title="New Status of the Task",
        description="""
        This field will indicate the new status of the task after the change was made.
        It accepts the predefined values from the Status enum imported from the task model and can't be null.
        """,
    )
    timestamp: datetime = Field(
        title="Timestamp",
        description="""
        This field will store the timestamp of when the change was made.
        It will be automatically set to the current date and time when a new audit entry is created.
        """,
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True)),
    )

    # String literal is not allowed with OR(|) operator, so imported the annotations from __future__
    # to use the string literal for forward reference of the User and Task models.

    # This will map the relationships between models
    user: Optional["User"] = Relationship(
        back_populates="audits", sa_relationship_kwargs={"lazy": "selectin"}
    )
    task: Optional["Task"] = Relationship(
        back_populates="audits", sa_relationship_kwargs={"lazy": "selectin"}
    )