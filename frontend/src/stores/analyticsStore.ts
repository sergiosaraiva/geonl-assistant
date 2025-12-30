/**
 * Analytics Store - Manages state for the catchment analytics panel.
 *
 * Handles:
 * - Panel visibility
 * - Selected location for analysis
 * - Catchment polygon visualization
 * - Analysis loading state
 */
import { create } from "zustand";
import type { Polygon, MultiPolygon } from "geojson";

// =============================================================================
// Types
// =============================================================================

export interface AnalyticsLocation {
  lat: number;
  lng: number;
}

// =============================================================================
// Store Interface
// =============================================================================

interface AnalyticsState {
  // Panel state
  isPanelOpen: boolean;

  // Location for analysis
  selectedLocation: AnalyticsLocation | null;

  // Catchment polygon to display on map
  catchmentPolygon: Polygon | MultiPolygon | null;

  // Loading state
  isAnalyzing: boolean;

  // Actions
  openPanel: (location: AnalyticsLocation) => void;
  closePanel: () => void;
  clearLocation: () => void;
  setCatchmentPolygon: (polygon: Polygon | MultiPolygon | null) => void;
  clearCatchmentPolygon: () => void;
  setAnalyzing: (isAnalyzing: boolean) => void;
}

// =============================================================================
// Store Implementation
// =============================================================================

export const useAnalyticsStore = create<AnalyticsState>((set) => ({
  // Initial state
  isPanelOpen: false,
  selectedLocation: null,
  catchmentPolygon: null,
  isAnalyzing: false,

  // Actions
  openPanel: (location) =>
    set({
      isPanelOpen: true,
      selectedLocation: location,
    }),

  closePanel: () =>
    set({
      isPanelOpen: false,
      selectedLocation: null,
      catchmentPolygon: null,
      isAnalyzing: false,
    }),

  clearLocation: () =>
    set({
      selectedLocation: null,
      catchmentPolygon: null,
      isAnalyzing: false,
    }),

  setCatchmentPolygon: (polygon) =>
    set({
      catchmentPolygon: polygon,
    }),

  clearCatchmentPolygon: () =>
    set({
      catchmentPolygon: null,
    }),

  setAnalyzing: (isAnalyzing) =>
    set({
      isAnalyzing,
    }),
}));
