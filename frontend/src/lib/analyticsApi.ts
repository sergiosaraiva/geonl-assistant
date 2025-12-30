/**
 * Analytics API client for Predictive Location Analytics.
 *
 * Provides functions for:
 * - Site selection scoring
 * - Catchment analysis
 * - Demand prediction
 * - Risk assessment
 * - Full analytics dashboard
 */
import type {
  SiteScoreRequest,
  SiteScoreResponse,
  CatchmentRequest,
  CatchmentResponse,
  DemandRequest,
  DemandResponse,
  RiskRequest,
  RiskResponse,
  FullAnalyticsRequest,
  FullAnalyticsResponse,
  BusinessTypeOption,
  TravelModeOption,
} from '@/types/analytics';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

// =============================================================================
// Error Handling
// =============================================================================

export class AnalyticsApiError extends Error {
  code: string;
  details?: string;

  constructor(code: string, message: string, details?: string) {
    super(message);
    this.name = 'AnalyticsApiError';
    this.code = code;
    this.details = details;
  }
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const error = await response.json().catch(() => ({
      error_code: 'UNKNOWN',
      message: `HTTP ${response.status}`,
    }));

    throw new AnalyticsApiError(
      error.detail?.error_code || error.error_code || 'UNKNOWN',
      error.detail?.message || error.message || 'Request failed',
      error.detail?.details || error.details
    );
  }

  return response.json();
}

// =============================================================================
// Site Selection API
// =============================================================================

/**
 * Compute site selection score for a location.
 *
 * @param request - Site score request with location and business type
 * @param token - Authentication token
 * @returns Site score response with factor breakdown
 */
export async function computeSiteScore(
  request: SiteScoreRequest,
  token?: string
): Promise<SiteScoreResponse> {
  const response = await fetch(`${API_URL}/api/v1/analytics/site-score`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: JSON.stringify(request),
  });

  return handleResponse<SiteScoreResponse>(response);
}

// =============================================================================
// Catchment Analysis API
// =============================================================================

/**
 * Generate catchment area analysis for a location.
 *
 * @param request - Catchment request with location, mode, and time
 * @param token - Authentication token
 * @returns Catchment response with polygon and demographics
 */
export async function computeCatchment(
  request: CatchmentRequest,
  token?: string
): Promise<CatchmentResponse> {
  const response = await fetch(`${API_URL}/api/v1/analytics/catchment`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: JSON.stringify(request),
  });

  return handleResponse<CatchmentResponse>(response);
}

// =============================================================================
// Demand Prediction API
// =============================================================================

/**
 * Predict visitor demand for a location.
 *
 * @param request - Demand request with location and business type
 * @param token - Authentication token
 * @returns Demand response with visitor predictions
 */
export async function predictDemand(
  request: DemandRequest,
  token?: string
): Promise<DemandResponse> {
  const response = await fetch(`${API_URL}/api/v1/analytics/demand`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: JSON.stringify(request),
  });

  return handleResponse<DemandResponse>(response);
}

// =============================================================================
// Risk Assessment API
// =============================================================================

/**
 * Assess risks for a location.
 *
 * @param request - Risk request with location
 * @param token - Authentication token
 * @returns Risk response with category scores
 */
export async function assessRisk(
  request: RiskRequest,
  token?: string
): Promise<RiskResponse> {
  const response = await fetch(`${API_URL}/api/v1/analytics/risk`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: JSON.stringify(request),
  });

  return handleResponse<RiskResponse>(response);
}

// =============================================================================
// Full Analytics API
// =============================================================================

/**
 * Compute comprehensive location analytics.
 *
 * @param request - Full analytics request
 * @param token - Authentication token
 * @returns Full analytics response with all analyses
 */
export async function computeFullAnalytics(
  request: FullAnalyticsRequest,
  token?: string
): Promise<FullAnalyticsResponse> {
  const response = await fetch(`${API_URL}/api/v1/analytics/full`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: JSON.stringify(request),
  });

  return handleResponse<FullAnalyticsResponse>(response);
}

// =============================================================================
// Utility APIs
// =============================================================================

/**
 * Get list of supported business types.
 *
 * @returns List of business type options
 */
export async function getBusinessTypes(): Promise<{
  business_types: BusinessTypeOption[];
}> {
  const response = await fetch(`${API_URL}/api/v1/analytics/business-types`);
  return handleResponse(response);
}

/**
 * Get list of supported travel modes.
 *
 * @returns List of travel mode options
 */
export async function getTravelModes(): Promise<{
  travel_modes: TravelModeOption[];
}> {
  const response = await fetch(`${API_URL}/api/v1/analytics/travel-modes`);
  return handleResponse(response);
}
