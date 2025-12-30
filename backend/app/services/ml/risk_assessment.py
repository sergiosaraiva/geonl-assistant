"""
Risk Assessment Service - Evaluate location risks.

Provides risk assessment for business locations:
- Flood risk (from flood zone data)
- Crime risk (based on area characteristics)
- Competition risk (market saturation)
- Economic risk (area stability indicators)
"""
import logging
from datetime import datetime
from functools import lru_cache
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.analytics import (
    BusinessType,
    LocationInput,
    RiskCategory,
    RiskRequest,
    RiskResponse,
    RiskScore,
)

logger = logging.getLogger(__name__)


# =============================================================================
# Configuration
# =============================================================================

# Risk level thresholds
RISK_LEVELS = {
    (0, 25): "low",
    (25, 50): "medium",
    (50, 75): "high",
    (75, 100): "critical",
}

# Risk weights for overall calculation
RISK_WEIGHTS = {
    "flood": 0.30,
    "crime": 0.25,
    "competition": 0.30,
    "economic": 0.15,
}


# =============================================================================
# Exceptions
# =============================================================================


class RiskAssessmentError(Exception):
    """Base exception for risk assessment errors."""
    pass


# =============================================================================
# Service Class
# =============================================================================


class RiskAssessmentService:
    """
    Service for assessing location risks.

    Evaluates multiple risk categories:
    - Flood risk from proximity to flood zones
    - Crime risk from area characteristics
    - Competition risk from market saturation
    - Economic risk from area stability
    """

    async def assess_risk(
        self,
        db: AsyncSession,
        request: RiskRequest,
        user_id: UUID | None = None,
    ) -> RiskResponse:
        """
        Assess risks for a location.

        Args:
            db: Database session
            request: Risk request with location and optional business type
            user_id: Optional user ID for user-specific data

        Returns:
            RiskResponse with risk scores and recommendations

        Raises:
            RiskAssessmentError: If assessment fails
        """
        try:
            business_type = None
            if request.business_type:
                business_type = self._normalize_business_type(request.business_type)

            # Assess individual risks
            flood_risk = await self._assess_flood_risk(
                db, request.lat, request.lng, request.radius_meters
            )

            crime_risk = await self._assess_crime_risk(
                db, request.lat, request.lng, request.radius_meters
            )

            competition_risk = await self._assess_competition_risk(
                db, request.lat, request.lng, request.radius_meters, business_type
            )

            economic_risk = await self._assess_economic_risk(
                db, request.lat, request.lng, request.radius_meters
            )

            # Calculate overall risk score
            overall_score = self._calculate_overall_risk(
                flood_risk, crime_risk, competition_risk, economic_risk
            )
            overall_level = self._score_to_level(overall_score)

            # Generate recommendations
            recommendations = self._generate_recommendations(
                flood_risk, crime_risk, competition_risk, economic_risk, business_type
            )

            return RiskResponse(
                overall_score=overall_score,
                overall_level=overall_level,
                flood_risk=flood_risk,
                crime_risk=crime_risk,
                competition_risk=competition_risk,
                economic_risk=economic_risk,
                recommendations=recommendations,
                location=LocationInput(lat=request.lat, lng=request.lng),
                business_type=business_type,
                radius_meters=request.radius_meters,
                computed_at=datetime.utcnow(),
            )

        except Exception as e:
            logger.error(f"Risk assessment error: {e}", exc_info=True)
            raise RiskAssessmentError(f"Failed to assess risk: {e}") from e

    def _normalize_business_type(self, business_type: str | BusinessType) -> str:
        """Normalize business type to lowercase string."""
        if isinstance(business_type, BusinessType):
            return business_type.value
        return str(business_type).lower().replace(" ", "_")

    def _score_to_level(self, score: int) -> str:
        """Convert numeric score to risk level."""
        for (low, high), level in RISK_LEVELS.items():
            if low <= score < high:
                return level
        return "critical" if score >= 75 else "low"

    def _calculate_overall_risk(
        self,
        flood_risk: RiskScore,
        crime_risk: RiskScore,
        competition_risk: RiskScore,
        economic_risk: RiskScore | None,
    ) -> int:
        """Calculate weighted overall risk score."""
        scores = [
            (flood_risk.score, RISK_WEIGHTS["flood"]),
            (crime_risk.score, RISK_WEIGHTS["crime"]),
            (competition_risk.score, RISK_WEIGHTS["competition"]),
        ]

        if economic_risk:
            scores.append((economic_risk.score, RISK_WEIGHTS["economic"]))
        else:
            # Redistribute economic weight
            adjusted_weights = {
                "flood": RISK_WEIGHTS["flood"] / 0.85,
                "crime": RISK_WEIGHTS["crime"] / 0.85,
                "competition": RISK_WEIGHTS["competition"] / 0.85,
            }
            scores = [
                (flood_risk.score, adjusted_weights["flood"]),
                (crime_risk.score, adjusted_weights["crime"]),
                (competition_risk.score, adjusted_weights["competition"]),
            ]

        total = sum(score * weight for score, weight in scores)
        return round(total)

    async def _assess_flood_risk(
        self,
        db: AsyncSession,
        lat: float,
        lng: float,
        radius: int,
    ) -> RiskScore:
        """
        Assess flood risk based on proximity to flood zones.

        Uses geo_flood_zones table if available, otherwise estimates from area.
        """
        try:
            # Check if in flood zone
            query = text("""
                WITH point AS (
                    SELECT ST_SetSRID(ST_MakePoint(:lng, :lat), 4326) AS geom
                )
                SELECT
                    EXISTS(
                        SELECT 1 FROM geo_flood_zones fz, point p
                        WHERE ST_Contains(fz.geom, p.geom)
                    ) as in_flood_zone,
                    (
                        SELECT MIN(ST_Distance(fz.geom::geography, p.geom::geography))
                        FROM geo_flood_zones fz, point p
                        WHERE ST_DWithin(fz.geom::geography, p.geom::geography, :radius * 5)
                    ) as distance_to_flood_zone
            """)

            result = await db.execute(
                query,
                {"lat": lat, "lng": lng, "radius": radius}
            )
            row = result.fetchone()

            in_flood_zone = row[0] if row else False
            distance = row[1] if row else None

            # Calculate risk score
            if in_flood_zone:
                score = 85
                level = "critical"
                description = "Location is within a designated flood zone"
                factors = ["Inside flood zone boundary"]
                mitigation = [
                    "Consider flood insurance",
                    "Install flood barriers or protection systems",
                    "Elevate critical equipment above flood level",
                    "Develop evacuation and business continuity plans",
                ]
            elif distance is not None and distance < 500:
                score = 65
                level = "high"
                description = f"Location is {int(distance)}m from nearest flood zone"
                factors = ["Within 500m of flood zone"]
                mitigation = [
                    "Monitor flood warnings during rainy seasons",
                    "Consider flood insurance as precaution",
                    "Have emergency response plan ready",
                ]
            elif distance is not None and distance < 2000:
                score = 35
                level = "medium"
                description = f"Location is {int(distance)}m from nearest flood zone"
                factors = ["Moderate distance from flood areas"]
                mitigation = [
                    "Stay informed about local flood history",
                    "Consider basic flood preparedness measures",
                ]
            else:
                score = 10
                level = "low"
                description = "Location is not near identified flood zones"
                factors = ["No flood zones detected within analysis area"]
                mitigation = []

            return RiskScore(
                category=RiskCategory.FLOOD,
                score=score,
                level=level,
                description=description,
                factors=factors,
                mitigation=mitigation,
            )

        except Exception as e:
            logger.warning(f"Flood risk assessment error: {e}")
            # Return moderate risk on error
            return RiskScore(
                category=RiskCategory.FLOOD,
                score=40,
                level="medium",
                description="Unable to fully assess flood risk - data unavailable",
                factors=["Flood zone data query failed"],
                mitigation=["Consider obtaining local flood maps"],
            )

    async def _assess_crime_risk(
        self,
        db: AsyncSession,
        lat: float,
        lng: float,
        radius: int,
    ) -> RiskScore:
        """
        Assess crime risk based on area characteristics.

        Uses area urbanization as proxy (more urban = potentially higher crime).
        In production, would use actual crime statistics data.
        """
        try:
            # Use POI density as urbanization proxy
            query = text("""
                WITH point AS (
                    SELECT ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography AS geom
                )
                SELECT
                    (SELECT COUNT(*) FROM geo_restaurants r, point p
                     WHERE ST_DWithin(r.geom::geography, p.geom, :radius * 2)) as restaurants,
                    (SELECT COUNT(*) FROM geo_parks pk, point p
                     WHERE ST_DWithin(pk.geom::geography, p.geom, :radius * 2)) as parks,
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

            # Calculate urbanization score
            total_pois = restaurants + parks + hospitals

            # Urban areas have more POIs but also potentially more crime
            # However, more infrastructure also means better safety services
            # This is a simplified heuristic
            if total_pois >= 20:
                # Dense urban - moderate crime risk, good emergency response
                score = 45
                level = "medium"
                description = "Urban area with typical city crime patterns"
                factors = [
                    "High population density area",
                    "Good emergency service coverage",
                ]
            elif total_pois >= 10:
                # Suburban - lower crime risk
                score = 30
                level = "medium"
                description = "Suburban area with lower crime rates"
                factors = [
                    "Mixed residential/commercial area",
                    "Moderate emergency service coverage",
                ]
            elif total_pois >= 3:
                # Semi-rural - lowest crime but slower response
                score = 20
                level = "low"
                description = "Lower density area with reduced crime risk"
                factors = [
                    "Low population density",
                    "Limited emergency service coverage",
                ]
            else:
                # Rural - very low crime, limited services
                score = 15
                level = "low"
                description = "Rural area with minimal crime activity"
                factors = [
                    "Very low population density",
                    "Limited immediate emergency response",
                ]

            mitigation = [
                "Install security cameras and alarm systems",
                "Ensure adequate lighting around premises",
                "Consider security service partnership",
            ] if score >= 40 else []

            return RiskScore(
                category=RiskCategory.CRIME,
                score=score,
                level=level,
                description=description,
                factors=factors,
                mitigation=mitigation,
            )

        except Exception as e:
            logger.warning(f"Crime risk assessment error: {e}")
            return RiskScore(
                category=RiskCategory.CRIME,
                score=40,
                level="medium",
                description="Unable to fully assess crime risk",
                factors=["Crime data unavailable"],
                mitigation=["Consult local crime statistics"],
            )

    async def _assess_competition_risk(
        self,
        db: AsyncSession,
        lat: float,
        lng: float,
        radius: int,
        business_type: str | None,
    ) -> RiskScore:
        """
        Assess competition risk based on similar businesses nearby.

        Higher density of similar businesses = higher competition risk.
        """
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

            # Calculate competition risk
            if count >= 15:
                score = 85
                level = "critical"
                description = f"Highly saturated market with {count} similar businesses"
                factors = [
                    f"{count} competitors within {radius}m",
                    "Market saturation likely",
                ]
                mitigation = [
                    "Develop strong unique value proposition",
                    "Consider alternative location with less competition",
                    "Focus on niche market or underserved customer segment",
                    "Implement aggressive marketing strategy",
                ]
            elif count >= 8:
                score = 65
                level = "high"
                description = f"High competition with {count} similar businesses nearby"
                factors = [f"{count} competitors within {radius}m"]
                mitigation = [
                    "Differentiate through unique offerings or service",
                    "Build strong brand identity",
                    "Consider loyalty programs",
                ]
            elif count >= 4:
                score = 45
                level = "medium"
                description = f"Moderate competition with {count} similar businesses"
                factors = [f"{count} competitors within {radius}m"]
                mitigation = [
                    "Monitor competitor pricing and offerings",
                    "Build customer relationships",
                ]
            elif count >= 1:
                score = 25
                level = "low"
                description = f"Low competition with only {count} similar business(es)"
                factors = ["Limited local competition"]
                mitigation = []
            else:
                score = 10
                level = "low"
                description = "No direct competition detected in the area"
                factors = ["No similar businesses found nearby"]
                mitigation = []

            return RiskScore(
                category=RiskCategory.COMPETITION,
                score=score,
                level=level,
                description=description,
                factors=factors,
                mitigation=mitigation,
            )

        except Exception as e:
            logger.warning(f"Competition risk assessment error: {e}")
            return RiskScore(
                category=RiskCategory.COMPETITION,
                score=50,
                level="medium",
                description="Unable to fully assess competition risk",
                factors=["Competition data unavailable"],
                mitigation=["Conduct manual market research"],
            )

    async def _assess_economic_risk(
        self,
        db: AsyncSession,
        lat: float,
        lng: float,
        radius: int,
    ) -> RiskScore:
        """
        Assess economic risk based on area stability indicators.

        Uses infrastructure density as proxy for economic stability.
        """
        try:
            # Use hospital presence as economic stability proxy
            # Areas with hospitals tend to be economically stable
            query = text("""
                WITH point AS (
                    SELECT ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography AS geom
                )
                SELECT
                    (SELECT COUNT(*) FROM geo_hospitals h, point p
                     WHERE ST_DWithin(h.geom::geography, p.geom, :radius * 3)) as hospitals,
                    (SELECT COUNT(*) FROM geo_parks pk, point p
                     WHERE ST_DWithin(pk.geom::geography, p.geom, :radius * 3)) as parks,
                    (SELECT COUNT(*) FROM geo_restaurants r, point p
                     WHERE ST_DWithin(r.geom::geography, p.geom, :radius * 2)) as restaurants
            """)

            result = await db.execute(
                query,
                {"lat": lat, "lng": lng, "radius": radius}
            )
            row = result.fetchone()

            hospitals = row[0] if row else 0
            parks = row[1] if row else 0
            restaurants = row[2] if row else 0

            # Calculate economic stability score (inverse of risk)
            # More infrastructure = more stability = lower risk
            infrastructure_score = hospitals * 3 + parks * 2 + restaurants

            if infrastructure_score >= 15:
                score = 15
                level = "low"
                description = "Economically stable area with strong infrastructure"
                factors = [
                    f"{hospitals} hospitals nearby indicating healthcare investment",
                    "Well-developed commercial infrastructure",
                ]
            elif infrastructure_score >= 8:
                score = 30
                level = "medium"
                description = "Moderate economic stability"
                factors = ["Adequate infrastructure development"]
            elif infrastructure_score >= 3:
                score = 50
                level = "medium"
                description = "Limited economic indicators - moderate uncertainty"
                factors = ["Developing infrastructure"]
            else:
                score = 65
                level = "high"
                description = "Limited infrastructure may indicate economic uncertainty"
                factors = [
                    "Low infrastructure density",
                    "Potential economic development area",
                ]

            mitigation = [
                "Research local economic development plans",
                "Consider longer lease terms with flexibility clauses",
                "Monitor local employment and business trends",
            ] if score >= 40 else []

            return RiskScore(
                category=RiskCategory.ECONOMIC,
                score=score,
                level=level,
                description=description,
                factors=factors,
                mitigation=mitigation,
            )

        except Exception as e:
            logger.warning(f"Economic risk assessment error: {e}")
            return RiskScore(
                category=RiskCategory.ECONOMIC,
                score=40,
                level="medium",
                description="Unable to fully assess economic risk",
                factors=["Economic data unavailable"],
                mitigation=["Consult local economic reports"],
            )

    def _generate_recommendations(
        self,
        flood_risk: RiskScore,
        crime_risk: RiskScore,
        competition_risk: RiskScore,
        economic_risk: RiskScore | None,
        business_type: str | None,
    ) -> list[str]:
        """Generate overall risk mitigation recommendations."""
        recommendations = []

        # Prioritize based on highest risks
        risks = [
            (flood_risk.score, "flood", flood_risk),
            (crime_risk.score, "crime", crime_risk),
            (competition_risk.score, "competition", competition_risk),
        ]
        if economic_risk:
            risks.append((economic_risk.score, "economic", economic_risk))

        # Sort by score descending
        risks.sort(key=lambda x: x[0], reverse=True)

        # Add top recommendations from highest risk categories
        for score, _category, risk in risks:
            if score >= 50:  # Only add for medium-high risks
                # Add first mitigation from each high-risk category
                if risk.mitigation:
                    recommendations.append(risk.mitigation[0])

        # Add general recommendations
        if len(recommendations) == 0:
            recommendations.append(
                "Location has manageable risk levels - proceed with standard precautions"
            )
        elif len(recommendations) >= 3:
            recommendations.insert(0,
                "Multiple elevated risks detected - comprehensive risk mitigation recommended"
            )

        return recommendations[:5]  # Limit to 5


@lru_cache(maxsize=1)
def get_risk_assessment_service() -> RiskAssessmentService:
    """Get or create the RiskAssessmentService singleton."""
    return RiskAssessmentService()
