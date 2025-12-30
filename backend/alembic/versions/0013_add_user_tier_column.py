"""Add tier column to users table.

Revision ID: 0013
Revises: 0012
Create Date: 2024-12-28

Changes:
- Add 'tier' column for user subscription tier (free, pro, enterprise)
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add tier column with default 'free'
    op.add_column(
        'users',
        sa.Column('tier', sa.String(20), nullable=False, server_default='free')
    )


def downgrade() -> None:
    op.drop_column('users', 'tier')
