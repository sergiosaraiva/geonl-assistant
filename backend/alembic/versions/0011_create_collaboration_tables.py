"""create_collaboration_tables

Revision ID: 0011
Revises: 0010
Create Date: 2025-12-28 10:00:00.000000

Creates tables for collaborative workspaces feature:
- workspaces: Team workspaces for collaboration
- workspace_members: Role-based membership
- shared_content: Share links with password/expiration
- comments: Comments with spatial anchoring
- published_maps: Published map configurations
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0011'
down_revision: str | Sequence[str] | None = '0010'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create collaboration tables."""

    # ==========================================================================
    # Create workspaces table
    # ==========================================================================
    op.create_table(
        'workspaces',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('owner_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('settings', postgresql.JSONB(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ondelete='CASCADE'),
    )

    # Indexes on workspaces
    op.create_index('idx_workspace_owner', 'workspaces', ['owner_id'])
    op.create_index('idx_workspace_created', 'workspaces', ['created_at'])

    # ==========================================================================
    # Create workspace_members table
    # ==========================================================================
    op.create_table(
        'workspace_members',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('workspace_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('role', sa.String(20), nullable=False, server_default='viewer'),
        sa.Column('invited_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('invited_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('accepted_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['invited_by'], ['users.id'], ondelete='SET NULL'),
        sa.UniqueConstraint('workspace_id', 'user_id', name='uq_workspace_user'),
    )

    # Indexes on workspace_members
    op.create_index('idx_member_workspace_user', 'workspace_members', ['workspace_id', 'user_id'])
    op.create_index('idx_member_user', 'workspace_members', ['user_id'])

    # ==========================================================================
    # Create shared_content table
    # ==========================================================================
    op.create_table(
        'shared_content',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('workspace_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('content_type', sa.String(50), nullable=False),
        sa.Column('content_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('share_token', sa.String(64), unique=True, nullable=False),
        sa.Column('visibility', sa.String(20), nullable=False, server_default='private'),
        sa.Column('password_hash', sa.String(255), nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('view_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='CASCADE'),
    )

    # Indexes on shared_content
    op.create_index('idx_shared_token', 'shared_content', ['share_token'])
    op.create_index('idx_shared_content', 'shared_content', ['content_type', 'content_id'])
    op.create_index('idx_shared_created_by', 'shared_content', ['created_by'])
    op.create_index('idx_shared_expires', 'shared_content', ['expires_at'])

    # ==========================================================================
    # Create comments table with PostGIS geometry
    # ==========================================================================
    op.create_table(
        'comments',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('workspace_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('content_type', sa.String(50), nullable=False),
        sa.Column('content_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('parent_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['parent_id'], ['comments.id'], ondelete='CASCADE'),
    )

    # Add geometry column using raw SQL (GeoAlchemy2 pattern)
    op.execute("SELECT AddGeometryColumn('comments', 'geometry', 4326, 'POINT', 2)")

    # Indexes on comments
    op.create_index('idx_comment_workspace', 'comments', ['workspace_id'])
    op.create_index('idx_comment_content', 'comments', ['content_type', 'content_id'])
    op.create_index('idx_comment_user', 'comments', ['user_id'])
    op.create_index('idx_comment_parent', 'comments', ['parent_id'])
    op.create_index('idx_comment_created', 'comments', ['created_at'])

    # Spatial index for geometry column
    op.execute("CREATE INDEX idx_comment_geometry ON comments USING GIST (geometry)")

    # ==========================================================================
    # Create published_maps table
    # ==========================================================================
    op.create_table(
        'published_maps',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('workspace_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('title', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('slug', sa.String(100), unique=True, nullable=False),
        sa.Column('config', postgresql.JSONB(), nullable=False, server_default='{}'),
        sa.Column('is_public', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('custom_domain', sa.String(255), unique=True, nullable=True),
        sa.Column('view_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='CASCADE'),
    )

    # Indexes on published_maps
    op.create_index('idx_published_slug', 'published_maps', ['slug'])
    op.create_index('idx_published_workspace', 'published_maps', ['workspace_id'])
    op.create_index('idx_published_creator', 'published_maps', ['created_by'])
    op.create_index('idx_published_public', 'published_maps', ['is_public'], postgresql_where=sa.text('is_public = true'))


def downgrade() -> None:
    """Drop collaboration tables."""
    op.drop_table('published_maps')
    op.drop_table('comments')
    op.drop_table('shared_content')
    op.drop_table('workspace_members')
    op.drop_table('workspaces')
