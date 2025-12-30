"""
Site Selection Service - Score locations for business placement.

Provides heuristic-based scoring for potential business locations based on:
- Foot traffic proxy (nearby POIs, road density)
- Competition density (similar businesses within radius)
- Demographics (income, population density)
- Accessibility (transit stops, parking)
- Complementary businesses nearby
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
    LocationInput,
    ScoreFactor,
    SiteScoreRequest,
    SiteScoreResponse,
)

logger = logging.getLogger(__name__)


# =============================================================================
# Configuration: Business Type Weights and Mappings
# =============================================================================

# Weight configurations by business type
BUSINESS_WEIGHTS: dict[str, dict[str, float]] = {
    "coffee_shop": {
        "foot_traffic": 0.30,
        "competition": 0.20,
        "demographics": 0.20,
        "accessibility": 0.15,
        "complementary": 0.15,
    },
    "restaurant": {
        "foot_traffic": 0.25,
        "competition": 0.20,
        "demographics": 0.25,
        "accessibility": 0.15,
        "complementary": 0.15,
    },
    "retail": {
        "foot_traffic": 0.30,
        "competition": 0.25,
        "demographics": 0.20,
        "accessibility": 0.15,
        "complementary": 0.10,
    },
    "grocery": {
        "foot_traffic": 0.15,
        "competition": 0.25,
        "demographics": 0.30,
        "accessibility": 0.20,
        "complementary": 0.10,
    },
    "gym_fitness": {
        "foot_traffic": 0.15,
        "competition": 0.25,
        "demographics": 0.30,
        "accessibility": 0.20,
        "complementary": 0.10,
    },
    "pharmacy": {
        "foot_traffic": 0.20,
        "competition": 0.20,
        "demographics": 0.25,
        "accessibility": 0.25,
        "complementary": 0.10,
    },
    "bank": {
        "foot_traffic": 0.25,
        "competition": 0.20,
        "demographics": 0.25,
        "accessibility": 0.20,
        "complementary": 0.10,
    },
    "healthcare": {
        "foot_traffic": 0.10,
        "competition": 0.15,
        "demographics": 0.30,
        "accessibility": 0.35,
        "complementary": 0.10,
    },
    # Default weights for other business types
    "default": {
        "foot_traffic": 0.25,
        "competition": 0.20,
        "demographics": 0.25,
        "accessibility": 0.20,
        "complementary": 0.10,
    },
}

# Competition categories mapping
COMPETITION_CATEGORIES: dict[str, list[str]] = {
    "coffee_shop": ["cafe", "coffee", "bakery", "tea"],
    "restaurant": ["restaurant", "dining", "food", "eatery", "bistro"],
    "retail": ["shop", "store", "retail", "boutique"],
    "grocery": ["grocery", "supermarket", "market", "food store"],
    "gym_fitness": ["gym", "fitness", "health club", "sports"],
    "pharmacy": ["pharmacy", "drugstore", "chemist"],
    "bank": ["bank", "credit union", "atm"],
    "healthcare": ["hospital", "clinic", "medical", "doctor", "healthcare"],
}

# Complementary business categories
COMPLEMENTARY_CATEGORIES: dict[str, list[str]] = {
    "coffee_shop": ["office", "university", "bookstore", "coworking"],
    "restaurant": ["hotel", "theater", "entertainment", "shopping"],
    "retail": ["restaurant", "cafe", "entertainment", "parking"],
    "grocery": ["residential", "pharmacy", "bank"],
    "gym_fitness": ["health food", "sports store", "wellness"],
    "pharmacy": ["hospital", "clinic", "grocery", "medical"],
}

# Grade thresholds
GRADE_THRESHOLDS = [
    (90, "A"),
    (85, "A-"),
    (80, "B+"),
    (75, "B"),
    (70, "B-"),
    (65, "C+"),
    (60, "C"),
    (55, "C-"),
    (50, "D+"),
    (45, "D"),
    (40, "D-"),
    (0, "F"),
]


# =============================================================================
# Exceptions
# =============================================================================


class SiteSelectionError(Exception):
    """Base exception for site selection errors."""
    pass


class InsufficientDataError(SiteSelectionError):
    """Raised when there's not enough data to compute a score."""
    pass


# =============================================================================
# Service Class
# =============================================================================


class SiteSelectionService:
    """
    Service for computing site selection scores.

    Uses heuristic-based scoring to evaluate potential business locations
    based on multiple factors including foot traffic, competition,
    demographics, accessibility, and complementary businesses.
    """

    def __init__(self):
        """Initialize the site selection service."""
        self._default_tables = {
            "parks": "geo_parks",
            "restaurants": "geo_restaurants",
            "hospitals": "geo_hospitals",
        }

    async def compute_site_score(
        self,
        db: AsyncSession,
        request: SiteScoreRequest,
        user_id: UUID | None = None,
    ) -> SiteScoreResponse:
        """
        Compute site selection score for a location.

        Args:
            db: Database session
            request: Site score request with location and business type
            user_id: Optional user ID for accessing user-specific layers

        Returns:
            SiteScoreResponse with overall score and factor breakdown

        Raises:
            SiteSelectionError: If computation fails
        """
        try:
            business_type = self._normalize_business_type(request.business_type)
            weights = self._get_weights(business_type)

            # Compute individual factors
            factors = []

            # 1. Foot traffic factor
            foot_traffic = await self._compute_foot_traffic_score(
                db, request.lat, request.lng, request.radius_meters
            )
            factors.append(ScoreFactor(
                name="foot_traffic",
                score=foot_traffic["score"],
                weight=weights["foot_traffic"],
                description=foot_traffic["description"],
                details=foot_traffic.get("details"),
            ))

            # 2. Competition factor
            competition = await self._compute_competition_score(
                db, request.lat, request.lng, request.radius_meters, business_type
            )
            factors.append(ScoreFactor(
                name="competition",
                score=competition["score"],
                weight=weights["competition"],
                description=competition["description"],
                details=competition.get("details"),
            ))

            # 3. Demographics factor
            demographics = await self._compute_demographics_score(
                db, request.lat, request.lng, request.radius_meters, business_type
            )
            factors.append(ScoreFactor(
                name="demographics",
                score=demographics["score"],
                weight=weights["demographics"],
                description=demographics["description"],
                details=demographics.get("details"),
            ))

            # 4. Accessibility factor
            accessibility = await self._compute_accessibility_score(
                db, request.lat, request.lng, request.radius_meters
            )
            factors.append(ScoreFactor(
                name="accessibility",
                score=accessibility["score"],
                weight=weights["accessibility"],
                description=accessibility["description"],
                details=accessibility.get("details"),
            ))

            # 5. Complementary businesses factor
            complementary = await self._compute_complementary_score(
                db, request.lat, request.lng, request.radius_meters, business_type
            )
            factors.append(ScoreFactor(
                name="complementary_businesses",
                score=complementary["score"],
                weight=weights["complementary"],
                description=complementary["description"],
                details=complementary.get("details"),
            ))

            # Compute weighted overall score
            overall_score = self._compute_overall_score(factors)
            grade = self._score_to_grade(overall_score)

            # Generate recommendations
            recommendations = self._generate_recommendations(factors, business_type)

            return SiteScoreResponse(
                score=overall_score,
                grade=grade,
                factors=factors,
                recommendations=recommendations,
                location=LocationInput(lat=request.lat, lng=request.lng),
                business_type=business_type,
                radius_meters=request.radius_meters,
                computed_at=datetime.utcnow(),
            )

        except Exception as e:
            logger.error(f"Site selection error: {e}", exc_info=True)
            raise SiteSelectionError(f"Failed to compute site score: {e}") from e

    def _normalize_business_type(self, business_type: str | BusinessType) -> str:
        """Normalize business type to lowercase string."""
        if isinstance(business_type, BusinessType):
            return business_type.value
        return str(business_type).lower().replace(" ", "_")

    def _get_weights(self, business_type: str) -> dict[str, float]:
        """Get scoring weights for a business type."""
        return BUSINESS_WEIGHTS.get(business_type, BUSINESS_WEIGHTS["default"])

    def _compute_overall_score(self, factors: list[ScoreFactor]) -> int:
        """Compute weighted overall score from individual factors."""
        total = sum(f.score * f.weight for f in factors)
        return round(total)

    def _score_to_grade(self, score: int) -> str:
        """Convert numeric score to letter grade."""
        for threshold, grade in GRADE_THRESHOLDS:
            if score >= threshold:
                return grade
        return "F"

    async def _compute_foot_traffic_score(
        self,
        db: AsyncSession,
        lat: float,
        lng: float,
        radius: int,
    ) -> dict[str, Any]:
        """
        Compute foot traffic score based on nearby POIs.

        Uses proximity to restaurants, parks, and other high-traffic locations
        as a proxy for pedestrian activity.
        """
        try:
            # Count nearby POIs as foot traffic proxy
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
                {"lat": lat, "lng": lng, "radius": radius}
            )
            row = result.fetchone()

            restaurants = row[0] if row else 0
            parks = row[1] if row else 0
            hospitals = row[2] if row else 0

            # Calculate score based on POI density
            # More POIs = higher foot traffic potential
            total_pois = restaurants + parks + hospitals

            # Scoring logic: 0-2 POIs = low, 3-8 = medium, 9+ = high
            if total_pois >= 15:
                score = 95
                description = "Excellent foot traffic - very high POI density"
            elif total_pois >= 10:
                score = 85
                description = "Very high foot traffic - high POI density"
            elif total_pois >= 6:
                score = 70
                description = "Good foot traffic - moderate POI density"
            elif total_pois >= 3:
                score = 55
                description = "Moderate foot traffic - some nearby POIs"
            elif total_pois >= 1:
                score = 35
                description = "Low foot traffic - few nearby POIs"
            else:
                score = 20
                description = "Very low foot traffic - no nearby POIs found"

            return {
                "score": score,
                "description": description,
                "details": {
                    "nearby_restaurants": restaurants,
                    "nearby_parks": parks,
                    "nearby_hospitals": hospitals,
                    "total_pois": total_pois,
                    "radius_meters": radius,
                },
            }

        except Exception as e:
            logger.warning(f"Foot traffic computation error: {e}")
            # Return neutral score on error
            return {
                "score": 50,
                "description": "Unable to fully assess foot traffic",
                "details": {"error": str(e)},
            }

    async def _compute_competition_score(
        self,
        db: AsyncSession,
        lat: float,
        lng: float,
        radius: int,
        business_type: str,
    ) -> dict[str, Any]:
        """
        Compute competition score based on similar businesses nearby.

        Lower competition = higher score. Uses restaurant data as proxy.
        """
        try:
            # For now, use restaurant count as competition proxy
            # In production, would query specific business categories
            query = text("""
                WITH point AS (
                    SELECT ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography AS geom
                )
                SELECT COUNT(*) as competition_count
                FROM geo_restaurants r, point p
                WHERE ST_DWithin(r.geom::geography, p.geom, :radius)
            """)

            result = await db.execute(
                query,
                {"lat": lat, "lng": lng, "radius": radius}
            )
            row = result.fetchone()
            competition_count = row[0] if row else 0

            # Scoring: fewer competitors = higher score
            # 0-1 = excellent, 2-4 = good, 5-8 = moderate, 9+ = high competition
            if competition_count <= 1:
                score = 90
                description = "Minimal competition - excellent opportunity"
            elif competition_count <= 3:
                score = 75
                description = "Low competition - good market opportunity"
            elif competition_count <= 6:
                score = 55
                description = "Moderate competition - differentiation needed"
            elif competition_count <= 10:
                score = 35
                description = "High competition - saturated market"
            else:
                score = 20
                description = "Very high competition - highly saturated"

            return {
                "score": score,
                "description": description,
                "details": {
                    "similar_businesses": competition_count,
                    "business_type": business_type,
                    "radius_meters": radius,
                },
            }

        except Exception as e:
            logger.warning(f"Competition computation error: {e}")
            return {
                "score": 50,
                "description": "Unable to fully assess competition",
                "details": {"error": str(e)},
            }

    async def _compute_demographics_score(
        self,
        db: AsyncSession,
        lat: float,
        lng: float,
        radius: int,
        business_type: str,
    ) -> dict[str, Any]:
        """
        Compute demographics score based on population density and characteristics.

        Uses available geographic data to estimate population characteristics.
        """
        try:
            # Check if location is in a populated area (near parks/facilities = urban)
            query = text("""
                WITH point AS (
                    SELECT ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography AS geom
                ),
                nearby_features AS (
                    SELECT
                        (SELECT COUNT(*) FROM geo_parks pk, point p
                         WHERE ST_DWithin(pk.geom::geography, p.geom, :radius * 2)) as parks,
                        (SELECT COUNT(*) FROM geo_hospitals h, point p
                         WHERE ST_DWithin(h.geom::geography, p.geom, :radius * 2)) as hospitals,
                        (SELECT COUNT(*) FROM geo_restaurants r, point p
                         WHERE ST_DWithin(r.geom::geography, p.geom, :radius * 2)) as restaurants
                )
                SELECT parks, hospitals, restaurants FROM nearby_features
            """)

            result = await db.execute(
                query,
                {"lat": lat, "lng": lng, "radius": radius}
            )
            row = result.fetchone()

            parks = row[0] if row else 0
            hospitals = row[1] if row else 0
            restaurants = row[2] if row else 0

            # Use feature density as urbanization proxy
            total_features = parks + hospitals + restaurants

            # Different business types favor different demographics
            if business_type in ["coffee_shop", "restaurant", "retail"]:
                # These businesses prefer urban, high-density areas
                if total_features >= 15:
                    score = 90
                    description = "Urban area with high population density"
                elif total_features >= 8:
                    score = 75
                    description = "Suburban area with good population"
                elif total_features >= 3:
                    score = 55
                    description = "Mixed-density area"
                else:
                    score = 35
                    description = "Low-density area - limited customer base"
            elif business_type in ["warehouse", "gas_station"]:
                # These may prefer less urban areas
                if total_features <= 3:
                    score = 80
                    description = "Good accessibility with lower density"
                elif total_features <= 8:
                    score = 65
                    description = "Moderate urbanization level"
                else:
                    score = 50
                    description = "High-density area - consider alternatives"
            else:
                # Default scoring
                if total_features >= 10:
                    score = 80
                    description = "Urban area with good demographics"
                elif total_features >= 5:
                    score = 65
                    description = "Moderate population density"
                else:
                    score = 45
                    description = "Lower population density"

            return {
                "score": score,
                "description": description,
                "details": {
                    "urbanization_proxy": total_features,
                    "nearby_parks": parks,
                    "nearby_hospitals": hospitals,
                    "nearby_restaurants": restaurants,
                    "business_type": business_type,
                },
            }

        except Exception as e:
            logger.warning(f"Demographics computation error: {e}")
            return {
                "score": 50,
                "description": "Unable to fully assess demographics",
                "details": {"error": str(e)},
            }

    async def _compute_accessibility_score(
        self,
        db: AsyncSession,
        lat: float,
        lng: float,
        radius: int,
    ) -> dict[str, Any]:
        """
        Compute accessibility score based on nearby infrastructure.

        Considers proximity to hospitals, parks, and other key facilities.
        """
        try:
            # Check for nearby infrastructure
            query = text("""
                WITH point AS (
                    SELECT ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography AS geom
                )
                SELECT
                    (SELECT COUNT(*) FROM geo_hospitals h, point p
                     WHERE ST_DWithin(h.geom::geography, p.geom, :radius * 3)) as hospitals,
                    (SELECT COUNT(*) FROM geo_parks pk, point p
                     WHERE ST_DWithin(pk.geom::geography, p.geom, :radius)) as parks
            """)

            result = await db.execute(
                query,
                {"lat": lat, "lng": lng, "radius": radius}
            )
            row = result.fetchone()

            hospitals = row[0] if row else 0
            parks = row[1] if row else 0

            # Score based on infrastructure access
            # Hospitals nearby = good infrastructure area
            # Parks nearby = walkable/accessible area
            infrastructure_score = min(hospitals * 20, 50) + min(parks * 15, 50)
            score = min(infrastructure_score, 100)

            if score == 0:
                score = 30  # Baseline for areas with no detected infrastructure

            if score >= 80:
                description = "Excellent accessibility - well-developed infrastructure"
            elif score >= 60:
                description = "Good accessibility - adequate infrastructure"
            elif score >= 40:
                description = "Moderate accessibility - basic infrastructure"
            else:
                description = "Limited accessibility - infrastructure gaps"

            return {
                "score": score,
                "description": description,
                "details": {
                    "nearby_hospitals": hospitals,
                    "nearby_parks": parks,
                    "radius_meters": radius,
                },
            }

        except Exception as e:
            logger.warning(f"Accessibility computation error: {e}")
            return {
                "score": 50,
                "description": "Unable to fully assess accessibility",
                "details": {"error": str(e)},
            }

    async def _compute_complementary_score(
        self,
        db: AsyncSession,
        lat: float,
        lng: float,
        radius: int,
        business_type: str,
    ) -> dict[str, Any]:
        """
        Compute complementary businesses score.

        Evaluates presence of businesses that would drive traffic to the target business.
        """
        try:
            # Use existing POI data as proxy for complementary businesses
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
                     WHERE ST_DWithin(h.geom::geography, p.geom, :radius * 2)) as hospitals
            """)

            result = await db.execute(
                query,
                {"lat": lat, "lng": lng, "radius": radius}
            )
            row = result.fetchone()

            restaurants = row[0] if row else 0
            parks = row[1] if row else 0
            hospitals = row[2] if row else 0

            # Calculate complementary score based on business type
            if business_type in ["coffee_shop"]:
                # Coffee shops benefit from office areas, parks
                score = min(parks * 20 + restaurants * 10, 100)
            elif business_type in ["restaurant"]:
                # Restaurants benefit from entertainment, other restaurants
                score = min(restaurants * 8 + parks * 15, 100)
            elif business_type in ["pharmacy"]:
                # Pharmacies benefit from hospitals
                score = min(hospitals * 25 + parks * 10, 100)
            else:
                # Generic scoring
                total = restaurants + parks + hospitals
                score = min(total * 10, 100)

            if score == 0:
                score = 25  # Baseline

            if score >= 80:
                description = "Excellent synergy - many complementary businesses"
            elif score >= 60:
                description = "Good synergy - several complementary businesses"
            elif score >= 40:
                description = "Moderate synergy - some complementary businesses"
            else:
                description = "Limited synergy - few complementary businesses"

            return {
                "score": score,
                "description": description,
                "details": {
                    "nearby_restaurants": restaurants,
                    "nearby_parks": parks,
                    "nearby_hospitals": hospitals,
                    "business_type": business_type,
                },
            }

        except Exception as e:
            logger.warning(f"Complementary computation error: {e}")
            return {
                "score": 50,
                "description": "Unable to fully assess complementary businesses",
                "details": {"error": str(e)},
            }

    def _generate_recommendations(
        self,
        factors: list[ScoreFactor],
        business_type: str,
    ) -> list[str]:
        """Generate actionable recommendations based on factor scores."""
        recommendations = []

        factor_dict = {f.name: f for f in factors}

        # Foot traffic recommendations
        if factor_dict.get("foot_traffic") and factor_dict["foot_traffic"].score < 50:
            recommendations.append(
                "Consider marketing strategies to drive foot traffic, "
                "such as visible signage or promotional events."
            )

        # Competition recommendations
        if factor_dict.get("competition"):
            comp_score = factor_dict["competition"].score
            if comp_score < 40:
                recommendations.append(
                    "High competition detected. Focus on unique value propositions "
                    "and strong differentiation to stand out."
                )
            elif comp_score > 80:
                recommendations.append(
                    "Low competition presents a first-mover advantage. "
                    "Consider aggressive market capture strategies."
                )

        # Demographics recommendations
        if factor_dict.get("demographics") and factor_dict["demographics"].score < 50:
            if business_type in ["coffee_shop", "restaurant", "retail"]:
                recommendations.append(
                    "Lower population density may limit walk-in customers. "
                    "Consider delivery services or destination marketing."
                )

        # Accessibility recommendations
        if factor_dict.get("accessibility") and factor_dict["accessibility"].score < 50:
            recommendations.append(
                "Limited infrastructure nearby. Ensure adequate parking "
                "and clear directions for customers."
            )

        # Complementary recommendations
        if factor_dict.get("complementary_businesses"):
            comp_score = factor_dict["complementary_businesses"].score
            if comp_score < 50:
                recommendations.append(
                    "Few complementary businesses nearby. Consider partnerships "
                    "or cross-promotions with nearby establishments."
                )

        # Add generic positive recommendations if overall is good
        overall = sum(f.score * f.weight for f in factors)
        if overall >= 75:
            recommendations.append(
                "Strong location fundamentals. Focus on operational excellence "
                "and customer experience to maximize potential."
            )

        return recommendations[:5]  # Limit to 5 recommendations


@lru_cache(maxsize=1)
def get_site_selection_service() -> SiteSelectionService:
    """Get or create the SiteSelectionService singleton."""
    return SiteSelectionService()
