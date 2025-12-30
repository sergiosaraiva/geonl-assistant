/**
 * Tests for appStore (Zustand state management)
 * Tests all store actions and state management
 */

import { useAppStore } from "../appStore";
import type { TemporaryLayer } from "@/types";

// Helper to create mock temporary layers
function createMockLayer(overrides: Partial<TemporaryLayer> & { layer_id: string; name: string }): TemporaryLayer {
  const { layer_id, name, feature_count, geometry_type, ...rest } = overrides;
  return {
    layer_id,
    session_id: "test-session",
    name,
    created_at: new Date().toISOString(),
    expires_at: new Date(Date.now() + 3600000).toISOString(),
    operation_type: "buffer",
    source_query: "test query",
    feature_count: feature_count ?? 1,
    geometry_type: geometry_type ?? "Point",
    bbox: [-74, 40, -73, 41],
    properties: ["id", "name"],
    ...rest,
  };
}

// Reset store before each test
beforeEach(() => {
  useAppStore.setState({
    sessionId: "test-session-id",
    messages: [],
    isQuerying: false,
    mapState: {
      center: [-74.006, 40.7128],
      zoom: 12,
      selectedFeature: null,
    },
    queryResults: null,
    selectedFeature: null,
    temporaryLayers: [],
    visibleTempLayers: [],
    operationPreview: null,
    showOperationConfirm: false,
    isExecutingOperation: false,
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
  });
});

describe("appStore - Message Management", () => {
  test("should add a new message", () => {
    const store = useAppStore.getState();

    store.addMessage({
      role: "user",
      content: "Find parks near me",
    });

    const state = useAppStore.getState();
    expect(state.messages).toHaveLength(1);
    expect(state.messages[0].role).toBe("user");
    expect(state.messages[0].content).toBe("Find parks near me");
    expect(state.messages[0].id).toBeDefined();
    expect(state.messages[0].timestamp).toBeDefined();
  });

  test("should add multiple messages", () => {
    const store = useAppStore.getState();

    store.addMessage({ role: "user", content: "Query 1" });
    store.addMessage({ role: "assistant", content: "Response 1" });

    const state = useAppStore.getState();
    expect(state.messages).toHaveLength(2);
    expect(state.messages[0].role).toBe("user");
    expect(state.messages[1].role).toBe("assistant");
  });

  test("should update last message", () => {
    const store = useAppStore.getState();

    store.addMessage({ role: "assistant", content: "Loading...", isLoading: true });
    store.updateLastMessage({ content: "Found 5 parks", isLoading: false });

    const state = useAppStore.getState();
    expect(state.messages[0].content).toBe("Found 5 parks");
    expect(state.messages[0].isLoading).toBe(false);
  });

  test("should clear all messages", () => {
    const store = useAppStore.getState();

    store.addMessage({ role: "user", content: "Test" });
    store.addMessage({ role: "assistant", content: "Response" });
    store.clearMessages();

    const state = useAppStore.getState();
    expect(state.messages).toHaveLength(0);
    expect(state.queryResults).toBeNull();
    expect(state.temporaryLayers).toHaveLength(0);
  });

  test("should reset session ID on clear", () => {
    const store = useAppStore.getState();
    const oldSessionId = store.sessionId;

    store.clearMessages();

    const state = useAppStore.getState();
    expect(state.sessionId).not.toBe(oldSessionId);
  });
});

describe("appStore - Query State", () => {
  test("should set querying state", () => {
    const store = useAppStore.getState();

    store.setQuerying(true);
    expect(useAppStore.getState().isQuerying).toBe(true);

    store.setQuerying(false);
    expect(useAppStore.getState().isQuerying).toBe(false);
  });

  test("should set query results", () => {
    const store = useAppStore.getState();
    const mockGeoJSON = {
      type: "FeatureCollection" as const,
      features: [
        {
          type: "Feature" as const,
          properties: { name: "Central Park" },
          geometry: { type: "Point" as const, coordinates: [-73.97, 40.77] },
        },
      ],
    };

    store.setQueryResults(mockGeoJSON);

    const state = useAppStore.getState();
    expect(state.queryResults).toEqual(mockGeoJSON);
    expect(state.queryResults?.features).toHaveLength(1);
  });

  test("should clear query results", () => {
    const store = useAppStore.getState();

    store.setQueryResults({
      type: "FeatureCollection",
      features: [],
    });
    store.setQueryResults(null);

    expect(useAppStore.getState().queryResults).toBeNull();
  });
});

describe("appStore - Map State", () => {
  test("should update map center", () => {
    const store = useAppStore.getState();

    store.setMapState({ center: [-122.4, 37.8] });

    const state = useAppStore.getState();
    expect(state.mapState.center).toEqual([-122.4, 37.8]);
  });

  test("should update map zoom", () => {
    const store = useAppStore.getState();

    store.setMapState({ zoom: 15 });

    expect(useAppStore.getState().mapState.zoom).toBe(15);
  });

  test("should preserve other map state when updating", () => {
    const store = useAppStore.getState();
    const originalCenter = store.mapState.center;

    store.setMapState({ zoom: 18 });

    const state = useAppStore.getState();
    expect(state.mapState.center).toEqual(originalCenter);
    expect(state.mapState.zoom).toBe(18);
  });

  test("should set selected feature", () => {
    const store = useAppStore.getState();
    const mockFeature = {
      type: "Feature" as const,
      properties: { name: "Test Park" },
      geometry: { type: "Point" as const, coordinates: [0, 0] },
    };

    store.setSelectedFeature(mockFeature);

    expect(useAppStore.getState().selectedFeature).toEqual(mockFeature);
  });
});

describe("appStore - Temporary Layers", () => {
  test("should add temporary layer", () => {
    const store = useAppStore.getState();
    const mockLayer = createMockLayer({
      layer_id: "layer-1",
      name: "Buffer Zone",
      feature_count: 5,
      geometry_type: "Polygon",
    });

    store.addTemporaryLayer(mockLayer);

    const state = useAppStore.getState();
    expect(state.temporaryLayers).toHaveLength(1);
    expect(state.temporaryLayers[0].layer_id).toBe("layer-1");
    expect(state.visibleTempLayers).toContain("layer-1");
  });

  test("should remove temporary layer", () => {
    const store = useAppStore.getState();

    store.addTemporaryLayer(createMockLayer({
      layer_id: "layer-1",
      name: "Layer 1",
      feature_count: 1,
      geometry_type: "Point",
    }));
    store.addTemporaryLayer(createMockLayer({
      layer_id: "layer-2",
      name: "Layer 2",
      feature_count: 2,
      geometry_type: "Point",
    }));

    store.removeTemporaryLayer("layer-1");

    const state = useAppStore.getState();
    expect(state.temporaryLayers).toHaveLength(1);
    expect(state.temporaryLayers[0].layer_id).toBe("layer-2");
    expect(state.visibleTempLayers).not.toContain("layer-1");
  });

  test("should toggle layer visibility", () => {
    const store = useAppStore.getState();

    store.addTemporaryLayer(createMockLayer({
      layer_id: "layer-1",
      name: "Test Layer",
      feature_count: 1,
      geometry_type: "Point",
    }));

    // Initially visible
    expect(useAppStore.getState().visibleTempLayers).toContain("layer-1");

    // Toggle off
    store.toggleTempLayerVisibility("layer-1");
    expect(useAppStore.getState().visibleTempLayers).not.toContain("layer-1");

    // Toggle on
    store.toggleTempLayerVisibility("layer-1");
    expect(useAppStore.getState().visibleTempLayers).toContain("layer-1");
  });

  test("should set all temporary layers", () => {
    const store = useAppStore.getState();
    const layers = [
      createMockLayer({
        layer_id: "layer-1",
        name: "Layer 1",
        feature_count: 1,
        geometry_type: "Point",
      }),
      createMockLayer({
        layer_id: "layer-2",
        name: "Layer 2",
        feature_count: 2,
        geometry_type: "Polygon",
      }),
    ];

    store.setTemporaryLayers(layers);

    expect(useAppStore.getState().temporaryLayers).toHaveLength(2);
  });
});

describe("appStore - Operation State", () => {
  test("should set operation preview", () => {
    const store = useAppStore.getState();
    const mockPreview = {
      operation: "buffer",
      description: "Create 500m buffer",
      affected_features: 10,
    };

    store.setOperationPreview(mockPreview as any);

    expect(useAppStore.getState().operationPreview).toEqual(mockPreview);
  });

  test("should clear operation preview", () => {
    const store = useAppStore.getState();

    store.setOperationPreview({ operation: "test" } as any);
    store.setOperationPreview(null);

    expect(useAppStore.getState().operationPreview).toBeNull();
  });

  test("should toggle operation confirm dialog", () => {
    const store = useAppStore.getState();

    store.setShowOperationConfirm(true);
    expect(useAppStore.getState().showOperationConfirm).toBe(true);

    store.setShowOperationConfirm(false);
    expect(useAppStore.getState().showOperationConfirm).toBe(false);
  });

  test("should set executing operation state", () => {
    const store = useAppStore.getState();

    store.setExecutingOperation(true);
    expect(useAppStore.getState().isExecutingOperation).toBe(true);

    store.setExecutingOperation(false);
    expect(useAppStore.getState().isExecutingOperation).toBe(false);
  });
});

describe("appStore - Visualization State", () => {
  test("should set visualization type", () => {
    const store = useAppStore.getState();

    store.setVisualizationType("choropleth");

    expect(useAppStore.getState().visualizationConfig.type).toBe("choropleth");
  });

  test("should clear legend for non-data-driven types", () => {
    const store = useAppStore.getState();

    // Set some legend items
    store.setLegendItems([{ color: "#ff0000", label: "High", min: 0, max: 100 }]);

    // Switch to heatmap (non-data-driven)
    store.setVisualizationType("heatmap");

    expect(useAppStore.getState().legendItems).toHaveLength(0);
  });

  test("should set visualization attribute", () => {
    const store = useAppStore.getState();

    store.setVisualizationAttribute("population");

    expect(useAppStore.getState().visualizationConfig.attribute).toBe("population");
  });

  test("should set visualization config", () => {
    const store = useAppStore.getState();

    store.setVisualizationConfig({
      numClasses: 7,
      classificationMethod: "natural",
    });

    const state = useAppStore.getState();
    expect(state.visualizationConfig.numClasses).toBe(7);
    expect(state.visualizationConfig.classificationMethod).toBe("natural");
  });

  test("should filter out dangerous config keys (__proto__)", () => {
    const store = useAppStore.getState();
    const originalProto = Object.getPrototypeOf(store.visualizationConfig);

    store.setVisualizationConfig({
      __proto__: { malicious: true },
      numClasses: 5,
    } as any);

    const state = useAppStore.getState();
    expect(state.visualizationConfig.numClasses).toBe(5);
    expect(Object.getPrototypeOf(state.visualizationConfig)).toBe(originalProto);
  });

  test("should filter out dangerous config keys (constructor)", () => {
    const store = useAppStore.getState();

    store.setVisualizationConfig({
      constructor: { malicious: true },
      numClasses: 3,
    } as any);

    const state = useAppStore.getState();
    expect(state.visualizationConfig.numClasses).toBe(3);
    // constructor should be filtered
    expect((state.visualizationConfig as any).constructor).toBe(Object);
  });

  test("should set basemap", () => {
    const store = useAppStore.getState();

    store.setBasemap("satellite");

    expect(useAppStore.getState().basemap).toBe("satellite");
  });

  test("should set legend items", () => {
    const store = useAppStore.getState();
    const legendItems = [
      { color: "#ff0000", label: "High", min: 75, max: 100 },
      { color: "#00ff00", label: "Low", min: 0, max: 25 },
    ];

    store.setLegendItems(legendItems);

    expect(useAppStore.getState().legendItems).toEqual(legendItems);
  });

  test("should reset visualization", () => {
    const store = useAppStore.getState();

    // Modify visualization state
    store.setVisualizationType("choropleth");
    store.setVisualizationAttribute("population");
    store.setLegendItems([{ color: "#ff0000", label: "Test", min: 0, max: 100 }]);

    // Reset
    store.resetVisualization();

    const state = useAppStore.getState();
    expect(state.visualizationConfig.type).toBe("default");
    expect(state.visualizationConfig.attribute).toBeUndefined();
    expect(state.legendItems).toHaveLength(0);
  });
});

describe("appStore - Initial State", () => {
  test("should have default map center (NYC)", () => {
    // Create fresh store instance
    const freshStore = useAppStore.getState();
    // Note: We reset in beforeEach, so this checks the reset state
    expect(freshStore.mapState.center).toEqual([-74.006, 40.7128]);
  });

  test("should have default zoom level", () => {
    expect(useAppStore.getState().mapState.zoom).toBe(12);
  });

  test("should start with empty messages", () => {
    expect(useAppStore.getState().messages).toHaveLength(0);
  });

  test("should start with no query results", () => {
    expect(useAppStore.getState().queryResults).toBeNull();
  });

  test("should have default visualization config", () => {
    const config = useAppStore.getState().visualizationConfig;
    expect(config.type).toBe("default");
    expect(config.numClasses).toBe(5);
    expect(config.classificationMethod).toBe("quantile");
  });
});
