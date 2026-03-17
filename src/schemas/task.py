from pydantic import BaseModel, Field
from datetime import datetime
from uuid import UUID
from typing import Optional

from src.models.task import Status


class TaskBase(BaseModel):
    """
    Base schema for Task, containing common fields for creation and updates.
    """

    title: str = Field(max_length=255)
    description: Optional[str] = None
    due_date: datetime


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

    assigned_to_id: UUID


class TaskUpdate(BaseModel):
    """
    Schema for updating an existing task.
    All fields are optional, allowing partial updates.
    """

    title: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    status: Optional[Status] = None
    due_date: Optional[datetime] = None


class TaskRead(TaskBase):
    """
    Schema for returning the data from the endpoint.
    """

    id: UUID
    status: Status
    assigned_to_id: Optional[UUID] = None
    assigned_by_id: Optional[UUID] = None

    class Config:
        from_attributes = (
            True  # This tells Pydantic to read data if it's an ORM, not just a dict
        )
