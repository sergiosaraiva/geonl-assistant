"""
Database models for user layers, public datasets, and storage management.
"""
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class UserLayer(Base):
    """User's custom uploaded layer metadata."""

    __tablename__ = "user_layers"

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
    layer_name: Mapped[str] = mapped_column(
        String(63),
        nullable=False,
    )
    display_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    geometry_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    srid: Mapped[int] = mapped_column(
        Integer,
        default=4326,
        nullable=False,
    )
    feature_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    bounds: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )
    columns: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
    )
    file_size_bytes: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )
    source_filename: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    is_public: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationship to user
    user = relationship("User", back_populates="layers")

    def get_table_name(self) -> str:
        """Get the actual PostGIS table name for this layer."""
        # Use first 8 chars of user_id for shorter table names
        user_prefix = str(self.user_id).replace("-", "")[:8]
        return f"geo_user_{user_prefix}_{self.layer_name}"


class PublicDataset(Base):
    """Pre-loaded public dataset available to all users."""

    __tablename__ = "public_datasets"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    layer_name: Mapped[str] = mapped_column(
        String(63),
        unique=True,
        nullable=False,
    )
    display_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    category: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        index=True,
    )
    geometry_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    feature_count: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
    bounds: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )
    columns: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
    )
    source_url: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )
    source_attribution: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )
    last_updated: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationship to enabled users
    enabled_by_users = relationship(
        "UserEnabledDataset",
        back_populates="dataset",
        cascade="all, delete-orphan",
    )


class UserStorage(Base):
    """User quota and storage usage tracking."""

    __tablename__ = "user_storage"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    layers_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    total_bytes: Mapped[int] = mapped_column(
        BigInteger,
        default=0,
        nullable=False,
    )
    max_layers: Mapped[int] = mapped_column(
        Integer,
        default=3,  # Free tier limit
        nullable=False,
    )
    max_bytes: Mapped[int] = mapped_column(
        BigInteger,
        default=10485760,  # 10MB free tier
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationship to user
    user = relationship("User", back_populates="storage")

    @property
    def storage_used_mb(self) -> float:
        """Get storage used in megabytes."""
        return self.total_bytes / (1024 * 1024)

    @property
    def storage_max_mb(self) -> float:
        """Get max storage in megabytes."""
        return self.max_bytes / (1024 * 1024)

    def can_add_layer(self, file_size_bytes: int) -> tuple[bool, str | None]:
        """Check if user can add another layer within quota."""
        if self.layers_count >= self.max_layers:
            return False, f"Layer limit reached ({self.max_layers} layers)"
        if self.total_bytes + file_size_bytes > self.max_bytes:
            return False, f"Storage limit exceeded ({self.storage_max_mb:.1f}MB max)"
        return True, None


class UserEnabledDataset(Base):
    """Junction table for users enabling public datasets."""

    __tablename__ = "user_enabled_datasets"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("public_datasets.id", ondelete="CASCADE"),
        primary_key=True,
    )
    enabled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    user = relationship("User", back_populates="enabled_datasets")
    dataset = relationship("PublicDataset", back_populates="enabled_by_users")
