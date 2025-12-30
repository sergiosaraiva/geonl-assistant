"""
Database models for vision analysis results.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from geoalchemy2 import Geometry
from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class VisionAnalysis(Base):
    """Model for storing vision analysis results."""

    __tablename__ = "vision_analyses"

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

    # Analysis metadata
    analysis_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    original_filename: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    content_type: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    file_size_bytes: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    # Results - flexible storage for different result types
    analysis_result: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )
    extracted_features: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )
    extracted_addresses: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    # Processing metadata
    processing_time_ms: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
    model_used: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    tokens_used: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    # Status tracking
    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        nullable=False,
    )
    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    user = relationship("User", back_populates="vision_analyses")
    addresses = relationship(
        "ExtractedAddress",
        back_populates="analysis",
        cascade="all, delete-orphan",
    )


class ExtractedAddress(Base):
    """Model for extracted and geocoded addresses."""

    __tablename__ = "extracted_addresses"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("vision_analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Address data
    raw_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    normalized_address: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    address_components: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )
    confidence: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    # Geocoding result
    geocoded_lat: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )
    geocoded_lon: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )
    geocoding_source: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )
    geocoding_accuracy: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    # Geometry for spatial queries
    geom = mapped_column(
        Geometry("POINT", srid=4326),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    analysis = relationship("VisionAnalysis", back_populates="addresses")
