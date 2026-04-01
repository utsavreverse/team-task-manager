from sqlmodel import SQLModel, Field, Relationship
from typing import TYPE_CHECKING
from uuid import UUID


# Specifying the type checking for the User and Audit models to avoid circular imports
# when defining relationships in the Audit model.
if TYPE_CHECKING:
    from src.models.user import User
    from src.models.task import Task


class TaskAssignment(SQLModel, table=True):
    """
    This model is used to store the assignment of a task to a user.
    """

    task_id: UUID = Field(
        title="Task ID",
        description="The ID of the task",
        foreign_key="task.id",
        primary_key=True,
    )
    user_id: UUID = Field(
        title="User ID",
        description="The ID of the users to whom particular task is assigned, single task may have multiple assignees.",
        foreign_key="user.id",
        primary_key=True,
    )
    assigned_by_id: UUID = Field(
        title="Assigned By ID",
        description="The ID of the users who assigned the task, single task may have multiple assigners.",
        foreign_key="user.id",
        nullable=False,
    )

    # Relationships between tasks and users
    task: "Task" = Relationship(
        back_populates="assignments", sa_relationship_kwargs={"lazy": "selectin"}
    )
    user: "User" = Relationship(
        back_populates="assignments",
        sa_relationship_kwargs={
            "foreign_keys": "[TaskAssignment.user_id]",
        },
    )
    assigned_by: "User" = Relationship(
        back_populates="assigned_by_me",
        sa_relationship_kwargs={
            "foreign_keys": "[TaskAssignment.assigned_by_id]",
        },
    )
