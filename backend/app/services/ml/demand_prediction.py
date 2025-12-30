"""
Demand Prediction Service - Forecast visitors and revenue.

Provides demand forecasting for business locations:
- Daily visitor predictions
- Weekly/monthly projections
- Seasonality patterns
- Confidence intervals
- Factor-based analysis
"""
import logging
from datetime import datetime
from functools import lru_cache
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.analytics import (
    BusinessType,
    DemandRequest,
    DemandResponse,
    LocationInput,
    ScoreFactor,
    SeasonalityData,
)

logger = logging.getLogger(__name__)


# =============================================================================
# Configuration
# =============================================================================

# Base daily visitors by business type
BASE_VISITORS: dict[str, int] = {
    "coffee_shop": 150,
    "restaurant": 120,
    "retail": 80,
    "grocery": 300,
    "gym_fitness": 100,
    "pharmacy": 60,
    "bank": 50,
    "gas_station": 200,
    "hotel": 30,
    "healthcare": 80,
    "education": 200,
    "entertainment": 150,
    "default": 100,
}

# Population density multipliers
DENSITY_MULTIPLIERS: dict[str, float] = {
    "urban": 1.5,
    "suburban": 1.0,
    "rural": 0.5,
}

# Day of week multipliers by business type
DAY_OF_WEEK_PATTERNS: dict[str, dict[str, float]] = {
    "coffee_shop": {
        "monday": 1.1, "tuesday": 1.0, "wednesday": 1.0, "thursday": 1.0,
        "friday": 1.2, "saturday": 1.3, "sunday": 0.8,
    },
    "restaurant": {
        "monday": 0.7, "tuesday": 0.8, "wednesday": 0.9, "thursday": 0.9,
        "friday": 1.3, "saturday": 1.4, "sunday": 1.0,
    },
    "retail": {
        "monday": 0.7, "tuesday": 0.8, "wednesday": 0.8, "thursday": 0.9,
        "friday": 1.2, "saturday": 1.5, "sunday": 1.1,
    },
    "grocery": {
        "monday": 0.8, "tuesday": 0.9, "wednesday": 1.0, "thursday": 1.0,
        "friday": 1.2, "saturday": 1.3, "sunday": 0.8,
    },
    "default": {
        "monday": 0.9, "tuesday": 0.9, "wednesday": 1.0, "thursday": 1.0,
        "friday": 1.1, "saturday": 1.1, "sunday": 0.9,
    },
}

# Monthly seasonality (1.0 = average)
MONTHLY_PATTERNS: dict[str, dict[str, float]] = {
    "coffee_shop": {
        "1": 0.9, "2": 0.9, "3": 1.0, "4": 1.0, "5": 1.0, "6": 0.8,
        "7": 0.8, "8": 0.9, "9": 1.1, "10": 1.1, "11": 1.1, "12": 1.2,
    },
    "restaurant": {
        "1": 0.8, "2": 1.1, "3": 1.0, "4": 1.0, "5": 1.1, "6": 1.1,
        "7": 1.0, "8": 0.9, "9": 1.0, "10": 1.0, "11": 1.1, "12": 1.2,
    },
    "retail": {
        "1": 0.7, "2": 0.8, "3": 0.9, "4": 0.9, "5": 1.0, "6": 1.0,
        "7": 0.9, "8": 1.0, "9": 0.9, "10": 1.0, "11": 1.3, "12": 1.5,
    },
    "default": {
        "1": 0.9, "2": 0.9, "3": 1.0, "4": 1.0, "5": 1.0, "6": 1.0,
        "7": 1.0, "8": 1.0, "9": 1.0, "10": 1.0, "11": 1.1, "12": 1.1,
    },
}

# Competition impact on demand
COMPETITION_IMPACT: dict[str, float] = {
    "none": 1.0,        # 0 competitors
    "low": 0.9,         # 1-2 competitors
    "medium": 0.75,     # 3-5 competitors
    "high": 0.6,        # 6-10 competitors
    "saturated": 0.4,   # 10+ competitors
}


# =============================================================================
# Exceptions
# =============================================================================


class DemandPredictionError(Exception):
    """Base exception for demand prediction errors."""
    pass


class InsufficientDataError(DemandPredictionError):
    """Raised when there's not enough data for prediction."""
    pass


# =============================================================================
# Service Class
# =============================================================================


class DemandPredictionService:
    """
    Service for predicting visitor demand at locations.

    Uses heuristic-based forecasting combining:
    - Base demand by business type
    - Population density adjustments
    - Competition impact
    - Seasonality patterns
    """

    async def predict_demand(
        self,
        db: AsyncSession,
        request: DemandRequest,
        user_id: UUID | None = None,
    ) -> DemandResponse:
        """
        Predict demand for a location and business type.

        Args:
            db: Database session
            request: Demand request with location and business type
            user_id: Optional user ID for user-specific data

        Returns:
            DemandResponse with visitor predictions and confidence

        Raises:
            DemandPredictionError: If prediction fails
        """
        try:
            business_type = self._normalize_business_type(request.business_type)

            # Get base visitors for business type
            base_visitors = self._get_base_visitors(business_type)

            # Calculate modifiers
            density_factor = await self._get_density_factor(
                db, request.lat, request.lng, request.radius_meters
            )

            competition_factor = await self._get_competition_factor(
                db, request.lat, request.lng, request.radius_meters, business_type
            )

            foot_traffic_factor = await self._get_foot_traffic_factor(
                db, request.lat, request.lng, request.radius_meters
            )

            # Calculate daily visitors
            daily_visitors = int(
                base_visitors
                * density_factor["multiplier"]
                * competition_factor["multiplier"]
                * foot_traffic_factor["multiplier"]
            )

            # Ensure minimum viable prediction
            daily_visitors = max(daily_visitors, 10)

            # Calculate weekly and monthly
            weekly_visitors = int(daily_visitors * 6.5)  # Account for day-of-week variation
            monthly_visitors = int(daily_visitors * 28)  # Conservative month

            # Calculate confidence based on data availability
            confidence = self._calculate_confidence(
                density_factor, competition_factor, foot_traffic_factor
            )

            # Calculate confidence interval (95%)
            margin = int(daily_visitors * (1 - confidence) * 1.96)
            confidence_interval = (
                max(daily_visitors - margin, 0),
                daily_visitors + margin,
            )

            # Get seasonality data
            seasonality = self._get_seasonality(business_type)

            # Build factors list
            factors = self._build_factors(
                density_factor, competition_factor, foot_traffic_factor, business_type
            )

            # Count comparable businesses
            comparable = competition_factor.get("count", 0)

            return DemandResponse(
                daily_visitors=daily_visitors,
                weekly_visitors=weekly_visitors,
                monthly_visitors=monthly_visitors,
                confidence=confidence,
                confidence_interval=confidence_interval,
                seasonality=seasonality,
                factors=factors,
                comparable_businesses=comparable,
                location=LocationInput(lat=request.lat, lng=request.lng),
                business_type=business_type,
                computed_at=datetime.utcnow(),
            )

        except Exception as e:
            logger.error(f"Demand prediction error: {e}", exc_info=True)
            raise DemandPredictionError(f"Failed to predict demand: {e}") from e

    def _normalize_business_type(self, business_type: str | BusinessType) -> str:
        """Normalize business type to lowercase string."""
        if isinstance(business_type, BusinessType):
            return business_type.value
        return str(business_type).lower().replace(" ", "_")

    def _get_base_visitors(self, business_type: str) -> int:
        """Get base daily visitor count for business type."""
        return BASE_VISITORS.get(business_type, BASE_VISITORS["default"])

    async def _get_density_factor(
        self,
        db: AsyncSession,
        lat: float,
        lng: float,
        radius: int,
    ) -> dict[str, Any]:
        """Calculate population density factor."""
        try:
            # Use POI count as density proxy
            query = text("""
                WITH point AS (
                    SELECT ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography AS geom
                )
                SELECT
                    (SELECT COUNT(*) FROM geo_restaurants r, point p
                     WHERE ST_DWithin(r.geom::geography, p.geom, :radius * 2)) +
                    (SELECT COUNT(*) FROM geo_parks pk, point p
                     WHERE ST_DWithin(pk.geom::geography, p.geom, :radius * 2)) +
                    (SELECT COUNT(*) FROM geo_hospitals h, point p
                     WHERE ST_DWithin(h.geom::geography, p.geom, :radius * 2)) as total_pois
            """)

            result = await db.execute(
                query,
                {"lat": lat, "lng": lng, "radius": radius}
            )
            row = result.fetchone()
            total_pois = row[0] if row else 0

            # Determine density level
            if total_pois >= 20:
                level = "urban"
                multiplier = DENSITY_MULTIPLIERS["urban"]
            elif total_pois >= 8:
                level = "suburban"
                multiplier = DENSITY_MULTIPLIERS["suburban"]
            else:
                level = "rural"
                multiplier = DENSITY_MULTIPLIERS["rural"]

            return {
                "level": level,
                "multiplier": multiplier,
                "poi_count": total_pois,
                "confidence": 0.8 if total_pois > 0 else 0.5,
            }

        except Exception as e:
            logger.warning(f"Density factor error: {e}")
            return {
                "level": "suburban",
                "multiplier": 1.0,
                "confidence": 0.5,
            }

    async def _get_competition_factor(
        self,
        db: AsyncSession,
        lat: float,
        lng: float,
        radius: int,
        business_type: str,
    ) -> dict[str, Any]:
        """Calculate competition impact factor."""
        try:
            # Count nearby restaurants as competition proxy
            query = text("""
                WITH point AS (
                    SELECT ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography AS geom
                )
                SELECT COUNT(*) as count
                FROM geo_restaurants r, point p
                WHERE ST_DWithin(r.geom::geography, p.geom, :radius)
            """)

            result = await db.execute(
                query,
                {"lat": lat, "lng": lng, "radius": radius}
            )
            row = result.fetchone()
            count = row[0] if row else 0

            # Determine competition level
            if count == 0:
                level = "none"
            elif count <= 2:
                level = "low"
            elif count <= 5:
                level = "medium"
            elif count <= 10:
                level = "high"
            else:
                level = "saturated"

            multiplier = COMPETITION_IMPACT[level]

            return {
                "level": level,
                "multiplier": multiplier,
                "count": count,
                "confidence": 0.8,
            }

        except Exception as e:
            logger.warning(f"Competition factor error: {e}")
            return {
                "level": "medium",
                "multiplier": 0.75,
                "count": 0,
                "confidence": 0.5,
            }

    async def _get_foot_traffic_factor(
        self,
        db: AsyncSession,
        lat: float,
        lng: float,
        radius: int,
    ) -> dict[str, Any]:
        """Calculate foot traffic factor."""
        try:
            # Use POI density as foot traffic proxy
            query = text("""
                WITH point AS (
                    SELECT ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography AS geom
                )
                SELECT
                    (SELECT COUNT(*) FROM geo_restaurants r, point p
                     WHERE ST_DWithin(r.geom::geography, p.geom, :radius)) as restaurants,
                    (SELECT COUNT(*) FROM geo_parks pk, point p
                     WHERE ST_DWithin(pk.geom::geography, p.geom, :radius)) as parks
            """)

            result = await db.execute(
                query,
                {"lat": lat, "lng": lng, "radius": radius}
            )
            row = result.fetchone()

            restaurants = row[0] if row else 0
            parks = row[1] if row else 0
            total = restaurants + parks

            # Calculate multiplier
            if total >= 10:
                level = "high"
                multiplier = 1.3
            elif total >= 5:
                level = "medium"
                multiplier = 1.1
            elif total >= 2:
                level = "low"
                multiplier = 0.9
            else:
                level = "very_low"
                multiplier = 0.7

            return {
                "level": level,
                "multiplier": multiplier,
                "total_pois": total,
                "confidence": 0.75,
            }

        except Exception as e:
            logger.warning(f"Foot traffic factor error: {e}")
            return {
                "level": "medium",
                "multiplier": 1.0,
                "confidence": 0.5,
            }

    def _calculate_confidence(
        self,
        density_factor: dict,
        competition_factor: dict,
        foot_traffic_factor: dict,
    ) -> float:
        """Calculate overall prediction confidence."""
        confidences = [
            density_factor.get("confidence", 0.5),
            competition_factor.get("confidence", 0.5),
            foot_traffic_factor.get("confidence", 0.5),
        ]
        # Weighted average
        avg_confidence = sum(confidences) / len(confidences)
        # Add base confidence for heuristic model
        return round(min(avg_confidence * 0.9, 0.95), 2)

    def _get_seasonality(self, business_type: str) -> SeasonalityData:
        """Get seasonality patterns for business type."""
        monthly = MONTHLY_PATTERNS.get(business_type, MONTHLY_PATTERNS["default"])
        daily = DAY_OF_WEEK_PATTERNS.get(business_type, DAY_OF_WEEK_PATTERNS["default"])

        return SeasonalityData(
            monthly_multipliers=monthly,
            day_of_week_multipliers=daily,
            hourly_distribution=None,  # Could add hourly patterns
        )

    def _build_factors(
        self,
        density_factor: dict,
        competition_factor: dict,
        foot_traffic_factor: dict,
        business_type: str,
    ) -> list[ScoreFactor]:
        """Build list of factors influencing demand."""
        factors = []

        # Population density factor
        density_score = {
            "urban": 90,
            "suburban": 65,
            "rural": 35,
        }.get(density_factor.get("level", "suburban"), 50)

        factors.append(ScoreFactor(
            name="population_density",
            score=density_score,
            weight=0.35,
            description=f"{density_factor.get('level', 'unknown').title()} area with "
                       f"{density_factor.get('poi_count', 0)} nearby points of interest",
            details={"level": density_factor.get("level"), "pois": density_factor.get("poi_count")},
        ))

        # Competition factor (inverted - less competition = higher score)
        competition_score = {
            "none": 95,
            "low": 80,
            "medium": 60,
            "high": 40,
            "saturated": 20,
        }.get(competition_factor.get("level", "medium"), 50)

        factors.append(ScoreFactor(
            name="competition",
            score=competition_score,
            weight=0.30,
            description=f"{competition_factor.get('level', 'unknown').title()} competition "
                       f"({competition_factor.get('count', 0)} similar businesses nearby)",
            details={"level": competition_factor.get("level"), "count": competition_factor.get("count")},
        ))

        # Foot traffic factor
        foot_score = {
            "high": 90,
            "medium": 70,
            "low": 45,
            "very_low": 25,
        }.get(foot_traffic_factor.get("level", "medium"), 50)

        factors.append(ScoreFactor(
            name="foot_traffic",
            score=foot_score,
            weight=0.35,
            description=f"{foot_traffic_factor.get('level', 'unknown').replace('_', ' ').title()} "
                       f"foot traffic in the area",
            details={"level": foot_traffic_factor.get("level"), "total_pois": foot_traffic_factor.get("total_pois")},
        ))

        return factors


@lru_cache(maxsize=1)
def get_demand_prediction_service() -> DemandPredictionService:
    """Get or create the DemandPredictionService singleton."""
    return DemandPredictionService()
