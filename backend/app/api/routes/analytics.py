"""
Analytics API endpoints - Predictive Location Analytics.

Provides endpoints for:
- Site selection scoring
- Catchment analysis
- Demand prediction
- Risk assessment
- Full analytics dashboard
"""
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUserOrAPIKey, require_scope
from app.core.database import get_db
from app.schemas.analytics import (
    AnalyticsErrorCode,
    BusinessType,
    CatchmentRequest,
    CatchmentResponse,
    DemandRequest,
    DemandResponse,
    FullAnalyticsRequest,
    FullAnalyticsResponse,
    LocationInput,
    RiskRequest,
    RiskResponse,
    SiteScoreRequest,
    SiteScoreResponse,
    TravelMode,
)
from app.services.ml import (
    CatchmentError,
    DemandPredictionError,
    RiskAssessmentError,
    SiteSelectionError,
    get_catchment_service,
    get_demand_prediction_service,
    get_risk_assessment_service,
    get_site_selection_service,
)

logger = logging.getLogger(__name__)

# Rate limiter for analytics endpoints (more restrictive due to ML compute)
limiter = Limiter(key_func=get_remote_address)

router = APIRouter()


# =============================================================================
# Site Selection Endpoint
# =============================================================================


@router.post("/analytics/site-score", response_model=SiteScoreResponse)
@limiter.limit("10/minute")
async def compute_site_score(
    request: Request,
    body: SiteScoreRequest,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("analytics:read")),
    db: AsyncSession = Depends(get_db),
) -> SiteScoreResponse:
    """
    Compute site selection score for a location.

    Evaluates a location for business placement based on multiple factors:
    - Foot traffic potential
    - Competition density
    - Demographics match
    - Accessibility
    - Complementary businesses nearby

    Returns a score from 0-100 with detailed factor breakdown and recommendations.

    **Rate limit**: 10 requests per minute per user.
    """
    service = get_site_selection_service()

    try:
        result = await service.compute_site_score(db, body, current_user.id)
        logger.info(
            f"Site score computed for user {current_user.id}: "
            f"({body.lat}, {body.lng}) = {result.score}"
        )
        return result

    except SiteSelectionError as e:
        logger.error(f"Site selection error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": AnalyticsErrorCode.COMPUTATION_ERROR,
                "message": "Failed to compute site score",
                "details": str(e),
            },
        ) from None


# =============================================================================
# Catchment Analysis Endpoint
# =============================================================================


@router.post("/analytics/catchment", response_model=CatchmentResponse)
@limiter.limit("10/minute")
async def compute_catchment(
    request: Request,
    body: CatchmentRequest,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("analytics:read")),
    db: AsyncSession = Depends(get_db),
) -> CatchmentResponse:
    """
    Generate catchment area analysis for a location.

    Creates a travel-time polygon and analyzes the population within:
    - Drive-time polygons (e.g., 10 minute drive)
    - Walk-time zones
    - Bike-time zones
    - Transit accessibility

    Returns the catchment polygon (GeoJSON), area, and demographic breakdown.

    **Rate limit**: 10 requests per minute per user.
    """
    service = get_catchment_service()

    try:
        result = await service.compute_catchment(db, body, current_user.id)
        logger.info(
            f"Catchment computed for user {current_user.id}: "
            f"({body.lat}, {body.lng}) mode={body.mode} minutes={body.minutes}"
        )
        return result

    except CatchmentError as e:
        logger.error(f"Catchment error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": AnalyticsErrorCode.COMPUTATION_ERROR,
                "message": "Failed to compute catchment area",
                "details": str(e),
            },
        ) from None


# =============================================================================
# Demand Prediction Endpoint
# =============================================================================


@router.post("/analytics/demand", response_model=DemandResponse)
@limiter.limit("10/minute")
async def predict_demand(
    request: Request,
    body: DemandRequest,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("analytics:read")),
    db: AsyncSession = Depends(get_db),
) -> DemandResponse:
    """
    Predict visitor demand for a location and business type.

    Forecasts daily, weekly, and monthly visitors based on:
    - Population density
    - Competition levels
    - Foot traffic patterns
    - Business type characteristics
    - Seasonality patterns

    Returns predictions with confidence intervals and contributing factors.

    **Rate limit**: 10 requests per minute per user.
    """
    service = get_demand_prediction_service()

    try:
        result = await service.predict_demand(db, body, current_user.id)
        logger.info(
            f"Demand predicted for user {current_user.id}: "
            f"({body.lat}, {body.lng}) type={body.business_type} = {result.daily_visitors}/day"
        )
        return result

    except DemandPredictionError as e:
        logger.error(f"Demand prediction error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": AnalyticsErrorCode.COMPUTATION_ERROR,
                "message": "Failed to predict demand",
                "details": str(e),
            },
        ) from None


# =============================================================================
# Risk Assessment Endpoint
# =============================================================================


@router.post("/analytics/risk", response_model=RiskResponse)
@limiter.limit("10/minute")
async def assess_risk(
    request: Request,
    body: RiskRequest,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("analytics:read")),
    db: AsyncSession = Depends(get_db),
) -> RiskResponse:
    """
    Assess risks for a location.

    Evaluates multiple risk categories:
    - Flood risk (proximity to flood zones)
    - Crime risk (area safety indicators)
    - Competition risk (market saturation)
    - Economic risk (area stability)

    Returns individual and overall risk scores with mitigation recommendations.

    **Rate limit**: 10 requests per minute per user.
    """
    service = get_risk_assessment_service()

    try:
        result = await service.assess_risk(db, body, current_user.id)
        logger.info(
            f"Risk assessed for user {current_user.id}: "
            f"({body.lat}, {body.lng}) = {result.overall_score} ({result.overall_level})"
        )
        return result

    except RiskAssessmentError as e:
        logger.error(f"Risk assessment error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": AnalyticsErrorCode.COMPUTATION_ERROR,
                "message": "Failed to assess risk",
                "details": str(e),
            },
        ) from None


# =============================================================================
# Full Analytics Endpoint
# =============================================================================


@router.post("/analytics/full", response_model=FullAnalyticsResponse)
@limiter.limit("5/minute")
async def compute_full_analytics(
    request: Request,
    body: FullAnalyticsRequest,
    current_user: CurrentUserOrAPIKey,
    _has_scope: None = Depends(require_scope("analytics:read")),
    db: AsyncSession = Depends(get_db),
) -> FullAnalyticsResponse:
    """
    Compute comprehensive location analytics.

    Runs multiple analyses in a single request:
    - Site selection score
    - Catchment analysis
    - Demand prediction
    - Risk assessment

    Each analysis can be included or excluded via request parameters.
    Returns all requested analyses with an executive summary.

    **Rate limit**: 5 requests per minute per user (computationally intensive).
    """
    site_service = get_site_selection_service()
    catchment_service = get_catchment_service()
    demand_service = get_demand_prediction_service()
    risk_service = get_risk_assessment_service()

    site_score = None
    catchment = None
    demand = None
    risk = None

    try:
        # Run requested analyses
        if body.include_site_score:
            site_request = SiteScoreRequest(
                lat=body.lat,
                lng=body.lng,
                business_type=body.business_type,
                radius_meters=body.radius_meters,
            )
            site_score = await site_service.compute_site_score(
                db, site_request, current_user.id
            )

        if body.include_catchment:
            catchment_request = CatchmentRequest(
                lat=body.lat,
                lng=body.lng,
                mode=body.catchment_mode,
                minutes=body.catchment_minutes,
                include_demographics=True,
            )
            catchment = await catchment_service.compute_catchment(
                db, catchment_request, current_user.id
            )

        if body.include_demand:
            demand_request = DemandRequest(
                lat=body.lat,
                lng=body.lng,
                business_type=body.business_type,
                radius_meters=body.radius_meters,
            )
            demand = await demand_service.predict_demand(
                db, demand_request, current_user.id
            )

        if body.include_risk:
            risk_request = RiskRequest(
                lat=body.lat,
                lng=body.lng,
                business_type=body.business_type,
                radius_meters=body.radius_meters,
            )
            risk = await risk_service.assess_risk(
                db, risk_request, current_user.id
            )

        # Generate executive summary
        summary = _generate_executive_summary(site_score, catchment, demand, risk)

        logger.info(
            f"Full analytics computed for user {current_user.id}: "
            f"({body.lat}, {body.lng}) type={body.business_type}"
        )

        return FullAnalyticsResponse(
            location=LocationInput(lat=body.lat, lng=body.lng),
            business_type=str(body.business_type),
            site_score=site_score,
            catchment=catchment,
            demand=demand,
            risk=risk,
            summary=summary,
        )

    except Exception as e:
        logger.error(f"Full analytics error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": AnalyticsErrorCode.COMPUTATION_ERROR,
                "message": "Failed to compute full analytics",
                "details": str(e),
            },
        ) from None


# =============================================================================
# Utility Endpoints
# =============================================================================


@router.get("/analytics/business-types")
@limiter.limit("60/minute")
async def list_business_types(
    request: Request,
) -> dict:
    """
    List supported business types for analytics.

    Returns all business types that can be used in site selection,
    demand prediction, and competition analysis.
    """
    return {
        "business_types": [
            {"value": bt.value, "label": bt.value.replace("_", " ").title()}
            for bt in BusinessType
        ]
    }


@router.get("/analytics/travel-modes")
@limiter.limit("60/minute")
async def list_travel_modes(
    request: Request,
) -> dict:
    """
    List supported travel modes for catchment analysis.

    Returns all travel modes that can be used for generating
    catchment area polygons.
    """
    return {
        "travel_modes": [
            {"value": tm.value, "label": tm.value.title()}
            for tm in TravelMode
        ]
    }


# =============================================================================
# Helper Functions
# =============================================================================


def _generate_executive_summary(
    site_score: SiteScoreResponse | None,
    catchment: CatchmentResponse | None,
    demand: DemandResponse | None,
    risk: RiskResponse | None,
) -> str:
    """Generate an executive summary from all analytics results."""
    parts = []

    if site_score:
        parts.append(
            f"Site Score: {site_score.score}/100 ({site_score.grade})"
        )

    if catchment and catchment.population:
        parts.append(
            f"Catchment: {catchment.area_sq_km:.1f} sq km, "
            f"~{catchment.population:,} people within {catchment.minutes} min {catchment.mode}"
        )

    if demand:
        parts.append(
            f"Demand: ~{demand.daily_visitors:,} visitors/day "
            f"({int(demand.confidence * 100)}% confidence)"
        )

    if risk:
        parts.append(
            f"Risk: {risk.overall_level.title()} ({risk.overall_score}/100)"
        )

    if not parts:
        return "No analytics computed."

    # Create summary paragraph
    summary = " | ".join(parts)

    # Add recommendation based on overall assessment
    if site_score and risk:
        if site_score.score >= 70 and risk.overall_score <= 40:
            summary += ". Overall: Strong location with manageable risks."
        elif site_score.score >= 50 and risk.overall_score <= 60:
            summary += ". Overall: Viable location with some considerations."
        elif site_score.score < 50 or risk.overall_score > 60:
            summary += ". Overall: Location requires careful evaluation of concerns."

    return summary
