"""Add index on api_keys.key_prefix for faster lookups.

Revision ID: 0008
Revises: 0007
Create Date: 2025-12-25
"""
from alembic import op

# revision identifiers, used by Alembic.
revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add index on key_prefix column."""
    op.create_index(
        "ix_api_keys_key_prefix",
        "api_keys",
        ["key_prefix"],
        unique=False,
    )


def downgrade() -> None:
    """Remove index on key_prefix column."""
    op.drop_index("ix_api_keys_key_prefix", table_name="api_keys")
