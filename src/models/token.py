from typing import TYPE_CHECKING, Optional
from datetime import datetime
from sqlmodel import Field, SQLModel, Relationship
from sqlalchemy import Column
from sqlalchemy import DateTime as SADateTime
from uuid import UUID

# Although uuid7 is built in available in Python 3.14, but it is not backwards compatible with Python 3.13
# so used the uuid6 package which provides uuid7 functionality.
from uuid6 import uuid7

# Specifying the type checking for the User model to avoid circular imports
# when defining relationships in the Audit model.
if TYPE_CHECKING:
    from models.user import User

class Token(SQLModel, table=True):
    """
    Token model is used to track the token status of the users.

    It will store the user to whom the token belongs, the refresh token
    and the revoked status of that token.
    """

    id: UUID = Field(
        title="ID of the Token",
        description="""
        This is primary key of token and will store id in UUID version 7 format.
        """,
        default_factory=uuid7,
        primary_key=True,
    )
    user_id: UUID = Field(
        title="ID of the User to whom the Token belongs",
        description="""
        This field is a foreign key that references the `id` field in the `User` model.
        It indicates which user the token belongs to.
        It is a required field and cannot be null.
        """,
        foreign_key="user.id",
    )
    jti: UUID = Field(
        title="JWT ID",
        description="""
        This field will store the UUID of the token which is generated at the time of token creation.
        This field is used to uniquely identify the token and to check if the token has been revoked or not.
        It is a required field and cannot be null.""",
        unique=True,
        index=True,
    )
    revoked_status: bool = Field(
        title="Revoked Status of the Token",
        description="""
        This field will indicate whether the token has been revoked or not.
        It is a boolean field that will store True if the token is revoked and False if it is active.
        The default value of this field is False, which means the token is active when it is created.
        """,
        default=False,
    )
    expires_at: datetime = Field(
        title="Expiration Time of the Token",
        description="""
        This field will store the expiration time of the token.
        It is a required field and cannot be null.
        """,
        sa_column=Column(SADateTime(timezone=True), nullable=False),
    )

    # String literal is not allowed with OR(|) operator, so imported the annotations from __future__
    # to use the string literal for forward reference of the User and Task models.

    # This will map the relationships between models
    user: Optional["User"] = Relationship(
        back_populates="tokens", sa_relationship_kwargs={"lazy": "selectin"}
    )
