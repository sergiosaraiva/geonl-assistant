"""Create SSO auth states table for database-backed state storage.

Revision ID: 0017
Revises: 0016
Create Date: 2024-12-29

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create sso_auth_states table for production-ready SSO state storage."""
    op.create_table(
        "sso_auth_states",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("state_key", sa.String(128), nullable=False),
        sa.Column("sso_config_id", sa.UUID(), nullable=False),
        sa.Column("state_data", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["sso_config_id"],
            ["sso_configurations.id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("state_key"),
    )

    # Create indexes for efficient lookups and cleanup
    op.create_index(
        "idx_sso_auth_state_key",
        "sso_auth_states",
        ["state_key"],
    )
    op.create_index(
        "idx_sso_auth_state_expires",
        "sso_auth_states",
        ["expires_at"],
    )
    op.create_index(
        "idx_sso_auth_state_config",
        "sso_auth_states",
        ["sso_config_id"],
    )


def downgrade() -> None:
    """Drop sso_auth_states table."""
    op.drop_index("idx_sso_auth_state_config", table_name="sso_auth_states")
    op.drop_index("idx_sso_auth_state_expires", table_name="sso_auth_states")
    op.drop_index("idx_sso_auth_state_key", table_name="sso_auth_states")
    op.drop_table("sso_auth_states")
