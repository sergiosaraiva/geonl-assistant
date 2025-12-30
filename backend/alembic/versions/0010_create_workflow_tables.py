"""Create workflow tables for agentic GIS.

Revision ID: 0010
Revises: 0009_increase_key_prefix_length
Create Date: 2024-12-26

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create workflows and workflow_steps tables."""
    # Create workflows table
    op.create_table(
        "workflows",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("goal", sa.Text(), nullable=False),
        sa.Column(
            "status",
            sa.String(20),
            default="planning",
            nullable=False,
        ),
        sa.Column("plan", postgresql.JSONB(), nullable=True),
        sa.Column("current_step", sa.Integer(), default=0, nullable=False),
        sa.Column("results", postgresql.JSONB(), nullable=True),
        sa.Column("final_summary", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )

    # Create workflow_steps table
    op.create_table(
        "workflow_steps",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "workflow_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workflows.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("step_number", sa.Integer(), nullable=False),
        sa.Column("operation_type", sa.String(50), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("parameters", postgresql.JSONB(), nullable=True),
        sa.Column("depends_on", postgresql.JSONB(), nullable=True, default=[]),
        sa.Column(
            "status",
            sa.String(20),
            default="pending",
            nullable=False,
        ),
        sa.Column("result", postgresql.JSONB(), nullable=True),
        sa.Column("result_count", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )

    # Create indexes for workflows table
    op.create_index(
        "ix_workflows_user_status",
        "workflows",
        ["user_id", "status"],
    )
    op.create_index(
        "ix_workflows_status",
        "workflows",
        ["status"],
    )
    op.create_index(
        "ix_workflows_created_at",
        "workflows",
        ["created_at"],
    )

    # Create indexes and constraints for workflow_steps table
    op.create_index(
        "ix_workflow_steps_workflow_number",
        "workflow_steps",
        ["workflow_id", "step_number"],
    )
    op.create_index(
        "ix_workflow_steps_status",
        "workflow_steps",
        ["status"],
    )

    # Create unique constraint for workflow_id + step_number
    op.create_unique_constraint(
        "uq_workflow_steps_workflow_step_number",
        "workflow_steps",
        ["workflow_id", "step_number"],
    )


def downgrade() -> None:
    """Drop workflow tables."""
    # Drop workflow_steps constraints and indexes
    op.drop_constraint(
        "uq_workflow_steps_workflow_step_number",
        "workflow_steps",
        type_="unique",
    )
    op.drop_index("ix_workflow_steps_status", table_name="workflow_steps")
    op.drop_index("ix_workflow_steps_workflow_number", table_name="workflow_steps")

    # Drop workflows indexes
    op.drop_index("ix_workflows_created_at", table_name="workflows")
    op.drop_index("ix_workflows_status", table_name="workflows")
    op.drop_index("ix_workflows_user_status", table_name="workflows")

    # Drop tables
    op.drop_table("workflow_steps")
    op.drop_table("workflows")
