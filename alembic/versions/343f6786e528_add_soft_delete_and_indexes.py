"""Add soft-delete and indexes

Revision ID: 343f6786e528
Revises: a1b2c3d4e5f6
Create Date: 2026-04-01 19:14:22.633657

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = '343f6786e528'
down_revision: Union[str, Sequence[str], None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Add is_deleted column to user table with a default value of False
    op.add_column('user', sa.Column('is_deleted', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    
    # Add indexes for performance optimization on foreign keys
    op.create_index(op.f('ix_task_created_by_id'), 'task', ['created_by_id'], unique=False)
    op.create_index(op.f('ix_audit_user_id'), 'audit', ['user_id'], unique=False)
    op.create_index(op.f('ix_audit_task_id'), 'audit', ['task_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    # Drop indexes
    op.drop_index(op.f('ix_audit_task_id'), table_name='audit')
    op.drop_index(op.f('ix_audit_user_id'), table_name='audit')
    op.drop_index(op.f('ix_task_created_by_id'), table_name='task')
    
    # Drop is_deleted column from user table
    op.drop_column('user', 'is_deleted')
