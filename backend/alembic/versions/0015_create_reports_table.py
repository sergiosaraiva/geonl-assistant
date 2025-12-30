"""Create reports table for natural language report generation feature.

Revision ID: 0015
Revises: 0014
Create Date: 2024-12-28

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create reports table."""
    op.create_table(
        "reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "workflow_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workflows.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column(
            "query_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            index=True,
        ),
        # Report metadata
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("report_type", sa.String(50), nullable=False),
        sa.Column("format", sa.String(20), nullable=False),
        sa.Column("template", sa.String(100), nullable=True),
        # Content
        sa.Column("sections", postgresql.JSONB(), nullable=False, default=dict),
        sa.Column("generated_content", sa.Text(), nullable=True),
        # Generation status
        sa.Column("status", sa.String(20), nullable=False, default="pending"),
        sa.Column("error_message", sa.Text(), nullable=True),
        # File storage
        sa.Column("file_path", sa.Text(), nullable=True),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=True),
        # Timestamps
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        # Sharing
        sa.Column("share_token", sa.String(64), nullable=True, unique=True),
        sa.Column("is_public", sa.Boolean(), nullable=False, default=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("view_count", sa.Integer(), nullable=False, default=0),
    )

    # Create indexes for efficient queries
    op.create_index(
        "idx_reports_user_created",
        "reports",
        ["user_id", "created_at"],
    )
    op.create_index(
        "idx_reports_status",
        "reports",
        ["status"],
    )
    op.create_index(
        "idx_reports_report_type",
        "reports",
        ["report_type"],
    )


def downgrade() -> None:
    """Drop reports table."""
    op.drop_index("idx_reports_report_type", table_name="reports")
    op.drop_index("idx_reports_status", table_name="reports")
    op.drop_index("idx_reports_user_created", table_name="reports")
    op.drop_table("reports")
