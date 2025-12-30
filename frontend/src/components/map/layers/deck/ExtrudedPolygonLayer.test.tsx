/**
 * Tests for ExtrudedPolygonLayer utility functions
 */

import "@testing-library/jest-dom";
import type { Feature, FeatureCollection } from "geojson";
import {
  createExtrudedPolygonLayer,
  getLayerBasedColor,
  LAYER_COLORS,
} from "./ExtrudedPolygonLayer";

// Mock GeoJsonLayer class
class MockGeoJsonLayer {
  config: Record<string, unknown>;

  constructor(config: Record<string, unknown>) {
    this.config = config;
  }
}

describe("ExtrudedPolygonLayer", () => {
  describe("getLayerBasedColor", () => {
    it("should return park color for park features", () => {
      const feature: Feature = {
        type: "Feature",
        geometry: { type: "Point", coordinates: [0, 0] },
        properties: { layer_name: "geo_parks" },
      };

      const color = getLayerBasedColor(feature);
      expect(color).toEqual(LAYER_COLORS.park);
    });

    it("should return restaurant color for restaurant features", () => {
      const feature: Feature = {
        type: "Feature",
        geometry: { type: "Point", coordinates: [0, 0] },
        properties: { _layer: "restaurants" },
      };

      const color = getLayerBasedColor(feature);
      expect(color).toEqual(LAYER_COLORS.restaurant);
    });

    it("should return hospital color for hospital features", () => {
      const feature: Feature = {
        type: "Feature",
        geometry: { type: "Point", coordinates: [0, 0] },
        properties: { layer_name: "HOSPITAL_data" },
      };

      const color = getLayerBasedColor(feature);
      expect(color).toEqual(LAYER_COLORS.hospital);
    });

    it("should return district color for district features", () => {
      const feature: Feature = {
        type: "Feature",
        geometry: { type: "Point", coordinates: [0, 0] },
        properties: { layer_name: "geo_districts" },
      };

      const color = getLayerBasedColor(feature);
      expect(color).toEqual(LAYER_COLORS.district);
    });

    it("should return flood color for flood features", () => {
      const feature: Feature = {
        type: "Feature",
        geometry: { type: "Point", coordinates: [0, 0] },
        properties: { layer_name: "flood_zones" },
      };

      const color = getLayerBasedColor(feature);
      expect(color).toEqual(LAYER_COLORS.flood);
    });

    it("should return default color for unknown layer types", () => {
      const feature: Feature = {
        type: "Feature",
        geometry: { type: "Point", coordinates: [0, 0] },
        properties: { layer_name: "unknown_layer" },
      };

      const color = getLayerBasedColor(feature);
      expect(color).toEqual(LAYER_COLORS.default);
    });

    it("should handle features without properties", () => {
      const feature: Feature = {
        type: "Feature",
        geometry: { type: "Point", coordinates: [0, 0] },
        properties: null,
      };

      const color = getLayerBasedColor(feature);
      expect(color).toEqual(LAYER_COLORS.default);
    });

    it("should be case insensitive", () => {
      const feature: Feature = {
        type: "Feature",
        geometry: { type: "Point", coordinates: [0, 0] },
        properties: { layer_name: "PARK_data" },
      };

      const color = getLayerBasedColor(feature);
      expect(color).toEqual(LAYER_COLORS.park);
    });
  });

  describe("createExtrudedPolygonLayer", () => {
    const mockData: FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          geometry: { type: "Point", coordinates: [0, 0] },
          properties: { height: 100, layer_name: "test" },
        },
      ],
    };

    it("should create layer with default props", () => {
      const layer = createExtrudedPolygonLayer({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-layer",
          data: mockData,
        },
      });

      expect(layer).toBeInstanceOf(MockGeoJsonLayer);
      expect(layer.config.id).toBe("test-layer");
      expect(layer.config.data).toBe(mockData);
      expect(layer.config.visible).toBe(true);
      expect(layer.config.opacity).toBe(0.8);
      expect(layer.config.pickable).toBe(true);
      expect(layer.config.extruded).toBe(true);
      expect(layer.config.wireframe).toBe(false);
    });

    it("should apply custom opacity and visibility", () => {
      const layer = createExtrudedPolygonLayer({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-layer",
          data: mockData,
          visible: false,
          opacity: 0.5,
        },
      });

      expect(layer.config.visible).toBe(false);
      expect(layer.config.opacity).toBe(0.5);
    });

    it("should use heightAttribute for elevation calculation", () => {
      const layer = createExtrudedPolygonLayer({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-layer",
          data: mockData,
          heightAttribute: "height",
          heightScale: 2,
        },
      });

      const feature = mockData.features[0] as Feature;
      const elevation = layer.config.getElevation(feature);
      expect(elevation).toBe(200); // 100 * 2
    });

    it("should return 0 elevation when heightAttribute is not set", () => {
      const layer = createExtrudedPolygonLayer({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-layer",
          data: mockData,
        },
      });

      const feature = mockData.features[0] as Feature;
      const elevation = layer.config.getElevation(feature);
      expect(elevation).toBe(0);
    });

    it("should handle missing height attribute in feature", () => {
      const featureWithoutHeight: Feature = {
        type: "Feature",
        geometry: { type: "Point", coordinates: [0, 0] },
        properties: { name: "test" },
      };

      const layer = createExtrudedPolygonLayer({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-layer",
          data: mockData,
          heightAttribute: "height",
          heightScale: 2,
        },
      });

      const elevation = layer.config.getElevation(featureWithoutHeight);
      expect(elevation).toBe(0);
    });

    it("should use static fill color when provided as array", () => {
      const customColor: [number, number, number, number] = [255, 0, 0, 255];
      const layer = createExtrudedPolygonLayer({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-layer",
          data: mockData,
          fillColor: customColor,
        },
      });

      const feature = mockData.features[0] as Feature;
      const color = layer.config.getFillColor(feature);
      expect(color).toEqual(customColor);
    });

    it("should use function fill color when provided", () => {
      const colorFunction = jest.fn(() => [255, 0, 0, 255] as [number, number, number, number]);
      const layer = createExtrudedPolygonLayer({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-layer",
          data: mockData,
          fillColor: colorFunction,
        },
      });

      const feature = mockData.features[0] as Feature;
      const color = layer.config.getFillColor(feature);
      expect(color).toEqual([255, 0, 0, 255]);
      expect(colorFunction).toHaveBeenCalledWith(feature);
    });

    it("should apply wireframe mode", () => {
      const layer = createExtrudedPolygonLayer({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-layer",
          data: mockData,
          wireframe: true,
        },
      });

      expect(layer.config.wireframe).toBe(true);
    });

    it("should disable extrusion when extruded is false", () => {
      const layer = createExtrudedPolygonLayer({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-layer",
          data: mockData,
          extruded: false,
          heightAttribute: "height",
          heightScale: 10,
        },
      });

      expect(layer.config.extruded).toBe(false);
      const feature = mockData.features[0] as Feature;
      const elevation = layer.config.getElevation(feature);
      expect(elevation).toBe(0); // Should return 0 when extruded is false
    });

    it("should set up interaction handlers", () => {
      const onHover = jest.fn();
      const onClick = jest.fn();

      const layer = createExtrudedPolygonLayer({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-layer",
          data: mockData,
          onHover,
          onClick,
        },
      });

      expect(layer.config.onHover).toBe(onHover);
      expect(layer.config.onClick).toBe(onClick);
      expect(layer.config.autoHighlight).toBe(true);
    });

    it("should apply material settings when enabled", () => {
      const layer = createExtrudedPolygonLayer({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-layer",
          data: mockData,
          material: true,
        },
      });

      expect(layer.config.material).toBeTruthy();
      expect(layer.config.material).toHaveProperty("ambient");
      expect(layer.config.material).toHaveProperty("diffuse");
      expect(layer.config.material).toHaveProperty("shininess");
      expect(layer.config.material).toHaveProperty("specularColor");
    });

    it("should disable material when material is false", () => {
      const layer = createExtrudedPolygonLayer({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-layer",
          data: mockData,
          material: false,
        },
      });

      expect(layer.config.material).toBe(false);
    });
  });

  describe("LAYER_COLORS constants", () => {
    it("should have all expected layer color presets", () => {
      expect(LAYER_COLORS).toHaveProperty("park");
      expect(LAYER_COLORS).toHaveProperty("restaurant");
      expect(LAYER_COLORS).toHaveProperty("hospital");
      expect(LAYER_COLORS).toHaveProperty("district");
      expect(LAYER_COLORS).toHaveProperty("flood");
      expect(LAYER_COLORS).toHaveProperty("default");
    });

    it("should have valid RGBA values for all colors", () => {
      Object.values(LAYER_COLORS).forEach((color) => {
        expect(color).toHaveLength(4);
        color.forEach((channel) => {
          expect(channel).toBeGreaterThanOrEqual(0);
          expect(channel).toBeLessThanOrEqual(255);
        });
      });
    });
  });
});
