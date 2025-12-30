/**
 * Map Interaction Store - Manages drawing and selection state for visual query builder.
 *
 * Handles:
 * - Drawing mode (polygon, circle, rectangle)
 * - Drawn geometry storage
 * - Feature selection (single and multi-select)
 * - Buffer distance configuration
 * - Spatial context generation for API requests
 */
import { create } from "zustand";
import type { Feature, Geometry, Position } from "geojson";

// =============================================================================
// Types
// =============================================================================

export type DrawingMode = "none" | "polygon" | "circle" | "rectangle" | "point";
export type InteractionMode = "pan" | "draw" | "select";

export interface DrawnGeometry {
  type: "Polygon" | "Point" | "Circle";
  coordinates: Position[] | Position[][];
  radiusMeters?: number;
  center?: [number, number]; // [lng, lat]
}

export interface SelectedFeature {
  layerName: string;
  featureId: string | number | null;
  geometry: Geometry | null;
  properties: Record<string, unknown> | null;
}

/**
 * Spatial context sent to the backend API.
 * Matches the SpatialContext schema in the backend.
 */
export interface SpatialContext {
  drawn_geometry?: {
    type: "Polygon" | "Point" | "Circle";
    coordinates: Position[] | Position[][];
    radius_meters?: number;
    center?: [number, number];
  };
  selected_features?: Array<{
    layer_name: string;
    feature_id?: string | number;
    geometry?: Geometry;
    properties?: Record<string, unknown>;
  }>;
  buffer_meters?: number;
}

// =============================================================================
// Store Interface
// =============================================================================

interface MapInteractionState {
  // Current mode
  interactionMode: InteractionMode;
  drawingMode: DrawingMode;

  // Drawn geometry state
  drawnGeometry: DrawnGeometry | null;
  isDrawing: boolean;

  // Selection state
  selectedFeatures: SelectedFeature[];

  // Buffer distance
  bufferMeters: number | null;

  // Actions - Mode management
  setInteractionMode: (mode: InteractionMode) => void;

  // Actions - Drawing
  startDrawing: (mode: DrawingMode) => void;
  completeDrawing: (geometry: DrawnGeometry) => void;
  clearDrawing: () => void;

  // Actions - Selection
  selectFeature: (feature: SelectedFeature, addToSelection?: boolean) => void;
  deselectFeature: (featureId: string | number) => void;
  clearSelection: () => void;

  // Actions - Buffer
  setBufferMeters: (meters: number | null) => void;

  // Computed
  getSpatialContext: () => SpatialContext | null;
  hasSpatialContext: () => boolean;

  // Clear all
  clearAll: () => void;
}

// =============================================================================
// Store Implementation
// =============================================================================

export const useMapInteractionStore = create<MapInteractionState>((set, get) => ({
  // Initial state
  interactionMode: "pan",
  drawingMode: "none",
  drawnGeometry: null,
  isDrawing: false,
  selectedFeatures: [],
  bufferMeters: null,

  // Mode management
  setInteractionMode: (mode) =>
    set({
      interactionMode: mode,
      drawingMode: mode === "draw" ? "polygon" : "none",
      isDrawing: false,
    }),

  // Drawing actions
  startDrawing: (mode) =>
    set({
      drawingMode: mode,
      isDrawing: true,
      interactionMode: "draw",
      // Clear previous drawing when starting new
      drawnGeometry: null,
    }),

  completeDrawing: (geometry) =>
    set({
      drawnGeometry: geometry,
      isDrawing: false,
      drawingMode: "none",
    }),

  clearDrawing: () =>
    set({
      drawnGeometry: null,
      isDrawing: false,
      drawingMode: "none",
    }),

  // Selection actions
  selectFeature: (feature, addToSelection = false) =>
    set((state) => ({
      selectedFeatures: addToSelection
        ? [...state.selectedFeatures, feature]
        : [feature],
      interactionMode: "select",
    })),

  deselectFeature: (featureId) =>
    set((state) => ({
      selectedFeatures: state.selectedFeatures.filter(
        (f) => f.featureId !== featureId
      ),
    })),

  clearSelection: () => set({ selectedFeatures: [] }),

  // Buffer actions
  setBufferMeters: (meters) => set({ bufferMeters: meters }),

  // Get spatial context for API request
  getSpatialContext: () => {
    const state = get();

    // No context if nothing is drawn or selected
    if (!state.drawnGeometry && state.selectedFeatures.length === 0) {
      return null;
    }

    const context: SpatialContext = {};

    // Add drawn geometry
    if (state.drawnGeometry) {
      context.drawn_geometry = {
        type: state.drawnGeometry.type,
        coordinates: state.drawnGeometry.coordinates,
        ...(state.drawnGeometry.radiusMeters && {
          radius_meters: state.drawnGeometry.radiusMeters,
        }),
        ...(state.drawnGeometry.center && {
          center: state.drawnGeometry.center,
        }),
      };
    }

    // Add selected features
    if (state.selectedFeatures.length > 0) {
      context.selected_features = state.selectedFeatures.map((f) => ({
        layer_name: f.layerName,
        ...(f.featureId != null && { feature_id: f.featureId }),
        ...(f.geometry && { geometry: f.geometry }),
        ...(f.properties && { properties: f.properties }),
      }));
    }

    // Add buffer if set
    if (state.bufferMeters != null && state.bufferMeters > 0) {
      context.buffer_meters = state.bufferMeters;
    }

    return context;
  },

  // Check if spatial context exists
  hasSpatialContext: () => {
    const state = get();
    return !!state.drawnGeometry || state.selectedFeatures.length > 0;
  },

  // Clear all state
  clearAll: () =>
    set({
      drawnGeometry: null,
      isDrawing: false,
      drawingMode: "none",
      selectedFeatures: [],
      bufferMeters: null,
      interactionMode: "pan",
    }),
}));
