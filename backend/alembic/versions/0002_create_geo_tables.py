"""create_geo_tables

Revision ID: 0002
Revises: 0001
Create Date: 2025-12-23 09:00:00.000000

"""
from collections.abc import Sequence

import geoalchemy2
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0002'
down_revision: str | Sequence[str] | None = '0001'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create GIS tables with PostGIS extension."""

    # Enable PostGIS extension
    op.execute('CREATE EXTENSION IF NOT EXISTS postgis')

    # Create geo_parks table
    op.create_table(
        'geo_parks',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('park_type', sa.String(50), nullable=False),
        sa.Column('area_acres', sa.Float(), nullable=True),
        sa.Column('city', sa.String(100), nullable=True),
        sa.Column('state', sa.String(2), nullable=True),
        sa.Column('geom', geoalchemy2.Geometry(geometry_type='POLYGON', srid=4326), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
    )

    # Create spatial index on geo_parks
    op.execute('CREATE INDEX idx_geo_parks_geom ON geo_parks USING GIST (geom)')

    # Create geo_restaurants table
    op.create_table(
        'geo_restaurants',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('cuisine', sa.String(100), nullable=False),
        sa.Column('rating', sa.Float(), nullable=True),
        sa.Column('price_range', sa.String(10), nullable=True),
        sa.Column('address', sa.String(255), nullable=True),
        sa.Column('city', sa.String(100), nullable=True),
        sa.Column('state', sa.String(2), nullable=True),
        sa.Column('geom', geoalchemy2.Geometry(geometry_type='POINT', srid=4326), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
    )

    # Create spatial index on geo_restaurants
    op.execute('CREATE INDEX idx_geo_restaurants_geom ON geo_restaurants USING GIST (geom)')

    # Create geo_hospitals table
    op.create_table(
        'geo_hospitals',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('hospital_type', sa.String(50), nullable=False),
        sa.Column('beds', sa.Integer(), nullable=True),
        sa.Column('emergency_services', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('address', sa.String(255), nullable=True),
        sa.Column('city', sa.String(100), nullable=True),
        sa.Column('state', sa.String(2), nullable=True),
        sa.Column('geom', geoalchemy2.Geometry(geometry_type='POINT', srid=4326), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
    )

    # Create spatial index on geo_hospitals
    op.execute('CREATE INDEX idx_geo_hospitals_geom ON geo_hospitals USING GIST (geom)')

    # Create geo_districts table
    op.create_table(
        'geo_districts',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('district_type', sa.String(50), nullable=False),
        sa.Column('population', sa.Integer(), nullable=True),
        sa.Column('city', sa.String(100), nullable=True),
        sa.Column('state', sa.String(2), nullable=True),
        sa.Column('geom', geoalchemy2.Geometry(geometry_type='POLYGON', srid=4326), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
    )

    # Create spatial index on geo_districts
    op.execute('CREATE INDEX idx_geo_districts_geom ON geo_districts USING GIST (geom)')

    # Create geo_flood_zones table
    op.create_table(
        'geo_flood_zones',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('zone_id', sa.String(50), nullable=False),
        sa.Column('flood_zone', sa.String(10), nullable=False),
        sa.Column('zone_subtype', sa.String(50), nullable=True),
        sa.Column('risk_level', sa.String(20), nullable=False),
        sa.Column('geom', geoalchemy2.Geometry(geometry_type='POLYGON', srid=4326), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
    )

    # Create spatial index on geo_flood_zones
    op.execute('CREATE INDEX idx_geo_flood_zones_geom ON geo_flood_zones USING GIST (geom)')


def downgrade() -> None:
    """Drop all GIS tables."""
    op.drop_table('geo_flood_zones')
    op.drop_table('geo_districts')
    op.drop_table('geo_hospitals')
    op.drop_table('geo_restaurants')
    op.drop_table('geo_parks')

    # Note: We don't drop PostGIS extension as other tables might depend on it
