/**
 * React hooks for Predictive Location Analytics.
 *
 * Uses TanStack Query for data fetching and caching.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useSession } from 'next-auth/react';

import {
  computeSiteScore,
  computeCatchment,
  predictDemand,
  assessRisk,
  computeFullAnalytics,
  getBusinessTypes,
  getTravelModes,
  AnalyticsApiError,
} from '@/lib/analyticsApi';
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

// =============================================================================
// Query Keys
// =============================================================================

export const analyticsKeys = {
  all: ['analytics'] as const,
  siteScore: (request: SiteScoreRequest) =>
    [...analyticsKeys.all, 'siteScore', request] as const,
  catchment: (request: CatchmentRequest) =>
    [...analyticsKeys.all, 'catchment', request] as const,
  demand: (request: DemandRequest) =>
    [...analyticsKeys.all, 'demand', request] as const,
  risk: (request: RiskRequest) =>
    [...analyticsKeys.all, 'risk', request] as const,
  full: (request: FullAnalyticsRequest) =>
    [...analyticsKeys.all, 'full', request] as const,
  businessTypes: () => [...analyticsKeys.all, 'businessTypes'] as const,
  travelModes: () => [...analyticsKeys.all, 'travelModes'] as const,
};

// =============================================================================
// Site Selection Hook
// =============================================================================

/**
 * Hook for computing site selection score.
 *
 * @example
 * ```tsx
 * const { mutate, data, isLoading } = useSiteScore();
 * mutate({ lat: 47.6, lng: -122.3, business_type: 'coffee_shop' });
 * ```
 */
export function useSiteScore() {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useMutation<SiteScoreResponse, AnalyticsApiError, SiteScoreRequest>({
    mutationFn: (request) => computeSiteScore(request, token),
  });
}

/**
 * Hook for computing site selection score with caching.
 * Use this when you want to cache results for the same location.
 */
export function useSiteScoreQuery(
  request: SiteScoreRequest | null,
  enabled = true
) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<SiteScoreResponse, AnalyticsApiError>({
    queryKey: analyticsKeys.siteScore(request!),
    queryFn: () => computeSiteScore(request!, token),
    enabled: enabled && !!request && !!token,
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
}

// =============================================================================
// Catchment Analysis Hook
// =============================================================================

/**
 * Hook for computing catchment analysis.
 *
 * @example
 * ```tsx
 * const { mutate, data, isLoading } = useCatchment();
 * mutate({ lat: 47.6, lng: -122.3, mode: 'drive', minutes: 10 });
 * ```
 */
export function useCatchment() {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useMutation<CatchmentResponse, AnalyticsApiError, CatchmentRequest>({
    mutationFn: (request) => computeCatchment(request, token),
  });
}

/**
 * Hook for computing catchment with caching.
 */
export function useCatchmentQuery(
  request: CatchmentRequest | null,
  enabled = true
) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<CatchmentResponse, AnalyticsApiError>({
    queryKey: analyticsKeys.catchment(request!),
    queryFn: () => computeCatchment(request!, token),
    enabled: enabled && !!request && !!token,
    staleTime: 5 * 60 * 1000,
  });
}

// =============================================================================
// Demand Prediction Hook
// =============================================================================

/**
 * Hook for predicting demand.
 *
 * @example
 * ```tsx
 * const { mutate, data, isLoading } = useDemandPrediction();
 * mutate({ lat: 47.6, lng: -122.3, business_type: 'restaurant' });
 * ```
 */
export function useDemandPrediction() {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useMutation<DemandResponse, AnalyticsApiError, DemandRequest>({
    mutationFn: (request) => predictDemand(request, token),
  });
}

/**
 * Hook for predicting demand with caching.
 */
export function useDemandPredictionQuery(
  request: DemandRequest | null,
  enabled = true
) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<DemandResponse, AnalyticsApiError>({
    queryKey: analyticsKeys.demand(request!),
    queryFn: () => predictDemand(request!, token),
    enabled: enabled && !!request && !!token,
    staleTime: 5 * 60 * 1000,
  });
}

// =============================================================================
// Risk Assessment Hook
// =============================================================================

/**
 * Hook for assessing risk.
 *
 * @example
 * ```tsx
 * const { mutate, data, isLoading } = useRiskAssessment();
 * mutate({ lat: 47.6, lng: -122.3, business_type: 'coffee_shop' });
 * ```
 */
export function useRiskAssessment() {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useMutation<RiskResponse, AnalyticsApiError, RiskRequest>({
    mutationFn: (request) => assessRisk(request, token),
  });
}

/**
 * Hook for assessing risk with caching.
 */
export function useRiskAssessmentQuery(
  request: RiskRequest | null,
  enabled = true
) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<RiskResponse, AnalyticsApiError>({
    queryKey: analyticsKeys.risk(request!),
    queryFn: () => assessRisk(request!, token),
    enabled: enabled && !!request && !!token,
    staleTime: 5 * 60 * 1000,
  });
}

// =============================================================================
// Full Analytics Hook
// =============================================================================

/**
 * Hook for computing full analytics.
 *
 * @example
 * ```tsx
 * const { mutate, data, isLoading } = useFullAnalytics();
 * mutate({
 *   lat: 47.6,
 *   lng: -122.3,
 *   business_type: 'coffee_shop',
 *   include_site_score: true,
 *   include_catchment: true,
 *   include_demand: true,
 *   include_risk: true,
 * });
 * ```
 */
export function useFullAnalytics() {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useMutation<
    FullAnalyticsResponse,
    AnalyticsApiError,
    FullAnalyticsRequest
  >({
    mutationFn: (request) => computeFullAnalytics(request, token),
  });
}

/**
 * Hook for computing full analytics with caching.
 */
export function useFullAnalyticsQuery(
  request: FullAnalyticsRequest | null,
  enabled = true
) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  return useQuery<FullAnalyticsResponse, AnalyticsApiError>({
    queryKey: analyticsKeys.full(request!),
    queryFn: () => computeFullAnalytics(request!, token),
    enabled: enabled && !!request && !!token,
    staleTime: 5 * 60 * 1000,
  });
}

// =============================================================================
// Utility Hooks
// =============================================================================

/**
 * Hook for getting business types.
 */
export function useBusinessTypes() {
  return useQuery<{ business_types: BusinessTypeOption[] }, AnalyticsApiError>({
    queryKey: analyticsKeys.businessTypes(),
    queryFn: getBusinessTypes,
    staleTime: 60 * 60 * 1000, // 1 hour
  });
}

/**
 * Hook for getting travel modes.
 */
export function useTravelModes() {
  return useQuery<{ travel_modes: TravelModeOption[] }, AnalyticsApiError>({
    queryKey: analyticsKeys.travelModes(),
    queryFn: getTravelModes,
    staleTime: 60 * 60 * 1000, // 1 hour
  });
}

// =============================================================================
// Invalidation Helpers
// =============================================================================

/**
 * Hook for invalidating analytics queries.
 * Useful when location or business type changes.
 */
export function useInvalidateAnalytics() {
  const queryClient = useQueryClient();

  return {
    invalidateAll: () =>
      queryClient.invalidateQueries({ queryKey: analyticsKeys.all }),
    invalidateSiteScore: () =>
      queryClient.invalidateQueries({
        queryKey: [...analyticsKeys.all, 'siteScore'],
      }),
    invalidateCatchment: () =>
      queryClient.invalidateQueries({
        queryKey: [...analyticsKeys.all, 'catchment'],
      }),
    invalidateDemand: () =>
      queryClient.invalidateQueries({
        queryKey: [...analyticsKeys.all, 'demand'],
      }),
    invalidateRisk: () =>
      queryClient.invalidateQueries({
        queryKey: [...analyticsKeys.all, 'risk'],
      }),
    invalidateFull: () =>
      queryClient.invalidateQueries({
        queryKey: [...analyticsKeys.all, 'full'],
      }),
  };
}
