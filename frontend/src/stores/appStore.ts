import { create } from "zustand";
import type { FeatureCollection, Feature, Geometry } from "geojson";
import type { Message, MapState, TemporaryLayer, OperationPreview } from "@/types";
import type {
  VisualizationType,
  VisualizationConfig,
  BasemapType,
  LegendItem,
  ClassificationMethod,
} from "@/types/visualization";
import type {
  ViewState3D,
  ExtrusionConfig,
} from "@/types/visualization3d";
import {
  DEFAULT_VIEW_STATE_3D,
  DEFAULT_EXTRUSION_CONFIG,
} from "@/types/visualization3d";

interface AppState {
  // Session
  sessionId: string;

  // Chat
  messages: Message[];
  isQuerying: boolean;

  // Map
  mapState: MapState;
  queryResults: FeatureCollection | null;
  selectedFeature: Feature<Geometry> | null;

  // Temporary Layers (from operations)
  temporaryLayers: TemporaryLayer[];
  visibleTempLayers: string[];

  // Operation state
  operationPreview: OperationPreview | null;
  showOperationConfirm: boolean;
  isExecutingOperation: boolean;

  // Visualization state
  visualizationConfig: VisualizationConfig;
  basemap: BasemapType;
  legendItems: LegendItem[];

  // 3D View state
  is3DEnabled: boolean;
  viewState3D: ViewState3D;
  extrusionConfig: ExtrusionConfig;

  // Actions
  addMessage: (message: Omit<Message, "id" | "timestamp">) => void;
  updateLastMessage: (updates: Partial<Message>) => void;
  clearMessages: () => void;
  setQuerying: (isQuerying: boolean) => void;
  setQueryResults: (results: FeatureCollection | null) => void;
  setSelectedFeature: (feature: Feature<Geometry> | null) => void;
  setMapState: (state: Partial<MapState>) => void;

  // Temporary layer actions
  setTemporaryLayers: (layers: TemporaryLayer[]) => void;
  addTemporaryLayer: (layer: TemporaryLayer) => void;
  removeTemporaryLayer: (layerId: string) => void;
  toggleTempLayerVisibility: (layerId: string) => void;

  // Operation actions
  setOperationPreview: (preview: OperationPreview | null) => void;
  setShowOperationConfirm: (show: boolean) => void;
  setExecutingOperation: (executing: boolean) => void;

  // Visualization actions
  setVisualizationType: (type: VisualizationType) => void;
  setVisualizationAttribute: (attribute: string | undefined) => void;
  setVisualizationConfig: (config: Partial<VisualizationConfig>) => void;
  setBasemap: (basemap: BasemapType) => void;
  setLegendItems: (items: LegendItem[]) => void;
  resetVisualization: () => void;

  // 3D View actions
  toggle3DView: () => void;
  set3DEnabled: (enabled: boolean) => void;
  setViewState3D: (viewState: Partial<ViewState3D>) => void;
  setExtrusionConfig: (config: Partial<ExtrusionConfig>) => void;
  sync2DTo3D: () => void;
}

export const useAppStore = create<AppState>((set) => ({
  // Initial state
  sessionId: crypto.randomUUID(),
  messages: [],
  isQuerying: false,
  mapState: {
    center: [-74.006, 40.7128], // NYC
    zoom: 12,
    selectedFeature: null,
  },
  queryResults: null,
  selectedFeature: null,

  // Temporary layers
  temporaryLayers: [],
  visibleTempLayers: [],

  // Operation state
  operationPreview: null,
  showOperationConfirm: false,
  isExecutingOperation: false,

  // Visualization state
  visualizationConfig: {
    type: "default",
    classificationMethod: "quantile",
    numClasses: 5,
    radius: 25,
    blur: 15,
    maxZoom: 17,
    minSize: 5,
    maxSize: 30,
  },
  basemap: "street",
  legendItems: [],

  // 3D View state
  is3DEnabled: false,
  viewState3D: DEFAULT_VIEW_STATE_3D,
  extrusionConfig: DEFAULT_EXTRUSION_CONFIG,

  // Actions
  addMessage: (message) =>
    set((state) => ({
      messages: [
        ...state.messages,
        {
          ...message,
          id: crypto.randomUUID(),
          timestamp: new Date(),
        },
      ],
    })),

  updateLastMessage: (updates) =>
    set((state) => {
      const messages = [...state.messages];
      if (messages.length > 0) {
        messages[messages.length - 1] = {
          ...messages[messages.length - 1],
          ...updates,
        };
      }
      return { messages };
    }),

  clearMessages: () =>
    set({
      messages: [],
      queryResults: null,
      temporaryLayers: [],
      visibleTempLayers: [],
      sessionId: crypto.randomUUID(),
    }),

  setQuerying: (isQuerying) => set({ isQuerying }),

  setQueryResults: (queryResults) => set({ queryResults }),

  setSelectedFeature: (selectedFeature) => set({ selectedFeature }),

  setMapState: (newState) =>
    set((state) => ({
      mapState: { ...state.mapState, ...newState },
    })),

  // Temporary layer actions
  setTemporaryLayers: (layers) => set({ temporaryLayers: layers }),

  addTemporaryLayer: (layer) =>
    set((state) => ({
      temporaryLayers: [...state.temporaryLayers, layer],
      visibleTempLayers: [...state.visibleTempLayers, layer.layer_id],
    })),

  removeTemporaryLayer: (layerId) =>
    set((state) => ({
      temporaryLayers: state.temporaryLayers.filter(
        (l) => l.layer_id !== layerId
      ),
      visibleTempLayers: state.visibleTempLayers.filter((id) => id !== layerId),
    })),

  toggleTempLayerVisibility: (layerId) =>
    set((state) => ({
      visibleTempLayers: state.visibleTempLayers.includes(layerId)
        ? state.visibleTempLayers.filter((id) => id !== layerId)
        : [...state.visibleTempLayers, layerId],
    })),

  // Operation actions
  setOperationPreview: (preview) => set({ operationPreview: preview }),

  setShowOperationConfirm: (show) => set({ showOperationConfirm: show }),

  setExecutingOperation: (executing) => set({ isExecutingOperation: executing }),

  // Visualization actions
  setVisualizationType: (type) =>
    set((state) => ({
      visualizationConfig: { ...state.visualizationConfig, type },
      // Clear legend when switching to non-data-driven types
      legendItems: ["default", "cluster", "heatmap"].includes(type)
        ? []
        : state.legendItems,
    })),

  setVisualizationAttribute: (attribute) =>
    set((state) => ({
      visualizationConfig: { ...state.visualizationConfig, attribute },
    })),

  setVisualizationConfig: (config) =>
    set((state) => {
      // Filter out dangerous keys to prevent prototype pollution
      const safeConfig = Object.fromEntries(
        Object.entries(config).filter(
          ([key]) => !["__proto__", "constructor", "prototype"].includes(key)
        )
      );
      return {
        visualizationConfig: { ...state.visualizationConfig, ...safeConfig },
      };
    }),

  setBasemap: (basemap) => set({ basemap }),

  setLegendItems: (legendItems) => set({ legendItems }),

  resetVisualization: () =>
    set({
      visualizationConfig: {
        type: "default",
        classificationMethod: "quantile",
        numClasses: 5,
        radius: 25,
        blur: 15,
        maxZoom: 17,
        minSize: 5,
        maxSize: 30,
      },
      legendItems: [],
    }),

  // 3D View actions
  toggle3DView: () =>
    set((state) => ({ is3DEnabled: !state.is3DEnabled })),

  set3DEnabled: (enabled) => set({ is3DEnabled: enabled }),

  setViewState3D: (viewState) =>
    set((state) => ({
      viewState3D: { ...state.viewState3D, ...viewState },
    })),

  setExtrusionConfig: (config) =>
    set((state) => {
      // Filter out dangerous keys to prevent prototype pollution
      const safeConfig = Object.fromEntries(
        Object.entries(config).filter(
          ([key]) => !["__proto__", "constructor", "prototype"].includes(key)
        )
      );
      return {
        extrusionConfig: { ...state.extrusionConfig, ...safeConfig },
      };
    }),

  sync2DTo3D: () =>
    set((state) => ({
      viewState3D: {
        ...state.viewState3D,
        longitude: state.mapState.center[0],
        latitude: state.mapState.center[1],
        zoom: state.mapState.zoom,
      },
    })),
}));
