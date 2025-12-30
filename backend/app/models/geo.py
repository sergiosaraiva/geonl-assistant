"""
GIS database models for spatial data.
All tables prefixed with 'geo_' per project conventions.
Uses SRID 4326 (WGS84) for all geometries.
"""
import uuid
from datetime import UTC, datetime

from geoalchemy2 import Geometry
from sqlalchemy import Boolean, DateTime, Float, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class GeoPark(Base):
    """Parks and recreational areas."""

    __tablename__ = "geo_parks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    park_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    area_acres: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )
    city: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    state: Mapped[str | None] = mapped_column(
        String(2),
        nullable=True,
    )
    geom: Mapped[str] = mapped_column(
        Geometry(geometry_type='POLYGON', srid=4326),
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


class GeoRestaurant(Base):
    """Restaurants and food establishments."""

    __tablename__ = "geo_restaurants"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    cuisine: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    rating: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )
    price_range: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )
    address: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    city: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    state: Mapped[str | None] = mapped_column(
        String(2),
        nullable=True,
    )
    geom: Mapped[str] = mapped_column(
        Geometry(geometry_type='POINT', srid=4326),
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


class GeoHospital(Base):
    """Healthcare facilities."""

    __tablename__ = "geo_hospitals"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    hospital_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    beds: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
    emergency_services: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    address: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    city: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    state: Mapped[str | None] = mapped_column(
        String(2),
        nullable=True,
    )
    geom: Mapped[str] = mapped_column(
        Geometry(geometry_type='POINT', srid=4326),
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


class GeoDistrict(Base):
    """Administrative districts and neighborhoods."""

    __tablename__ = "geo_districts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    district_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    population: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
    city: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    state: Mapped[str | None] = mapped_column(
        String(2),
        nullable=True,
    )
    geom: Mapped[str] = mapped_column(
        Geometry(geometry_type='POLYGON', srid=4326),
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


class GeoFloodZone(Base):
    """Flood risk areas."""

    __tablename__ = "geo_flood_zones"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    zone_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    flood_zone: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
    )
    zone_subtype: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )
    risk_level: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )
    geom: Mapped[str] = mapped_column(
        Geometry(geometry_type='POLYGON', srid=4326),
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
