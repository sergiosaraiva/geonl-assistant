"""
Database models for the Geospatial Data Observatory.

The Observatory provides curated geospatial datasets that users can enable
and query without uploading their own data.
"""
import uuid
from datetime import UTC, datetime
from enum import Enum
from typing import TYPE_CHECKING, Any

from geoalchemy2 import Geometry
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.user import User


class DatasetTier(str, Enum):
    """Dataset access tier levels."""
    FREE = "free"
    PRO = "pro"
    ENTERPRISE = "enterprise"


class ObservatoryDataset(Base):
    """
    Curated geospatial dataset available in the observatory.

    Each dataset has a corresponding PostGIS table with the naming convention:
    observatory_{category}_{slug}

    Example: observatory_demographics_census_tracts
    """

    __tablename__ = "observatory_datasets"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    slug: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
        index=True,
    )
    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    category: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    source: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    source_url: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    license: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    tier: Mapped[str] = mapped_column(
        String(20),
        default=DatasetTier.FREE.value,
        nullable=False,
        index=True,
    )
    geometry_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    row_count: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )
    # Bounding box stored as PostGIS geometry for spatial queries
    bbox: Mapped[Any | None] = mapped_column(
        Geometry("POLYGON", srid=4326),
        nullable=True,
    )
    update_frequency: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )
    last_updated: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    # Schema definition for columns (JSON array of column definitions)
    schema: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )
    # Tags for searchability
    tags: Mapped[list[str] | None] = mapped_column(
        ARRAY(Text),
        nullable=True,
    )
    # Sample data for preview (first 5 features as GeoJSON)
    sample_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    enabled_by_users: Mapped[list["UserObservatoryAccess"]] = relationship(
        "UserObservatoryAccess",
        back_populates="dataset",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("idx_observatory_category_tier", "category", "tier"),
        Index("idx_observatory_tags", "tags", postgresql_using="gin"),
    )

    def get_table_name(self) -> str:
        """
        Get the PostGIS table name for this dataset.

        Format: observatory_{category}_{slug}
        """
        # Sanitize category and slug for table name
        safe_category = self.category.lower().replace("-", "_").replace(" ", "_")
        safe_slug = self.slug.lower().replace("-", "_").replace(" ", "_")
        return f"observatory_{safe_category}_{safe_slug}"


class UserObservatoryAccess(Base):
    """
    Junction table tracking which observatory datasets users have enabled.

    When a user enables a dataset, they can include it in their natural
    language queries.
    """

    __tablename__ = "user_observatory_access"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("observatory_datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    enabled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="observatory_datasets",
    )
    dataset: Mapped["ObservatoryDataset"] = relationship(
        "ObservatoryDataset",
        back_populates="enabled_by_users",
    )

    __table_args__ = (
        Index("idx_user_observatory_unique", "user_id", "dataset_id", unique=True),
    )


class UserTier(str, Enum):
    """User subscription tier levels."""
    FREE = "free"
    PRO = "pro"
    ENTERPRISE = "enterprise"


# Constants for tier permissions
TIER_PERMISSIONS = {
    UserTier.FREE: {
        "allowed_dataset_tiers": [DatasetTier.FREE],
        "max_enabled_datasets": 10,
        "query_rate_limit_per_minute": 60,
    },
    UserTier.PRO: {
        "allowed_dataset_tiers": [DatasetTier.FREE, DatasetTier.PRO],
        "max_enabled_datasets": 50,
        "query_rate_limit_per_minute": 300,
    },
    UserTier.ENTERPRISE: {
        "allowed_dataset_tiers": [DatasetTier.FREE, DatasetTier.PRO, DatasetTier.ENTERPRISE],
        "max_enabled_datasets": -1,  # Unlimited
        "query_rate_limit_per_minute": 1000,
    },
}
