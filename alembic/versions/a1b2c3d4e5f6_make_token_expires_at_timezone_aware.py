"""make token expires_at timezone aware

Revision ID: a1b2c3d4e5f6
Revises: f89f47863d1c
Create Date: 2026-03-24 11:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, Sequence[str], None] = 'f432054afe6b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Change token.expires_at from TIMESTAMP (naive) to TIMESTAMP WITH TIME ZONE."""
    op.alter_column(
        'token',
        'expires_at',
        existing_type=postgresql.TIMESTAMP(),
        type_=sa.DateTime(timezone=True),
        nullable=False,
        postgresql_using='expires_at AT TIME ZONE \'UTC\'',
    )


def downgrade() -> None:
    """Revert token.expires_at back to TIMESTAMP WITHOUT TIME ZONE."""
    op.alter_column(
        'token',
        'expires_at',
        existing_type=sa.DateTime(timezone=True),
        type_=postgresql.TIMESTAMP(),
        nullable=False,
        postgresql_using='expires_at AT TIME ZONE \'UTC\'',
    )
