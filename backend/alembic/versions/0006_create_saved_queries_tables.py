"""create_saved_queries_tables

Revision ID: 0006
Revises: 0005
Create Date: 2025-12-25 01:30:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0006'
down_revision: str | Sequence[str] | None = '0005'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create saved_queries and saved_query_views tables."""
    # Create saved_queries table
    op.create_table(
        'saved_queries',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        # Query content
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('natural_query', sa.Text(), nullable=False),
        sa.Column('query_intent', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        # Sharing
        sa.Column('is_public', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('share_token', postgresql.UUID(as_uuid=True), nullable=True, unique=True),
        # Metadata
        sa.Column('tags', postgresql.ARRAY(sa.String(50)), nullable=False, server_default='{}'),
        sa.Column('run_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('last_run_at', sa.DateTime(timezone=True), nullable=True),
        # Timestamps
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        # Constraints
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("LENGTH(TRIM(name)) > 0", name='name_not_empty'),
    )

    # Create indexes for saved_queries
    op.create_index('ix_saved_queries_user_id', 'saved_queries', ['user_id'])
    op.create_index(
        'ix_saved_queries_public',
        'saved_queries',
        ['is_public'],
        postgresql_where=sa.text('is_public = true')
    )
    op.create_index(
        'ix_saved_queries_share_token',
        'saved_queries',
        ['share_token'],
        postgresql_where=sa.text('share_token IS NOT NULL')
    )
    op.create_index(
        'ix_saved_queries_tags',
        'saved_queries',
        ['tags'],
        postgresql_using='gin'
    )

    # Create saved_query_views table
    op.create_table(
        'saved_query_views',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('query_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('viewer_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('viewed_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['query_id'], ['saved_queries.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['viewer_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )

    # Create index for saved_query_views
    op.create_index('ix_saved_query_views_query_id', 'saved_query_views', ['query_id'])


def downgrade() -> None:
    """Drop saved_queries and saved_query_views tables."""
    # Drop saved_query_views first (has FK to saved_queries)
    op.drop_index('ix_saved_query_views_query_id', table_name='saved_query_views')
    op.drop_table('saved_query_views')

    # Drop saved_queries indexes
    op.drop_index('ix_saved_queries_tags', table_name='saved_queries')
    op.drop_index('ix_saved_queries_share_token', table_name='saved_queries')
    op.drop_index('ix_saved_queries_public', table_name='saved_queries')
    op.drop_index('ix_saved_queries_user_id', table_name='saved_queries')
    op.drop_table('saved_queries')
