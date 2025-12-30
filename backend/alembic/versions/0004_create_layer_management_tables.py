"""create_layer_management_tables

Revision ID: 0004
Revises: 0003
Create Date: 2025-12-24 10:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0004'
down_revision: str | Sequence[str] | None = '0003'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create tables for user layers, public datasets, and storage tracking."""

    # Create user_layers table - metadata for user's custom uploaded layers
    op.create_table(
        'user_layers',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('layer_name', sa.String(63), nullable=False),  # PostGIS table name: geo_user_{user_id}_{name}
        sa.Column('display_name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('geometry_type', sa.String(50), nullable=False),  # Point, LineString, Polygon, MultiPolygon
        sa.Column('srid', sa.Integer(), nullable=False, server_default='4326'),
        sa.Column('feature_count', sa.Integer(), nullable=False),
        sa.Column('bounds', postgresql.JSONB(), nullable=True),  # {"minx": -74.1, "miny": 40.6, "maxx": -73.7, "maxy": 40.9}
        sa.Column('columns', postgresql.JSONB(), nullable=False),  # [{"name": "revenue", "type": "float", "nullable": true}, ...]
        sa.Column('file_size_bytes', sa.BigInteger(), nullable=False),
        sa.Column('source_filename', sa.String(255), nullable=True),
        sa.Column('is_public', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.UniqueConstraint('user_id', 'layer_name', name='uq_user_layers_user_layer_name'),
    )

    # Create indexes on user_layers
    op.create_index('idx_user_layers_user_id', 'user_layers', ['user_id'])
    op.create_index('idx_user_layers_public', 'user_layers', ['is_public'], postgresql_where=sa.text('is_public = true'))

    # Create public_datasets table - catalog of pre-loaded layers available to all users
    op.create_table(
        'public_datasets',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('layer_name', sa.String(63), nullable=False),  # PostGIS table name: geo_public_{name}
        sa.Column('display_name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('category', sa.String(100), nullable=True),  # "demographics", "infrastructure", "environment", "boundaries"
        sa.Column('geometry_type', sa.String(50), nullable=False),
        sa.Column('feature_count', sa.Integer(), nullable=True),
        sa.Column('bounds', postgresql.JSONB(), nullable=True),
        sa.Column('columns', postgresql.JSONB(), nullable=False),
        sa.Column('source_url', sa.String(500), nullable=True),
        sa.Column('source_attribution', sa.String(500), nullable=True),
        sa.Column('last_updated', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('layer_name', name='uq_public_datasets_layer_name'),
    )

    # Create index on public_datasets category for filtering
    op.create_index('idx_public_datasets_category', 'public_datasets', ['category'])

    # Create user_storage table - quota and usage tracking per user
    op.create_table(
        'user_storage',
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('layers_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_bytes', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('max_layers', sa.Integer(), nullable=False, server_default='3'),  # Free tier limit
        sa.Column('max_bytes', sa.BigInteger(), nullable=False, server_default='10485760'),  # 10MB free tier
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('user_id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    )

    # Create user_enabled_datasets table - junction table for users enabling public datasets
    op.create_table(
        'user_enabled_datasets',
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('dataset_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('enabled_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('user_id', 'dataset_id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['dataset_id'], ['public_datasets.id'], ondelete='CASCADE'),
    )

    # Create index on user_enabled_datasets for faster lookups
    op.create_index('idx_user_enabled_datasets_user_id', 'user_enabled_datasets', ['user_id'])


def downgrade() -> None:
    """Drop layer management tables."""
    op.drop_table('user_enabled_datasets')
    op.drop_table('user_storage')
    op.drop_table('public_datasets')
    op.drop_table('user_layers')
