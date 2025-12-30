/**
 * TypeScript types for Predictive Location Analytics.
 *
 * Matches the backend Pydantic schemas in app/schemas/analytics.py
 */

// =============================================================================
// Enums
// =============================================================================

export type BusinessType =
  | 'coffee_shop'
  | 'restaurant'
  | 'retail'
  | 'grocery'
  | 'gym_fitness'
  | 'pharmacy'
  | 'bank'
  | 'gas_station'
  | 'hotel'
  | 'office'
  | 'warehouse'
  | 'healthcare'
  | 'education'
  | 'entertainment'
  | 'other';

export type TravelMode = 'drive' | 'walk' | 'bike' | 'transit';

export type RiskCategory = 'flood' | 'crime' | 'competition' | 'economic';

export type RiskLevel = 'low' | 'medium' | 'high' | 'critical';

// =============================================================================
// Shared Types
// =============================================================================

export interface LocationInput {
  lat: number;
  lng: number;
}

export interface ScoreFactor {
  name: string;
  score: number;
  weight: number;
  description: string;
  details?: Record<string, unknown>;
}

export interface DemographicsBreakdown {
  population?: number;
  median_income?: number;
  median_age?: number;
  households?: number;
  population_density?: number;
  income_brackets?: Record<string, number>;
  age_distribution?: Record<string, number>;
}

export interface SeasonalityData {
  monthly_multipliers: Record<string, number>;
  day_of_week_multipliers: Record<string, number>;
  hourly_distribution?: Record<string, number>;
}

// =============================================================================
// Site Selection Types
// =============================================================================

export interface SiteScoreRequest {
  lat: number;
  lng: number;
  business_type: BusinessType | string;
  radius_meters?: number;
}

export interface SiteScoreResponse {
  score: number;
  grade: string;
  factors: ScoreFactor[];
  recommendations: string[];
  location: LocationInput;
  business_type: string;
  radius_meters: number;
  computed_at: string;
}

// =============================================================================
// Catchment Analysis Types
// =============================================================================

export interface CatchmentRequest {
  lat: number;
  lng: number;
  mode?: TravelMode | string;
  minutes?: number;
  include_demographics?: boolean;
}

export interface CatchmentResponse {
  polygon: GeoJSON.Polygon | GeoJSON.MultiPolygon;
  area_sq_km: number;
  population?: number;
  households?: number;
  demographics?: DemographicsBreakdown;
  poi_counts?: Record<string, number>;
  location: LocationInput;
  mode: string;
  minutes: number;
  computed_at: string;
}

// =============================================================================
// Demand Prediction Types
// =============================================================================

export interface DemandRequest {
  lat: number;
  lng: number;
  business_type: BusinessType | string;
  radius_meters?: number;
}

export interface DemandResponse {
  daily_visitors: number;
  weekly_visitors: number;
  monthly_visitors: number;
  confidence: number;
  confidence_interval: [number, number];
  seasonality?: SeasonalityData;
  factors: ScoreFactor[];
  comparable_businesses?: number;
  location: LocationInput;
  business_type: string;
  computed_at: string;
}

// =============================================================================
// Risk Assessment Types
// =============================================================================

export interface RiskRequest {
  lat: number;
  lng: number;
  business_type?: BusinessType | string;
  radius_meters?: number;
}

export interface RiskScore {
  category: RiskCategory | string;
  score: number;
  level: RiskLevel;
  description: string;
  factors: string[];
  mitigation: string[];
}

export interface RiskResponse {
  overall_score: number;
  overall_level: RiskLevel;
  flood_risk: RiskScore;
  crime_risk: RiskScore;
  competition_risk: RiskScore;
  economic_risk?: RiskScore;
  recommendations: string[];
  location: LocationInput;
  business_type?: string;
  radius_meters: number;
  computed_at: string;
}

// =============================================================================
// Full Analytics Types
// =============================================================================

export interface FullAnalyticsRequest {
  lat: number;
  lng: number;
  business_type: BusinessType | string;
  include_site_score?: boolean;
  include_catchment?: boolean;
  include_demand?: boolean;
  include_risk?: boolean;
  catchment_mode?: TravelMode | string;
  catchment_minutes?: number;
  radius_meters?: number;
}

export interface FullAnalyticsResponse {
  location: LocationInput;
  business_type: string;
  site_score?: SiteScoreResponse;
  catchment?: CatchmentResponse;
  demand?: DemandResponse;
  risk?: RiskResponse;
  summary: string;
  computed_at: string;
}

// =============================================================================
// Error Types
// =============================================================================

export type AnalyticsErrorCode =
  | 'INVALID_LOCATION'
  | 'INVALID_BUSINESS_TYPE'
  | 'INSUFFICIENT_DATA'
  | 'COMPUTATION_ERROR'
  | 'RATE_LIMIT_EXCEEDED'
  | 'SERVICE_UNAVAILABLE';

export interface AnalyticsError {
  success: false;
  error_code: AnalyticsErrorCode;
  message: string;
  details?: string;
}

// =============================================================================
// Utility Types
// =============================================================================

export interface BusinessTypeOption {
  value: BusinessType;
  label: string;
}

export interface TravelModeOption {
  value: TravelMode;
  label: string;
}

// Business type options for UI
export const BUSINESS_TYPE_OPTIONS: BusinessTypeOption[] = [
  { value: 'coffee_shop', label: 'Coffee Shop' },
  { value: 'restaurant', label: 'Restaurant' },
  { value: 'retail', label: 'Retail Store' },
  { value: 'grocery', label: 'Grocery Store' },
  { value: 'gym_fitness', label: 'Gym / Fitness' },
  { value: 'pharmacy', label: 'Pharmacy' },
  { value: 'bank', label: 'Bank' },
  { value: 'gas_station', label: 'Gas Station' },
  { value: 'hotel', label: 'Hotel' },
  { value: 'office', label: 'Office' },
  { value: 'warehouse', label: 'Warehouse' },
  { value: 'healthcare', label: 'Healthcare' },
  { value: 'education', label: 'Education' },
  { value: 'entertainment', label: 'Entertainment' },
  { value: 'other', label: 'Other' },
];

// Travel mode options for UI
export const TRAVEL_MODE_OPTIONS: TravelModeOption[] = [
  { value: 'drive', label: 'Drive' },
  { value: 'walk', label: 'Walk' },
  { value: 'bike', label: 'Bike' },
  { value: 'transit', label: 'Transit' },
];

// =============================================================================
// Helper Functions
// =============================================================================

/**
 * Get grade color based on letter grade
 */
export function getGradeColor(grade: string): string {
  if (grade.startsWith('A')) return '#22c55e'; // green
  if (grade.startsWith('B')) return '#84cc16'; // lime
  if (grade.startsWith('C')) return '#eab308'; // yellow
  if (grade.startsWith('D')) return '#f97316'; // orange
  return '#ef4444'; // red
}

/**
 * Get risk level color
 */
export function getRiskLevelColor(level: RiskLevel): string {
  switch (level) {
    case 'low':
      return '#22c55e'; // green
    case 'medium':
      return '#eab308'; // yellow
    case 'high':
      return '#f97316'; // orange
    case 'critical':
      return '#ef4444'; // red
    default:
      return '#6b7280'; // gray
  }
}

/**
 * Get score color based on 0-100 score
 */
export function getScoreColor(score: number): string {
  if (score >= 80) return '#22c55e'; // green
  if (score >= 60) return '#84cc16'; // lime
  if (score >= 40) return '#eab308'; // yellow
  if (score >= 20) return '#f97316'; // orange
  return '#ef4444'; // red
}

/**
 * Format number with comma separators
 */
export function formatNumber(num: number): string {
  return num.toLocaleString();
}

/**
 * Format confidence as percentage
 */
export function formatConfidence(confidence: number): string {
  return `${Math.round(confidence * 100)}%`;
}
