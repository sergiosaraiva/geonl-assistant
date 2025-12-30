/**
 * Tests for mapInteractionStore - manages drawing and selection state
 * for the visual query builder feature.
 */

import { act } from "@testing-library/react";
import { useMapInteractionStore } from "../mapInteractionStore";
import type {
  DrawnGeometry,
  SelectedFeature,
  SpatialContext,
} from "../mapInteractionStore";

describe("mapInteractionStore", () => {
  // Reset store before each test
  beforeEach(() => {
    const store = useMapInteractionStore.getState();
    store.clearAll();
  });

  describe("initial state", () => {
    it("should have correct initial values", () => {
      const state = useMapInteractionStore.getState();

      expect(state.interactionMode).toBe("pan");
      expect(state.drawingMode).toBe("none");
      expect(state.drawnGeometry).toBeNull();
      expect(state.isDrawing).toBe(false);
      expect(state.selectedFeatures).toEqual([]);
      expect(state.bufferMeters).toBeNull();
    });
  });

  describe("mode management", () => {
    it("should set interaction mode to pan", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.setInteractionMode("pan");
      });

      const state = useMapInteractionStore.getState();
      expect(state.interactionMode).toBe("pan");
      expect(state.drawingMode).toBe("none");
    });

    it("should set interaction mode to select", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.setInteractionMode("select");
      });

      const state = useMapInteractionStore.getState();
      expect(state.interactionMode).toBe("select");
    });

    it("should set interaction mode to draw with default polygon mode", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.setInteractionMode("draw");
      });

      const state = useMapInteractionStore.getState();
      expect(state.interactionMode).toBe("draw");
      expect(state.drawingMode).toBe("polygon");
    });
  });

  describe("drawing", () => {
    it("should start drawing with polygon mode", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.startDrawing("polygon");
      });

      const state = useMapInteractionStore.getState();
      expect(state.interactionMode).toBe("draw");
      expect(state.drawingMode).toBe("polygon");
      expect(state.isDrawing).toBe(true);
      expect(state.drawnGeometry).toBeNull(); // Cleared on start
    });

    it("should start drawing with circle mode", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.startDrawing("circle");
      });

      const state = useMapInteractionStore.getState();
      expect(state.drawingMode).toBe("circle");
      expect(state.isDrawing).toBe(true);
    });

    it("should start drawing with rectangle mode", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.startDrawing("rectangle");
      });

      const state = useMapInteractionStore.getState();
      expect(state.drawingMode).toBe("rectangle");
      expect(state.isDrawing).toBe(true);
    });

    it("should complete drawing and store geometry", () => {
      const store = useMapInteractionStore.getState();
      const geometry: DrawnGeometry = {
        type: "Polygon",
        coordinates: [
          [
            [-73.97, 40.77],
            [-73.98, 40.77],
            [-73.98, 40.76],
            [-73.97, 40.76],
            [-73.97, 40.77],
          ],
        ],
      };

      act(() => {
        store.startDrawing("polygon");
        store.completeDrawing(geometry);
      });

      const state = useMapInteractionStore.getState();
      expect(state.drawnGeometry).toEqual(geometry);
      expect(state.isDrawing).toBe(false);
      expect(state.drawingMode).toBe("none");
    });

    it("should clear drawing", () => {
      const store = useMapInteractionStore.getState();
      const geometry: DrawnGeometry = {
        type: "Polygon",
        coordinates: [[[0, 0], [1, 0], [1, 1], [0, 0]]],
      };

      act(() => {
        store.completeDrawing(geometry);
        store.clearDrawing();
      });

      const state = useMapInteractionStore.getState();
      expect(state.drawnGeometry).toBeNull();
      expect(state.isDrawing).toBe(false);
    });

    it("should store circle geometry with radius", () => {
      const store = useMapInteractionStore.getState();
      const circleGeometry: DrawnGeometry = {
        type: "Circle",
        coordinates: [[-73.97, 40.77]],
        radiusMeters: 1000,
        center: [-73.97, 40.77],
      };

      act(() => {
        store.startDrawing("circle");
        store.completeDrawing(circleGeometry);
      });

      const state = useMapInteractionStore.getState();
      expect(state.drawnGeometry).toEqual(circleGeometry);
      expect(state.drawnGeometry?.radiusMeters).toBe(1000);
      expect(state.drawnGeometry?.center).toEqual([-73.97, 40.77]);
    });
  });

  describe("selection", () => {
    const mockFeature: SelectedFeature = {
      layerName: "geo_parks",
      featureId: 1,
      geometry: { type: "Point", coordinates: [-73.97, 40.77] },
      properties: { name: "Central Park" },
    };

    it("should select a single feature", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.selectFeature(mockFeature);
      });

      const state = useMapInteractionStore.getState();
      expect(state.selectedFeatures).toHaveLength(1);
      expect(state.selectedFeatures[0]).toEqual(mockFeature);
      expect(state.interactionMode).toBe("select");
    });

    it("should replace selection by default", () => {
      const store = useMapInteractionStore.getState();
      const feature2: SelectedFeature = {
        layerName: "geo_restaurants",
        featureId: 2,
        geometry: null,
        properties: null,
      };

      act(() => {
        store.selectFeature(mockFeature);
        store.selectFeature(feature2); // Should replace
      });

      const state = useMapInteractionStore.getState();
      expect(state.selectedFeatures).toHaveLength(1);
      expect(state.selectedFeatures[0].featureId).toBe(2);
    });

    it("should add to selection when addToSelection is true", () => {
      const store = useMapInteractionStore.getState();
      const feature2: SelectedFeature = {
        layerName: "geo_restaurants",
        featureId: 2,
        geometry: null,
        properties: null,
      };

      act(() => {
        store.selectFeature(mockFeature);
        store.selectFeature(feature2, true); // Add to selection
      });

      const state = useMapInteractionStore.getState();
      expect(state.selectedFeatures).toHaveLength(2);
    });

    it("should deselect a specific feature", () => {
      const store = useMapInteractionStore.getState();
      const feature2: SelectedFeature = {
        layerName: "geo_restaurants",
        featureId: 2,
        geometry: null,
        properties: null,
      };

      act(() => {
        store.selectFeature(mockFeature);
        store.selectFeature(feature2, true);
        store.deselectFeature(1);
      });

      const state = useMapInteractionStore.getState();
      expect(state.selectedFeatures).toHaveLength(1);
      expect(state.selectedFeatures[0].featureId).toBe(2);
    });

    it("should clear all selections", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.selectFeature(mockFeature);
        store.clearSelection();
      });

      const state = useMapInteractionStore.getState();
      expect(state.selectedFeatures).toEqual([]);
    });
  });

  describe("buffer", () => {
    it("should set buffer distance", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.setBufferMeters(500);
      });

      const state = useMapInteractionStore.getState();
      expect(state.bufferMeters).toBe(500);
    });

    it("should clear buffer distance", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.setBufferMeters(500);
        store.setBufferMeters(null);
      });

      const state = useMapInteractionStore.getState();
      expect(state.bufferMeters).toBeNull();
    });
  });

  describe("spatial context", () => {
    it("should return null when no context exists", () => {
      const state = useMapInteractionStore.getState();
      expect(state.getSpatialContext()).toBeNull();
    });

    it("should return context with drawn geometry", () => {
      const store = useMapInteractionStore.getState();
      const geometry: DrawnGeometry = {
        type: "Polygon",
        coordinates: [[[0, 0], [1, 0], [1, 1], [0, 0]]],
      };

      act(() => {
        store.completeDrawing(geometry);
      });

      const context = useMapInteractionStore.getState().getSpatialContext();
      expect(context).not.toBeNull();
      expect(context?.drawn_geometry).toBeDefined();
      expect(context?.drawn_geometry?.type).toBe("Polygon");
    });

    it("should return context with selected features", () => {
      const store = useMapInteractionStore.getState();
      const feature: SelectedFeature = {
        layerName: "geo_parks",
        featureId: 1,
        geometry: { type: "Point", coordinates: [-73.97, 40.77] },
        properties: { name: "Test" },
      };

      act(() => {
        store.selectFeature(feature);
      });

      const context = useMapInteractionStore.getState().getSpatialContext();
      expect(context).not.toBeNull();
      expect(context?.selected_features).toHaveLength(1);
      expect(context?.selected_features?.[0].layer_name).toBe("geo_parks");
    });

    it("should include buffer in context when set", () => {
      const store = useMapInteractionStore.getState();
      const feature: SelectedFeature = {
        layerName: "geo_parks",
        featureId: 1,
        geometry: null,
        properties: null,
      };

      act(() => {
        store.selectFeature(feature);
        store.setBufferMeters(1000);
      });

      const context = useMapInteractionStore.getState().getSpatialContext();
      expect(context?.buffer_meters).toBe(1000);
    });

    it("should not include buffer when set to 0", () => {
      const store = useMapInteractionStore.getState();
      const feature: SelectedFeature = {
        layerName: "geo_parks",
        featureId: 1,
        geometry: null,
        properties: null,
      };

      act(() => {
        store.selectFeature(feature);
        store.setBufferMeters(0);
      });

      const context = useMapInteractionStore.getState().getSpatialContext();
      expect(context?.buffer_meters).toBeUndefined();
    });

    it("should include circle geometry with radius in context", () => {
      const store = useMapInteractionStore.getState();
      const circleGeometry: DrawnGeometry = {
        type: "Circle",
        coordinates: [[-73.97, 40.77]],
        radiusMeters: 1000,
        center: [-73.97, 40.77],
      };

      act(() => {
        store.completeDrawing(circleGeometry);
      });

      const context = useMapInteractionStore.getState().getSpatialContext();
      expect(context?.drawn_geometry?.type).toBe("Circle");
      expect(context?.drawn_geometry?.radius_meters).toBe(1000);
      expect(context?.drawn_geometry?.center).toEqual([-73.97, 40.77]);
    });
  });

  describe("hasSpatialContext", () => {
    it("should return false when no context exists", () => {
      const state = useMapInteractionStore.getState();
      expect(state.hasSpatialContext()).toBe(false);
    });

    it("should return true when geometry is drawn", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.completeDrawing({
          type: "Polygon",
          coordinates: [[[0, 0], [1, 0], [1, 1], [0, 0]]],
        });
      });

      expect(useMapInteractionStore.getState().hasSpatialContext()).toBe(true);
    });

    it("should return true when features are selected", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.selectFeature({
          layerName: "geo_parks",
          featureId: 1,
          geometry: null,
          properties: null,
        });
      });

      expect(useMapInteractionStore.getState().hasSpatialContext()).toBe(true);
    });
  });

  describe("clearAll", () => {
    it("should reset all state to initial values", () => {
      const store = useMapInteractionStore.getState();

      // Set various state
      act(() => {
        store.startDrawing("polygon");
        store.completeDrawing({
          type: "Polygon",
          coordinates: [[[0, 0], [1, 0], [1, 1], [0, 0]]],
        });
        store.selectFeature({
          layerName: "geo_parks",
          featureId: 1,
          geometry: null,
          properties: null,
        });
        store.setBufferMeters(1000);
      });

      // Clear all
      act(() => {
        store.clearAll();
      });

      const state = useMapInteractionStore.getState();
      expect(state.interactionMode).toBe("pan");
      expect(state.drawingMode).toBe("none");
      expect(state.drawnGeometry).toBeNull();
      expect(state.isDrawing).toBe(false);
      expect(state.selectedFeatures).toEqual([]);
      expect(state.bufferMeters).toBeNull();
    });
  });
});
