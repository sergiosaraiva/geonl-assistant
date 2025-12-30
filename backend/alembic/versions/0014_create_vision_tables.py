"""Create vision analysis tables for multimodal input feature.

Revision ID: 0014
Revises: 0013_add_user_tier_column
Create Date: 2024-12-28

"""

from collections.abc import Sequence

import sqlalchemy as sa
from geoalchemy2 import Geometry
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create vision_analyses and extracted_addresses tables."""
    # Create vision_analyses table
    op.create_table(
        "vision_analyses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        # Analysis metadata
        sa.Column("analysis_type", sa.String(50), nullable=False, index=True),
        sa.Column("original_filename", sa.String(255), nullable=True),
        sa.Column("content_type", sa.String(100), nullable=True),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False),
        # Results - flexible storage for different result types
        sa.Column("analysis_result", postgresql.JSONB(), nullable=False, default=dict),
        sa.Column("extracted_features", postgresql.JSONB(), nullable=True),
        sa.Column("extracted_addresses", postgresql.JSONB(), nullable=True),
        # Processing metadata
        sa.Column("processing_time_ms", sa.Integer(), nullable=True),
        sa.Column("model_used", sa.String(100), nullable=True),
        sa.Column("tokens_used", sa.Integer(), nullable=True),
        # Status tracking
        sa.Column("status", sa.String(20), nullable=False, default="pending"),
        sa.Column("error_message", sa.Text(), nullable=True),
        # Timestamps
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )

    # Create index for efficient history queries
    op.create_index(
        "idx_vision_analyses_user_created",
        "vision_analyses",
        ["user_id", "created_at"],
    )

    # Create extracted_addresses table
    op.create_table(
        "extracted_addresses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "analysis_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("vision_analyses.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        # Address data
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("normalized_address", sa.Text(), nullable=True),
        sa.Column("address_components", postgresql.JSONB(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        # Geocoding result
        sa.Column("geocoded_lat", sa.Float(), nullable=True),
        sa.Column("geocoded_lon", sa.Float(), nullable=True),
        sa.Column("geocoding_source", sa.String(50), nullable=True),
        sa.Column("geocoding_accuracy", sa.String(20), nullable=True),
        # PostGIS geometry for spatial queries
        # Note: spatial_index=False because we create the index explicitly for control
        sa.Column(
            "geom",
            Geometry("POINT", srid=4326, spatial_index=False),
            nullable=True,
        ),
        # Timestamp
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    # Create spatial index on geometry column
    op.create_index(
        "idx_extracted_addresses_geom",
        "extracted_addresses",
        ["geom"],
        postgresql_using="gist",
    )


def downgrade() -> None:
    """Drop vision tables."""
    op.drop_index("idx_extracted_addresses_geom", table_name="extracted_addresses")
    op.drop_table("extracted_addresses")
    op.drop_index("idx_vision_analyses_user_created", table_name="vision_analyses")
    op.drop_table("vision_analyses")
