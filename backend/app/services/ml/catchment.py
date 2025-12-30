"""
Catchment Analysis Service - Generate drive-time/walk-time polygons.

Provides catchment area analysis for location planning:
- Drive-time polygons (5, 10, 15, 30 min)
- Walk-time zones (5, 10, 15 min)
- Bike-time zones
- Transit accessibility
- Demographics within catchment
- POI counts within catchment
"""
import logging
import math
from datetime import datetime
from functools import lru_cache
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.analytics import (
    CatchmentRequest,
    CatchmentResponse,
    DemographicsBreakdown,
    LocationInput,
    TravelMode,
)

logger = logging.getLogger(__name__)


# =============================================================================
# Configuration
# =============================================================================

# Average speeds for travel modes (meters per minute)
TRAVEL_SPEEDS: dict[str, float] = {
    "drive": 500,      # ~30 km/h urban driving
    "walk": 83,        # ~5 km/h walking
    "bike": 250,       # ~15 km/h cycling
    "transit": 333,    # ~20 km/h average transit
}

# Buffer simplification tolerance (degrees, ~111m per degree)
SIMPLIFICATION_TOLERANCE = 0.001

# Population density estimates (people per sq km by area type)
POPULATION_DENSITY: dict[str, float] = {
    "urban": 5000,
    "suburban": 2000,
    "rural": 200,
}


# =============================================================================
# Exceptions
# =============================================================================


class CatchmentError(Exception):
    """Base exception for catchment analysis errors."""
    pass


class InvalidCatchmentParameters(CatchmentError):
    """Raised for invalid catchment parameters."""
    pass


# =============================================================================
# Service Class
# =============================================================================


class CatchmentService:
    """
    Service for computing catchment areas and demographics.

    Uses buffer-based isochrone approximation with PostGIS.
    In production, would use road network routing for more accurate isochrones.
    """

    async def compute_catchment(
        self,
        db: AsyncSession,
        request: CatchmentRequest,
        user_id: UUID | None = None,
    ) -> CatchmentResponse:
        """
        Compute catchment area for a location.

        Args:
            db: Database session
            request: Catchment request with location, mode, and time
            user_id: Optional user ID for user-specific data

        Returns:
            CatchmentResponse with polygon, area, and demographics

        Raises:
            CatchmentError: If computation fails
        """
        try:
            mode = self._normalize_mode(request.mode)
            radius_meters = self._calculate_radius(mode, request.minutes)

            # Generate catchment polygon using PostGIS buffer
            polygon_geojson, area_sq_km = await self._generate_catchment_polygon(
                db, request.lat, request.lng, radius_meters
            )

            # Compute demographics if requested
            demographics = None
            population = None
            households = None

            if request.include_demographics:
                demographics, population, households = await self._compute_demographics(
                    db, request.lat, request.lng, radius_meters, area_sq_km
                )

            # Count POIs within catchment
            poi_counts = await self._count_pois_in_catchment(
                db, request.lat, request.lng, radius_meters
            )

            return CatchmentResponse(
                polygon=polygon_geojson,
                area_sq_km=area_sq_km,
                population=population,
                households=households,
                demographics=demographics,
                poi_counts=poi_counts,
                location=LocationInput(lat=request.lat, lng=request.lng),
                mode=mode,
                minutes=request.minutes,
                computed_at=datetime.utcnow(),
            )

        except Exception as e:
            logger.error(f"Catchment analysis error: {e}", exc_info=True)
            raise CatchmentError(f"Failed to compute catchment: {e}") from e

    def _normalize_mode(self, mode: str | TravelMode) -> str:
        """Normalize travel mode to lowercase string."""
        if isinstance(mode, TravelMode):
            return mode.value
        return str(mode).lower()

    def _calculate_radius(self, mode: str, minutes: int) -> float:
        """Calculate catchment radius in meters based on mode and time."""
        speed = TRAVEL_SPEEDS.get(mode, TRAVEL_SPEEDS["drive"])
        return speed * minutes

    async def _generate_catchment_polygon(
        self,
        db: AsyncSession,
        lat: float,
        lng: float,
        radius_meters: float,
    ) -> tuple[dict[str, Any], float]:
        """
        Generate catchment polygon using PostGIS buffer.

        Returns:
            Tuple of (GeoJSON polygon dict, area in sq km)
        """
        # Use PostGIS to create buffer and return as GeoJSON
        query = text("""
            WITH buffered AS (
                SELECT ST_Buffer(
                    ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography,
                    :radius
                )::geometry AS geom
            ),
            simplified AS (
                SELECT ST_SimplifyPreserveTopology(geom, :tolerance) AS geom
                FROM buffered
            )
            SELECT
                ST_AsGeoJSON(geom)::json AS geojson,
                ST_Area(geom::geography) / 1000000 AS area_sq_km
            FROM simplified
        """)

        result = await db.execute(
            query,
            {
                "lat": lat,
                "lng": lng,
                "radius": radius_meters,
                "tolerance": SIMPLIFICATION_TOLERANCE,
            }
        )
        row = result.fetchone()

        if not row:
            # Fallback: generate simple circular polygon in Python
            return self._generate_fallback_polygon(lat, lng, radius_meters)

        geojson = row[0]
        area_sq_km = row[1]

        return geojson, round(area_sq_km, 2)

    def _generate_fallback_polygon(
        self,
        lat: float,
        lng: float,
        radius_meters: float,
    ) -> tuple[dict[str, Any], float]:
        """Generate a simple circular polygon as fallback."""
        # Convert radius to approximate degrees
        # 1 degree latitude ≈ 111 km
        radius_deg = radius_meters / 111000

        # Generate circle points (32 segments)
        num_points = 32
        coordinates = []
        for i in range(num_points + 1):
            angle = 2 * math.pi * i / num_points
            point_lat = lat + radius_deg * math.cos(angle)
            # Adjust longitude for latitude (narrower at higher latitudes)
            point_lng = lng + radius_deg * math.sin(angle) / math.cos(math.radians(lat))
            coordinates.append([point_lng, point_lat])

        polygon = {
            "type": "Polygon",
            "coordinates": [coordinates],
        }

        # Calculate area (approximate)
        area_sq_km = math.pi * (radius_meters / 1000) ** 2

        return polygon, round(area_sq_km, 2)

    async def _compute_demographics(
        self,
        db: AsyncSession,
        lat: float,
        lng: float,
        radius_meters: float,
        area_sq_km: float,
    ) -> tuple[DemographicsBreakdown | None, int | None, int | None]:
        """
        Estimate demographics for the catchment area.

        Uses POI density as urbanization proxy to estimate population.
        """
        try:
            # Count features to estimate urbanization level
            query = text("""
                WITH point AS (
                    SELECT ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography AS geom
                )
                SELECT
                    (SELECT COUNT(*) FROM geo_restaurants r, point p
                     WHERE ST_DWithin(r.geom::geography, p.geom, :radius)) as restaurants,
                    (SELECT COUNT(*) FROM geo_parks pk, point p
                     WHERE ST_DWithin(pk.geom::geography, p.geom, :radius)) as parks,
                    (SELECT COUNT(*) FROM geo_hospitals h, point p
                     WHERE ST_DWithin(h.geom::geography, p.geom, :radius)) as hospitals
            """)

            result = await db.execute(
                query,
                {"lat": lat, "lng": lng, "radius": radius_meters}
            )
            row = result.fetchone()

            restaurants = row[0] if row else 0
            parks = row[1] if row else 0
            hospitals = row[2] if row else 0
            total_features = restaurants + parks + hospitals

            # Estimate population density based on feature density
            if total_features >= 15:
                density = POPULATION_DENSITY["urban"]
            elif total_features >= 5:
                density = POPULATION_DENSITY["suburban"]
            else:
                density = POPULATION_DENSITY["rural"]

            # Calculate estimated population
            population = int(area_sq_km * density)
            households = int(population / 2.5)  # Average household size

            # Create demographics breakdown with estimated values
            demographics = DemographicsBreakdown(
                population=population,
                households=households,
                population_density=density,
                # These would come from actual census data in production
                median_income=None,
                median_age=None,
                income_brackets=None,
                age_distribution=None,
            )

            return demographics, population, households

        except Exception as e:
            logger.warning(f"Demographics computation error: {e}")
            # Return estimates based on area alone
            estimated_pop = int(area_sq_km * 2000)  # Suburban default
            return None, estimated_pop, int(estimated_pop / 2.5)

    async def _count_pois_in_catchment(
        self,
        db: AsyncSession,
        lat: float,
        lng: float,
        radius_meters: float,
    ) -> dict[str, int]:
        """Count POIs by category within the catchment area."""
        try:
            query = text("""
                WITH point AS (
                    SELECT ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography AS geom
                )
                SELECT
                    (SELECT COUNT(*) FROM geo_restaurants r, point p
                     WHERE ST_DWithin(r.geom::geography, p.geom, :radius)) as restaurants,
                    (SELECT COUNT(*) FROM geo_parks pk, point p
                     WHERE ST_DWithin(pk.geom::geography, p.geom, :radius)) as parks,
                    (SELECT COUNT(*) FROM geo_hospitals h, point p
                     WHERE ST_DWithin(h.geom::geography, p.geom, :radius)) as hospitals
            """)

            result = await db.execute(
                query,
                {"lat": lat, "lng": lng, "radius": radius_meters}
            )
            row = result.fetchone()

            return {
                "restaurants": row[0] if row else 0,
                "parks": row[1] if row else 0,
                "hospitals": row[2] if row else 0,
            }

        except Exception as e:
            logger.warning(f"POI count error: {e}")
            return {}

    async def generate_multi_ring_catchment(
        self,
        db: AsyncSession,
        lat: float,
        lng: float,
        mode: str,
        time_intervals: list[int],
    ) -> list[dict[str, Any]]:
        """
        Generate multiple catchment rings for different time intervals.

        Useful for visualizing 5/10/15/30 minute zones.

        Args:
            db: Database session
            lat: Latitude
            lng: Longitude
            mode: Travel mode
            time_intervals: List of time intervals in minutes

        Returns:
            List of catchment results for each interval
        """
        results = []

        for minutes in sorted(time_intervals):
            request = CatchmentRequest(
                lat=lat,
                lng=lng,
                mode=mode,
                minutes=minutes,
                include_demographics=False,  # Only for outermost ring
            )

            catchment = await self.compute_catchment(db, request)
            results.append({
                "minutes": minutes,
                "polygon": catchment.polygon,
                "area_sq_km": catchment.area_sq_km,
            })

        return results


@lru_cache(maxsize=1)
def get_catchment_service() -> CatchmentService:
    """Get or create the CatchmentService singleton."""
    return CatchmentService()
