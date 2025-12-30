"""Create template tables for analysis wizards.

Revision ID: 0012
Revises: 0011_create_collaboration_tables
Create Date: 2024-12-28

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create templates and template_executions tables."""
    # Create templates table
    op.create_table(
        "templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(100), nullable=False, unique=True, index=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("short_description", sa.String(500), nullable=True),
        sa.Column("category", sa.String(50), nullable=False, default="custom"),
        sa.Column("tags", postgresql.ARRAY(sa.String(50)), nullable=False, default=[]),
        sa.Column("definition", postgresql.JSONB(), nullable=False),
        sa.Column("icon", sa.String(100), nullable=True),
        sa.Column("thumbnail_url", sa.String(500), nullable=True),
        sa.Column("color", sa.String(20), nullable=True),
        sa.Column("is_system", sa.Boolean(), nullable=False, default=False),
        sa.Column("is_public", sa.Boolean(), nullable=False, default=False),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column("use_count", sa.Integer(), nullable=False, default=0),
        sa.Column("featured_order", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
            nullable=False,
        ),
    )

    # Create template_executions table
    op.create_table(
        "template_executions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "template_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("templates.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("inputs", postgresql.JSONB(), nullable=False),
        sa.Column(
            "workflow_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workflows.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(20), nullable=False, default="pending"),
        sa.Column("result_summary", postgresql.JSONB(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )

    # Create indexes for templates table
    op.create_index("ix_templates_category", "templates", ["category"])
    op.create_index("ix_templates_is_active", "templates", ["is_active"])
    op.create_index("ix_templates_is_public", "templates", ["is_public"])
    op.create_index("ix_templates_is_system", "templates", ["is_system"])
    op.create_index("ix_templates_featured_order", "templates", ["featured_order"])
    op.create_index("ix_templates_use_count", "templates", ["use_count"])

    # Create indexes for template_executions table
    op.create_index("ix_template_executions_status", "template_executions", ["status"])
    op.create_index(
        "ix_template_executions_user_template",
        "template_executions",
        ["user_id", "template_id"],
    )


def downgrade() -> None:
    """Drop template tables."""
    # Drop template_executions indexes
    op.drop_index("ix_template_executions_user_template", table_name="template_executions")
    op.drop_index("ix_template_executions_status", table_name="template_executions")

    # Drop templates indexes
    op.drop_index("ix_templates_use_count", table_name="templates")
    op.drop_index("ix_templates_featured_order", table_name="templates")
    op.drop_index("ix_templates_is_system", table_name="templates")
    op.drop_index("ix_templates_is_public", table_name="templates")
    op.drop_index("ix_templates_is_active", table_name="templates")
    op.drop_index("ix_templates_category", table_name="templates")

    # Drop tables (order matters due to foreign keys)
    op.drop_table("template_executions")
    op.drop_table("templates")
