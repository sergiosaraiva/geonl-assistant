/**
 * Tests for SelectionLayer component.
 */
import { renderHook, act } from "@testing-library/react";
import { useMapInteractionStore } from "@/stores/mapInteractionStore";

// Mock Leaflet and react-leaflet
jest.mock("react-leaflet", () => ({
  useMap: () => ({
    addLayer: jest.fn(),
    removeLayer: jest.fn(),
  }),
}));

jest.mock("leaflet", () => ({
  FeatureGroup: jest.fn().mockImplementation(() => ({
    addLayer: jest.fn(),
    clearLayers: jest.fn(),
  })),
  geoJSON: jest.fn().mockReturnValue({
    setStyle: jest.fn(),
  }),
  circleMarker: jest.fn().mockReturnValue({
    setStyle: jest.fn(),
  }),
  circle: jest.fn().mockReturnValue({}),
  latLng: jest.fn().mockImplementation((lat, lng) => ({ lat, lng })),
}));

describe("SelectionLayer", () => {
  beforeEach(() => {
    useMapInteractionStore.getState().clearAll();
  });

  describe("store integration", () => {
    it("should handle empty selected features", () => {
      const state = useMapInteractionStore.getState();
      expect(state.selectedFeatures).toEqual([]);
    });

    it("should track selected features", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.selectFeature({
          layerName: "geo_parks",
          featureId: 1,
          geometry: { type: "Point", coordinates: [-73.97, 40.77] },
          properties: { name: "Central Park" },
        });
      });

      expect(useMapInteractionStore.getState().selectedFeatures).toHaveLength(1);
    });

    it("should handle buffer distance changes", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.selectFeature({
          layerName: "geo_parks",
          featureId: 1,
          geometry: null,
          properties: null,
        });
        store.setBufferMeters(1000);
      });

      expect(useMapInteractionStore.getState().bufferMeters).toBe(1000);
    });

    it("should clear buffer when set to null", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.setBufferMeters(500);
        store.setBufferMeters(null);
      });

      expect(useMapInteractionStore.getState().bufferMeters).toBeNull();
    });
  });

  describe("geometry handling", () => {
    it("should handle Point geometry in selected feature", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.selectFeature({
          layerName: "geo_restaurants",
          featureId: 42,
          geometry: { type: "Point", coordinates: [-73.98, 40.76] },
          properties: { name: "Restaurant" },
        });
      });

      const state = useMapInteractionStore.getState();
      expect(state.selectedFeatures[0].geometry?.type).toBe("Point");
    });

    it("should handle Polygon geometry in selected feature", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.selectFeature({
          layerName: "geo_districts",
          featureId: 5,
          geometry: {
            type: "Polygon",
            coordinates: [[[-73.97, 40.77], [-73.98, 40.77], [-73.98, 40.76], [-73.97, 40.77]]],
          },
          properties: null,
        });
      });

      const state = useMapInteractionStore.getState();
      expect(state.selectedFeatures[0].geometry?.type).toBe("Polygon");
    });

    it("should handle null geometry gracefully", () => {
      const store = useMapInteractionStore.getState();

      act(() => {
        store.selectFeature({
          layerName: "geo_parks",
          featureId: 1,
          geometry: null,
          properties: null,
        });
      });

      const state = useMapInteractionStore.getState();
      expect(state.selectedFeatures[0].geometry).toBeNull();
    });
  });
});
