/**
 * Tests for analyticsStore - manages state for the catchment analytics panel.
 *
 * Tests:
 * - Initial state
 * - Panel open/close
 * - Location management
 * - Catchment polygon state
 * - Analysis loading state
 */

import { act } from "@testing-library/react";
import { useAnalyticsStore } from "../analyticsStore";
import type { AnalyticsLocation } from "../analyticsStore";
import type { Polygon, MultiPolygon } from "geojson";

describe("analyticsStore", () => {
  // Reset store before each test
  beforeEach(() => {
    useAnalyticsStore.setState({
      isPanelOpen: false,
      selectedLocation: null,
      catchmentPolygon: null,
      isAnalyzing: false,
    });
  });

  describe("initial state", () => {
    it("should have isPanelOpen set to false", () => {
      const state = useAnalyticsStore.getState();
      expect(state.isPanelOpen).toBe(false);
    });

    it("should have selectedLocation set to null", () => {
      const state = useAnalyticsStore.getState();
      expect(state.selectedLocation).toBeNull();
    });

    it("should have catchmentPolygon set to null", () => {
      const state = useAnalyticsStore.getState();
      expect(state.catchmentPolygon).toBeNull();
    });

    it("should have isAnalyzing set to false", () => {
      const state = useAnalyticsStore.getState();
      expect(state.isAnalyzing).toBe(false);
    });

    it("should have all initial state properties correctly set", () => {
      const state = useAnalyticsStore.getState();
      expect(state).toMatchObject({
        isPanelOpen: false,
        selectedLocation: null,
        catchmentPolygon: null,
        isAnalyzing: false,
      });
    });
  });

  describe("openPanel", () => {
    it("should open panel and set location", () => {
      const store = useAnalyticsStore.getState();
      const location: AnalyticsLocation = { lat: 40.7128, lng: -74.006 };

      act(() => {
        store.openPanel(location);
      });

      const state = useAnalyticsStore.getState();
      expect(state.isPanelOpen).toBe(true);
      expect(state.selectedLocation).toEqual(location);
    });

    it("should open panel with specific coordinates", () => {
      const store = useAnalyticsStore.getState();
      const location: AnalyticsLocation = { lat: 37.7749, lng: -122.4194 };

      act(() => {
        store.openPanel(location);
      });

      const state = useAnalyticsStore.getState();
      expect(state.selectedLocation?.lat).toBe(37.7749);
      expect(state.selectedLocation?.lng).toBe(-122.4194);
    });

    it("should replace previous location when opening panel again", () => {
      const store = useAnalyticsStore.getState();
      const location1: AnalyticsLocation = { lat: 40.7128, lng: -74.006 };
      const location2: AnalyticsLocation = { lat: 34.0522, lng: -118.2437 };

      act(() => {
        store.openPanel(location1);
        store.openPanel(location2);
      });

      const state = useAnalyticsStore.getState();
      expect(state.selectedLocation).toEqual(location2);
      expect(state.isPanelOpen).toBe(true);
    });

    it("should not affect catchmentPolygon or isAnalyzing when opening panel", () => {
      const store = useAnalyticsStore.getState();
      const polygon: Polygon = {
        type: "Polygon",
        coordinates: [
          [
            [-74.0, 40.7],
            [-74.0, 40.8],
            [-73.9, 40.8],
            [-73.9, 40.7],
            [-74.0, 40.7],
          ],
        ],
      };

      act(() => {
        useAnalyticsStore.setState({
          catchmentPolygon: polygon,
          isAnalyzing: true,
        });
        store.openPanel({ lat: 40.7128, lng: -74.006 });
      });

      const state = useAnalyticsStore.getState();
      expect(state.catchmentPolygon).toEqual(polygon);
      expect(state.isAnalyzing).toBe(true);
    });
  });

  describe("closePanel", () => {
    it("should close panel and reset all state", () => {
      const store = useAnalyticsStore.getState();
      const location: AnalyticsLocation = { lat: 40.7128, lng: -74.006 };
      const polygon: Polygon = {
        type: "Polygon",
        coordinates: [
          [
            [-74.0, 40.7],
            [-74.0, 40.8],
            [-73.9, 40.8],
            [-73.9, 40.7],
            [-74.0, 40.7],
          ],
        ],
      };

      act(() => {
        store.openPanel(location);
        store.setCatchmentPolygon(polygon);
        store.setAnalyzing(true);
        store.closePanel();
      });

      const state = useAnalyticsStore.getState();
      expect(state.isPanelOpen).toBe(false);
      expect(state.selectedLocation).toBeNull();
      expect(state.catchmentPolygon).toBeNull();
      expect(state.isAnalyzing).toBe(false);
    });

    it("should reset isPanelOpen to false", () => {
      const store = useAnalyticsStore.getState();

      act(() => {
        store.openPanel({ lat: 40.7128, lng: -74.006 });
        store.closePanel();
      });

      const state = useAnalyticsStore.getState();
      expect(state.isPanelOpen).toBe(false);
    });

    it("should clear selectedLocation on close", () => {
      const store = useAnalyticsStore.getState();

      act(() => {
        store.openPanel({ lat: 40.7128, lng: -74.006 });
        store.closePanel();
      });

      const state = useAnalyticsStore.getState();
      expect(state.selectedLocation).toBeNull();
    });

    it("should clear catchmentPolygon on close", () => {
      const store = useAnalyticsStore.getState();
      const polygon: Polygon = {
        type: "Polygon",
        coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
      };

      act(() => {
        store.setCatchmentPolygon(polygon);
        store.closePanel();
      });

      const state = useAnalyticsStore.getState();
      expect(state.catchmentPolygon).toBeNull();
    });

    it("should reset isAnalyzing on close", () => {
      const store = useAnalyticsStore.getState();

      act(() => {
        store.setAnalyzing(true);
        store.closePanel();
      });

      const state = useAnalyticsStore.getState();
      expect(state.isAnalyzing).toBe(false);
    });
  });

  describe("clearLocation", () => {
    it("should clear location but not change panel state", () => {
      const store = useAnalyticsStore.getState();
      const location: AnalyticsLocation = { lat: 40.7128, lng: -74.006 };

      act(() => {
        store.openPanel(location);
        store.clearLocation();
      });

      const state = useAnalyticsStore.getState();
      expect(state.selectedLocation).toBeNull();
      expect(state.isPanelOpen).toBe(true); // Panel should remain open
    });

    it("should clear catchmentPolygon when clearing location", () => {
      const store = useAnalyticsStore.getState();
      const polygon: Polygon = {
        type: "Polygon",
        coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
      };

      act(() => {
        store.setCatchmentPolygon(polygon);
        store.clearLocation();
      });

      const state = useAnalyticsStore.getState();
      expect(state.catchmentPolygon).toBeNull();
    });

    it("should reset isAnalyzing when clearing location", () => {
      const store = useAnalyticsStore.getState();

      act(() => {
        store.setAnalyzing(true);
        store.clearLocation();
      });

      const state = useAnalyticsStore.getState();
      expect(state.isAnalyzing).toBe(false);
    });

    it("should not affect isPanelOpen state", () => {
      const store = useAnalyticsStore.getState();

      act(() => {
        useAnalyticsStore.setState({ isPanelOpen: true });
        store.clearLocation();
      });

      const state = useAnalyticsStore.getState();
      expect(state.isPanelOpen).toBe(true);
    });
  });

  describe("setCatchmentPolygon", () => {
    it("should set a Polygon catchment", () => {
      const store = useAnalyticsStore.getState();
      const polygon: Polygon = {
        type: "Polygon",
        coordinates: [
          [
            [-74.0, 40.7],
            [-74.0, 40.8],
            [-73.9, 40.8],
            [-73.9, 40.7],
            [-74.0, 40.7],
          ],
        ],
      };

      act(() => {
        store.setCatchmentPolygon(polygon);
      });

      const state = useAnalyticsStore.getState();
      expect(state.catchmentPolygon).toEqual(polygon);
      expect(state.catchmentPolygon?.type).toBe("Polygon");
    });

    it("should set a MultiPolygon catchment", () => {
      const store = useAnalyticsStore.getState();
      const multiPolygon: MultiPolygon = {
        type: "MultiPolygon",
        coordinates: [
          [
            [
              [-74.0, 40.7],
              [-74.0, 40.8],
              [-73.9, 40.8],
              [-73.9, 40.7],
              [-74.0, 40.7],
            ],
          ],
          [
            [
              [-73.5, 40.5],
              [-73.5, 40.6],
              [-73.4, 40.6],
              [-73.4, 40.5],
              [-73.5, 40.5],
            ],
          ],
        ],
      };

      act(() => {
        store.setCatchmentPolygon(multiPolygon);
      });

      const state = useAnalyticsStore.getState();
      expect(state.catchmentPolygon).toEqual(multiPolygon);
      expect(state.catchmentPolygon?.type).toBe("MultiPolygon");
    });

    it("should set catchment to null", () => {
      const store = useAnalyticsStore.getState();
      const polygon: Polygon = {
        type: "Polygon",
        coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
      };

      act(() => {
        store.setCatchmentPolygon(polygon);
        store.setCatchmentPolygon(null);
      });

      const state = useAnalyticsStore.getState();
      expect(state.catchmentPolygon).toBeNull();
    });

    it("should replace previous polygon when setting new one", () => {
      const store = useAnalyticsStore.getState();
      const polygon1: Polygon = {
        type: "Polygon",
        coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
      };
      const polygon2: Polygon = {
        type: "Polygon",
        coordinates: [[[2, 2], [3, 2], [3, 3], [2, 3], [2, 2]]],
      };

      act(() => {
        store.setCatchmentPolygon(polygon1);
        store.setCatchmentPolygon(polygon2);
      });

      const state = useAnalyticsStore.getState();
      expect(state.catchmentPolygon).toEqual(polygon2);
    });

    it("should not affect other state properties", () => {
      const store = useAnalyticsStore.getState();
      const location: AnalyticsLocation = { lat: 40.7128, lng: -74.006 };
      const polygon: Polygon = {
        type: "Polygon",
        coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
      };

      act(() => {
        store.openPanel(location);
        store.setAnalyzing(true);
        store.setCatchmentPolygon(polygon);
      });

      const state = useAnalyticsStore.getState();
      expect(state.isPanelOpen).toBe(true);
      expect(state.selectedLocation).toEqual(location);
      expect(state.isAnalyzing).toBe(true);
    });
  });

  describe("clearCatchmentPolygon", () => {
    it("should clear catchment polygon", () => {
      const store = useAnalyticsStore.getState();
      const polygon: Polygon = {
        type: "Polygon",
        coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
      };

      act(() => {
        store.setCatchmentPolygon(polygon);
        store.clearCatchmentPolygon();
      });

      const state = useAnalyticsStore.getState();
      expect(state.catchmentPolygon).toBeNull();
    });

    it("should not affect other state when clearing polygon", () => {
      const store = useAnalyticsStore.getState();
      const location: AnalyticsLocation = { lat: 40.7128, lng: -74.006 };

      act(() => {
        store.openPanel(location);
        store.setAnalyzing(true);
        store.clearCatchmentPolygon();
      });

      const state = useAnalyticsStore.getState();
      expect(state.isPanelOpen).toBe(true);
      expect(state.selectedLocation).toEqual(location);
      expect(state.isAnalyzing).toBe(true);
    });

    it("should be safe to call when polygon is already null", () => {
      const store = useAnalyticsStore.getState();

      act(() => {
        store.clearCatchmentPolygon();
      });

      const state = useAnalyticsStore.getState();
      expect(state.catchmentPolygon).toBeNull();
    });
  });

  describe("setAnalyzing", () => {
    it("should set isAnalyzing to true", () => {
      const store = useAnalyticsStore.getState();

      act(() => {
        store.setAnalyzing(true);
      });

      const state = useAnalyticsStore.getState();
      expect(state.isAnalyzing).toBe(true);
    });

    it("should set isAnalyzing to false", () => {
      const store = useAnalyticsStore.getState();

      act(() => {
        store.setAnalyzing(true);
        store.setAnalyzing(false);
      });

      const state = useAnalyticsStore.getState();
      expect(state.isAnalyzing).toBe(false);
    });

    it("should toggle isAnalyzing state", () => {
      const store = useAnalyticsStore.getState();

      act(() => {
        store.setAnalyzing(true);
      });
      expect(useAnalyticsStore.getState().isAnalyzing).toBe(true);

      act(() => {
        store.setAnalyzing(false);
      });
      expect(useAnalyticsStore.getState().isAnalyzing).toBe(false);

      act(() => {
        store.setAnalyzing(true);
      });
      expect(useAnalyticsStore.getState().isAnalyzing).toBe(true);
    });

    it("should not affect other state properties", () => {
      const store = useAnalyticsStore.getState();
      const location: AnalyticsLocation = { lat: 40.7128, lng: -74.006 };
      const polygon: Polygon = {
        type: "Polygon",
        coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
      };

      act(() => {
        store.openPanel(location);
        store.setCatchmentPolygon(polygon);
        store.setAnalyzing(true);
      });

      const state = useAnalyticsStore.getState();
      expect(state.isPanelOpen).toBe(true);
      expect(state.selectedLocation).toEqual(location);
      expect(state.catchmentPolygon).toEqual(polygon);
      expect(state.isAnalyzing).toBe(true);
    });
  });

  describe("complex interaction scenarios", () => {
    it("should handle complete workflow: open, analyze, display result, close", () => {
      const store = useAnalyticsStore.getState();
      const location: AnalyticsLocation = { lat: 40.7128, lng: -74.006 };
      const polygon: Polygon = {
        type: "Polygon",
        coordinates: [
          [
            [-74.0, 40.7],
            [-74.0, 40.8],
            [-73.9, 40.8],
            [-73.9, 40.7],
            [-74.0, 40.7],
          ],
        ],
      };

      // Open panel with location
      act(() => {
        store.openPanel(location);
      });
      expect(useAnalyticsStore.getState().isPanelOpen).toBe(true);
      expect(useAnalyticsStore.getState().selectedLocation).toEqual(location);

      // Start analysis
      act(() => {
        store.setAnalyzing(true);
      });
      expect(useAnalyticsStore.getState().isAnalyzing).toBe(true);

      // Complete analysis and show catchment
      act(() => {
        store.setCatchmentPolygon(polygon);
        store.setAnalyzing(false);
      });
      expect(useAnalyticsStore.getState().catchmentPolygon).toEqual(polygon);
      expect(useAnalyticsStore.getState().isAnalyzing).toBe(false);

      // Close panel
      act(() => {
        store.closePanel();
      });
      const finalState = useAnalyticsStore.getState();
      expect(finalState.isPanelOpen).toBe(false);
      expect(finalState.selectedLocation).toBeNull();
      expect(finalState.catchmentPolygon).toBeNull();
      expect(finalState.isAnalyzing).toBe(false);
    });

    it("should handle changing location while panel is open", () => {
      const store = useAnalyticsStore.getState();
      const location1: AnalyticsLocation = { lat: 40.7128, lng: -74.006 };
      const location2: AnalyticsLocation = { lat: 34.0522, lng: -118.2437 };

      act(() => {
        store.openPanel(location1);
        store.openPanel(location2);
      });

      const state = useAnalyticsStore.getState();
      expect(state.selectedLocation).toEqual(location2);
      expect(state.isPanelOpen).toBe(true);
    });

    it("should handle clearing location and then setting new polygon", () => {
      const store = useAnalyticsStore.getState();
      const location: AnalyticsLocation = { lat: 40.7128, lng: -74.006 };
      const polygon: Polygon = {
        type: "Polygon",
        coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
      };

      act(() => {
        store.openPanel(location);
        store.clearLocation();
        store.setCatchmentPolygon(polygon);
      });

      const state = useAnalyticsStore.getState();
      expect(state.selectedLocation).toBeNull();
      expect(state.catchmentPolygon).toEqual(polygon);
      expect(state.isPanelOpen).toBe(true);
    });

    it("should handle multiple polygon updates during analysis", () => {
      const store = useAnalyticsStore.getState();
      const polygon1: Polygon = {
        type: "Polygon",
        coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
      };
      const polygon2: Polygon = {
        type: "Polygon",
        coordinates: [[[2, 2], [3, 2], [3, 3], [2, 3], [2, 2]]],
      };

      act(() => {
        store.setAnalyzing(true);
        store.setCatchmentPolygon(polygon1);
        store.setCatchmentPolygon(polygon2);
      });

      const state = useAnalyticsStore.getState();
      expect(state.catchmentPolygon).toEqual(polygon2);
      expect(state.isAnalyzing).toBe(true);
    });
  });

  describe("edge cases", () => {
    it("should handle opening panel with zero coordinates", () => {
      const store = useAnalyticsStore.getState();
      const location: AnalyticsLocation = { lat: 0, lng: 0 };

      act(() => {
        store.openPanel(location);
      });

      const state = useAnalyticsStore.getState();
      expect(state.selectedLocation).toEqual(location);
    });

    it("should handle opening panel with negative coordinates", () => {
      const store = useAnalyticsStore.getState();
      const location: AnalyticsLocation = { lat: -33.8688, lng: -151.2093 };

      act(() => {
        store.openPanel(location);
      });

      const state = useAnalyticsStore.getState();
      expect(state.selectedLocation).toEqual(location);
    });

    it("should handle closing panel when already closed", () => {
      const store = useAnalyticsStore.getState();

      act(() => {
        store.closePanel();
        store.closePanel();
      });

      const state = useAnalyticsStore.getState();
      expect(state.isPanelOpen).toBe(false);
    });

    it("should handle clearing location when already null", () => {
      const store = useAnalyticsStore.getState();

      act(() => {
        store.clearLocation();
      });

      const state = useAnalyticsStore.getState();
      expect(state.selectedLocation).toBeNull();
    });

    it("should handle setting analyzing to same value multiple times", () => {
      const store = useAnalyticsStore.getState();

      act(() => {
        store.setAnalyzing(true);
        store.setAnalyzing(true);
        store.setAnalyzing(true);
      });

      const state = useAnalyticsStore.getState();
      expect(state.isAnalyzing).toBe(true);
    });
  });
});
