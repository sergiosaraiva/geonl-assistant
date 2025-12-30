"""create_query_history_table

Revision ID: 0003
Revises: 0002
Create Date: 2025-12-23 15:30:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0003'
down_revision: str | Sequence[str] | None = '0002'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create query_history table."""
    op.create_table(
        'query_history',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('session_id', sa.String(36), nullable=True),
        sa.Column('natural_query', sa.Text(), nullable=False),
        sa.Column('generated_sql', sa.Text(), nullable=True),
        sa.Column('result_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('execution_time_ms', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('success', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('query_intent', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )

    # Create indexes for efficient queries
    op.create_index('ix_query_history_user_id', 'query_history', ['user_id'])
    op.create_index('ix_query_history_session_id', 'query_history', ['session_id'])
    op.create_index('ix_query_history_created_at', 'query_history', ['created_at'])
    # Composite index for common query pattern (user + time descending)
    op.create_index(
        'ix_query_history_user_created',
        'query_history',
        ['user_id', sa.text('created_at DESC')]
    )


def downgrade() -> None:
    """Drop query_history table."""
    op.drop_index('ix_query_history_user_created', table_name='query_history')
    op.drop_index('ix_query_history_created_at', table_name='query_history')
    op.drop_index('ix_query_history_session_id', table_name='query_history')
    op.drop_index('ix_query_history_user_id', table_name='query_history')
    op.drop_table('query_history')
