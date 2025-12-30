"""
ML Services - Predictive Location Analytics.

This module provides machine learning services for location-based predictions:
- Site Selection: Score locations for business placement
- Catchment Analysis: Generate drive-time/walk-time polygons
- Demand Prediction: Forecast visitors and revenue
- Risk Assessment: Evaluate location risks
"""
from app.services.ml.catchment import (
    CatchmentError,
    CatchmentService,
    InvalidCatchmentParameters,
    get_catchment_service,
)
from app.services.ml.demand_prediction import (
    DemandPredictionError,
    DemandPredictionService,
    InsufficientDataError,
    get_demand_prediction_service,
)
from app.services.ml.risk_assessment import (
    RiskAssessmentError,
    RiskAssessmentService,
    get_risk_assessment_service,
)
from app.services.ml.site_selection import (
    InsufficientDataError as SiteSelectionInsufficientDataError,
)
from app.services.ml.site_selection import (
    SiteSelectionError,
    SiteSelectionService,
    get_site_selection_service,
)

__all__ = [
    # Site Selection
    "SiteSelectionService",
    "SiteSelectionError",
    "SiteSelectionInsufficientDataError",
    "get_site_selection_service",
    # Catchment
    "CatchmentService",
    "CatchmentError",
    "InvalidCatchmentParameters",
    "get_catchment_service",
    # Demand Prediction
    "DemandPredictionService",
    "DemandPredictionError",
    "InsufficientDataError",
    "get_demand_prediction_service",
    # Risk Assessment
    "RiskAssessmentService",
    "RiskAssessmentError",
    "get_risk_assessment_service",
]
