"""
Pydantic schemas for Predictive Location Analytics API.

These schemas define request/response models for:
- Site selection scoring
- Catchment analysis
- Demand prediction
- Risk assessment
"""
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

# =============================================================================
# Enums
# =============================================================================


class BusinessType(str, Enum):
    """Supported business types for analytics."""
    COFFEE_SHOP = "coffee_shop"
    RESTAURANT = "restaurant"
    RETAIL = "retail"
    GROCERY = "grocery"
    GYM_FITNESS = "gym_fitness"
    PHARMACY = "pharmacy"
    BANK = "bank"
    GAS_STATION = "gas_station"
    HOTEL = "hotel"
    OFFICE = "office"
    WAREHOUSE = "warehouse"
    HEALTHCARE = "healthcare"
    EDUCATION = "education"
    ENTERTAINMENT = "entertainment"
    OTHER = "other"


class TravelMode(str, Enum):
    """Travel modes for catchment analysis."""
    DRIVE = "drive"
    WALK = "walk"
    BIKE = "bike"
    TRANSIT = "transit"


class RiskCategory(str, Enum):
    """Risk assessment categories."""
    FLOOD = "flood"
    CRIME = "crime"
    COMPETITION = "competition"
    ECONOMIC = "economic"


# =============================================================================
# Shared Schemas
# =============================================================================


class LocationInput(BaseModel):
    """Geographic location input."""
    lat: float = Field(..., ge=-90, le=90, description="Latitude")
    lng: float = Field(..., ge=-180, le=180, description="Longitude")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {"lat": 47.6062, "lng": -122.3321}
        }
    )


class ScoreFactor(BaseModel):
    """Individual factor contributing to a score."""
    name: str = Field(..., description="Factor name")
    score: float = Field(..., ge=0, le=100, description="Factor score (0-100)")
    weight: float = Field(..., ge=0, le=1, description="Factor weight in final score")
    description: str = Field(..., description="Human-readable explanation")
    details: dict[str, Any] | None = Field(default=None, description="Additional factor details")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "foot_traffic",
                "score": 78,
                "weight": 0.25,
                "description": "High pedestrian activity nearby",
                "details": {"nearby_pois": 12, "road_density": "high"}
            }
        }
    )


class DemographicsBreakdown(BaseModel):
    """Demographics data for an area."""
    population: int | None = Field(default=None, description="Total population")
    median_income: float | None = Field(default=None, description="Median household income")
    median_age: float | None = Field(default=None, description="Median age")
    households: int | None = Field(default=None, description="Number of households")
    population_density: float | None = Field(default=None, description="People per sq km")
    income_brackets: dict[str, float] | None = Field(default=None, description="Income distribution")
    age_distribution: dict[str, float] | None = Field(default=None, description="Age distribution")


class SeasonalityData(BaseModel):
    """Seasonality patterns for demand prediction."""
    monthly_multipliers: dict[str, float] = Field(
        default_factory=dict,
        description="Multipliers by month (1-12)"
    )
    day_of_week_multipliers: dict[str, float] = Field(
        default_factory=dict,
        description="Multipliers by day of week"
    )
    hourly_distribution: dict[str, float] | None = Field(
        default=None,
        description="Hourly traffic distribution (0-23)"
    )


# =============================================================================
# Site Selection Schemas
# =============================================================================


class SiteScoreRequest(BaseModel):
    """Request for site selection scoring."""
    lat: float = Field(..., ge=-90, le=90, description="Latitude")
    lng: float = Field(..., ge=-180, le=180, description="Longitude")
    business_type: BusinessType | str = Field(..., description="Type of business")
    radius_meters: int = Field(
        default=1000,
        ge=100,
        le=10000,
        description="Analysis radius in meters"
    )

    @field_validator("business_type", mode="before")
    @classmethod
    def validate_business_type(cls, v: Any) -> str:
        """Accept string or enum values."""
        if isinstance(v, BusinessType):
            return v.value
        return str(v).lower()

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "lat": 47.6062,
                "lng": -122.3321,
                "business_type": "coffee_shop",
                "radius_meters": 1000
            }
        }
    )


class SiteScoreResponse(BaseModel):
    """Response with site selection score."""
    score: int = Field(..., ge=0, le=100, description="Overall site score (0-100)")
    grade: str = Field(..., description="Letter grade (A-F)")
    factors: list[ScoreFactor] = Field(..., description="Breakdown of scoring factors")
    recommendations: list[str] = Field(default_factory=list, description="Actionable recommendations")
    location: LocationInput = Field(..., description="Analyzed location")
    business_type: str = Field(..., description="Business type analyzed")
    radius_meters: int = Field(..., description="Analysis radius used")
    computed_at: datetime = Field(default_factory=datetime.utcnow, description="Computation timestamp")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "score": 87,
                "grade": "B+",
                "factors": [
                    {
                        "name": "foot_traffic",
                        "score": 78,
                        "weight": 0.25,
                        "description": "High pedestrian activity nearby"
                    }
                ],
                "recommendations": [
                    "Consider expanding search radius for more competition data",
                    "Strong demographics for target customer base"
                ],
                "location": {"lat": 47.6062, "lng": -122.3321},
                "business_type": "coffee_shop",
                "radius_meters": 1000
            }
        }
    )


# =============================================================================
# Catchment Analysis Schemas
# =============================================================================


class CatchmentRequest(BaseModel):
    """Request for catchment analysis."""
    lat: float = Field(..., ge=-90, le=90, description="Latitude")
    lng: float = Field(..., ge=-180, le=180, description="Longitude")
    mode: TravelMode | str = Field(default=TravelMode.DRIVE, description="Travel mode")
    minutes: int = Field(
        default=10,
        ge=1,
        le=60,
        description="Travel time in minutes"
    )
    include_demographics: bool = Field(
        default=True,
        description="Include demographic analysis"
    )

    @field_validator("mode", mode="before")
    @classmethod
    def validate_mode(cls, v: Any) -> str:
        """Accept string or enum values."""
        if isinstance(v, TravelMode):
            return v.value
        return str(v).lower()

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "lat": 47.6062,
                "lng": -122.3321,
                "mode": "drive",
                "minutes": 10,
                "include_demographics": True
            }
        }
    )


class CatchmentResponse(BaseModel):
    """Response with catchment analysis."""
    polygon: dict[str, Any] = Field(..., description="GeoJSON polygon of catchment area")
    area_sq_km: float = Field(..., description="Area in square kilometers")
    population: int | None = Field(default=None, description="Estimated population within catchment")
    households: int | None = Field(default=None, description="Estimated households")
    demographics: DemographicsBreakdown | None = Field(
        default=None,
        description="Demographic breakdown"
    )
    poi_counts: dict[str, int] | None = Field(
        default=None,
        description="Count of POIs by category within catchment"
    )
    location: LocationInput = Field(..., description="Center point")
    mode: str = Field(..., description="Travel mode used")
    minutes: int = Field(..., description="Travel time used")
    computed_at: datetime = Field(default_factory=datetime.utcnow, description="Computation timestamp")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "polygon": {
                    "type": "Polygon",
                    "coordinates": [[[...], [...], [...]]]
                },
                "area_sq_km": 12.5,
                "population": 45000,
                "households": 18500,
                "demographics": {
                    "median_income": 75000,
                    "median_age": 34.5
                },
                "location": {"lat": 47.6062, "lng": -122.3321},
                "mode": "drive",
                "minutes": 10
            }
        }
    )


# =============================================================================
# Demand Prediction Schemas
# =============================================================================


class DemandRequest(BaseModel):
    """Request for demand prediction."""
    lat: float = Field(..., ge=-90, le=90, description="Latitude")
    lng: float = Field(..., ge=-180, le=180, description="Longitude")
    business_type: BusinessType | str = Field(..., description="Type of business")
    radius_meters: int = Field(
        default=1000,
        ge=100,
        le=10000,
        description="Analysis radius in meters"
    )

    @field_validator("business_type", mode="before")
    @classmethod
    def validate_business_type(cls, v: Any) -> str:
        """Accept string or enum values."""
        if isinstance(v, BusinessType):
            return v.value
        return str(v).lower()

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "lat": 47.6062,
                "lng": -122.3321,
                "business_type": "restaurant",
                "radius_meters": 1000
            }
        }
    )


class DemandResponse(BaseModel):
    """Response with demand prediction."""
    daily_visitors: int = Field(..., description="Predicted daily visitors")
    weekly_visitors: int = Field(..., description="Predicted weekly visitors")
    monthly_visitors: int = Field(..., description="Predicted monthly visitors")
    confidence: float = Field(..., ge=0, le=1, description="Prediction confidence (0-1)")
    confidence_interval: tuple[int, int] = Field(
        ...,
        description="95% confidence interval for daily visitors"
    )
    seasonality: SeasonalityData | None = Field(
        default=None,
        description="Seasonality patterns"
    )
    factors: list[ScoreFactor] = Field(
        default_factory=list,
        description="Factors influencing demand"
    )
    comparable_businesses: int | None = Field(
        default=None,
        description="Number of comparable businesses in area"
    )
    location: LocationInput = Field(..., description="Analyzed location")
    business_type: str = Field(..., description="Business type analyzed")
    computed_at: datetime = Field(default_factory=datetime.utcnow, description="Computation timestamp")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "daily_visitors": 250,
                "weekly_visitors": 1600,
                "monthly_visitors": 6800,
                "confidence": 0.85,
                "confidence_interval": [200, 300],
                "seasonality": {
                    "monthly_multipliers": {"12": 1.3, "1": 0.8},
                    "day_of_week_multipliers": {"saturday": 1.4, "monday": 0.7}
                },
                "location": {"lat": 47.6062, "lng": -122.3321},
                "business_type": "restaurant"
            }
        }
    )


# =============================================================================
# Risk Assessment Schemas
# =============================================================================


class RiskRequest(BaseModel):
    """Request for risk assessment."""
    lat: float = Field(..., ge=-90, le=90, description="Latitude")
    lng: float = Field(..., ge=-180, le=180, description="Longitude")
    business_type: BusinessType | str | None = Field(
        default=None,
        description="Business type (for competition risk)"
    )
    radius_meters: int = Field(
        default=1000,
        ge=100,
        le=10000,
        description="Analysis radius in meters"
    )

    @field_validator("business_type", mode="before")
    @classmethod
    def validate_business_type(cls, v: Any) -> str | None:
        """Accept string or enum values."""
        if v is None:
            return None
        if isinstance(v, BusinessType):
            return v.value
        return str(v).lower()

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "lat": 47.6062,
                "lng": -122.3321,
                "business_type": "coffee_shop",
                "radius_meters": 1000
            }
        }
    )


class RiskScore(BaseModel):
    """Individual risk category score."""
    category: RiskCategory | str = Field(..., description="Risk category")
    score: int = Field(..., ge=0, le=100, description="Risk score (0=low, 100=high)")
    level: str = Field(..., description="Risk level (low, medium, high, critical)")
    description: str = Field(..., description="Human-readable risk explanation")
    factors: list[str] = Field(default_factory=list, description="Contributing factors")
    mitigation: list[str] = Field(default_factory=list, description="Mitigation suggestions")


class RiskResponse(BaseModel):
    """Response with risk assessment."""
    overall_score: int = Field(..., ge=0, le=100, description="Overall risk score")
    overall_level: str = Field(..., description="Overall risk level")
    flood_risk: RiskScore = Field(..., description="Flood risk assessment")
    crime_risk: RiskScore = Field(..., description="Crime risk assessment")
    competition_risk: RiskScore = Field(..., description="Competition risk assessment")
    economic_risk: RiskScore | None = Field(default=None, description="Economic volatility risk")
    recommendations: list[str] = Field(default_factory=list, description="Risk mitigation recommendations")
    location: LocationInput = Field(..., description="Analyzed location")
    business_type: str | None = Field(default=None, description="Business type if provided")
    radius_meters: int = Field(..., description="Analysis radius used")
    computed_at: datetime = Field(default_factory=datetime.utcnow, description="Computation timestamp")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "overall_score": 32,
                "overall_level": "low",
                "flood_risk": {
                    "category": "flood",
                    "score": 15,
                    "level": "low",
                    "description": "Location is outside identified flood zones"
                },
                "crime_risk": {
                    "category": "crime",
                    "score": 45,
                    "level": "medium",
                    "description": "Moderate crime activity in surrounding area"
                },
                "competition_risk": {
                    "category": "competition",
                    "score": 67,
                    "level": "high",
                    "description": "5 similar businesses within 500m"
                },
                "location": {"lat": 47.6062, "lng": -122.3321},
                "radius_meters": 1000
            }
        }
    )


# =============================================================================
# Combined Analytics Schemas
# =============================================================================


class FullAnalyticsRequest(BaseModel):
    """Request for comprehensive location analytics."""
    lat: float = Field(..., ge=-90, le=90, description="Latitude")
    lng: float = Field(..., ge=-180, le=180, description="Longitude")
    business_type: BusinessType | str = Field(..., description="Type of business")
    include_site_score: bool = Field(default=True, description="Include site selection score")
    include_catchment: bool = Field(default=True, description="Include catchment analysis")
    include_demand: bool = Field(default=True, description="Include demand prediction")
    include_risk: bool = Field(default=True, description="Include risk assessment")
    catchment_mode: TravelMode | str = Field(default=TravelMode.DRIVE, description="Catchment travel mode")
    catchment_minutes: int = Field(default=10, ge=1, le=60, description="Catchment travel time")
    radius_meters: int = Field(default=1000, ge=100, le=10000, description="Analysis radius")

    @field_validator("business_type", "catchment_mode", mode="before")
    @classmethod
    def validate_enums(cls, v: Any) -> str:
        """Accept string or enum values."""
        if hasattr(v, "value"):
            return v.value
        return str(v).lower()


class FullAnalyticsResponse(BaseModel):
    """Response with comprehensive location analytics."""
    location: LocationInput
    business_type: str
    site_score: SiteScoreResponse | None = None
    catchment: CatchmentResponse | None = None
    demand: DemandResponse | None = None
    risk: RiskResponse | None = None
    summary: str = Field(..., description="Executive summary of analysis")
    computed_at: datetime = Field(default_factory=datetime.utcnow)


# =============================================================================
# Error Schemas
# =============================================================================


class AnalyticsErrorCode(str, Enum):
    """Error codes for analytics operations."""
    INVALID_LOCATION = "INVALID_LOCATION"
    INVALID_BUSINESS_TYPE = "INVALID_BUSINESS_TYPE"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    COMPUTATION_ERROR = "COMPUTATION_ERROR"
    RATE_LIMIT_EXCEEDED = "RATE_LIMIT_EXCEEDED"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"


class AnalyticsError(BaseModel):
    """Analytics operation error response."""
    success: bool = False
    error_code: AnalyticsErrorCode
    message: str
    details: str | None = None
