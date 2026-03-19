from pydantic import BaseModel, Field, AwareDatetime
from uuid import UUID
from typing import Optional, List

from src.models.task import Status


class TaskBase(BaseModel):
    """
    Base schema for Task, containing common fields for creation and updates.
    """

    title: str = Field(max_length=255)
    description: Optional[str] = None
    due_date: AwareDatetime


class TaskCreate(TaskBase):
    """
    Schema for creating a new task, inheriting from TaskBase.
    No additional fields are needed for creation.
    """

    pass


class TaskAssign(BaseModel):
    """
    Schema for assigning a task to a user
    containing the ID of the user to whom the task will be assigned.
    """

    assignee_ids: List[UUID]


class TaskUpdate(BaseModel):
    """
    Schema for updating an existing task.
    All fields are optional, allowing partial updates.
    """

    title: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    status: Optional[Status] = None
    due_date: Optional[AwareDatetime] = None


class AssignmentRead(BaseModel):
    """
    This schema will be used to map the assignees with the assigners
    """

    user_id: UUID
    assigned_by_id: UUID


class TaskRead(TaskBase):
    """
    Schema for returning the data from the endpoint.
    """

    id: UUID
    status: Status
    created_by_id: UUID
    assignments: List[AssignmentRead] = Field(default_factory=list)

    class Config:
        from_attributes = (
            True  # This tells Pydantic to read data if it's an ORM, not just a dict
        )
