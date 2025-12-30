"""Increase key_prefix column length from 16 to 20.

Revision ID: 0009
Revises: 0008
Create Date: 2025-12-25
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Increase key_prefix column length to support longer prefixes."""
    op.alter_column(
        "api_keys",
        "key_prefix",
        existing_type=sa.String(16),
        type_=sa.String(20),
        existing_nullable=False,
    )


def downgrade() -> None:
    """Revert key_prefix column length."""
    op.alter_column(
        "api_keys",
        "key_prefix",
        existing_type=sa.String(20),
        type_=sa.String(16),
        existing_nullable=False,
    )
