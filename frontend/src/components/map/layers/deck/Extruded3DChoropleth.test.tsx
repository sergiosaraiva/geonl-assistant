/**
 * Tests for Extruded3DChoropleth utility functions
 */

import "@testing-library/jest-dom";
import type { Feature, FeatureCollection } from "geojson";
import {
  createExtruded3DChoropleth,
  hexToRgba,
  CHOROPLETH_3D_PRESETS,
} from "./Extruded3DChoropleth";

// Mock GeoJsonLayer class
class MockGeoJsonLayer {
  config: Record<string, unknown>;

  constructor(config: Record<string, unknown>) {
    this.config = config;
  }
}

// Mock color scale utilities
jest.mock("../../utils/colorScales", () => ({
  calculateBreaks: jest.fn((values: number[], numClasses: number) => {
    // Simple mock: return evenly spaced breaks
    if (values.length === 0) return [0, 1];
    const min = Math.min(...values);
    const max = Math.max(...values);
    const step = (max - min) / numClasses;
    return Array.from({ length: numClasses + 1 }, (_, i) => min + i * step);
  }),
  extractNumericValues: jest.fn((data: FeatureCollection | null, attribute: string) => {
    if (!data?.features) return [];
    return data.features
      .map((f: Feature) => f.properties?.[attribute])
      .filter((v: unknown) => typeof v === "number");
  }),
  generateLegendItems: jest.fn((breaks: number[], colorScale: string[]) => {
    return breaks.slice(0, -1).map((b: number, i: number) => ({
      color: colorScale[i] || "#000000",
      label: `${b.toFixed(1)} - ${breaks[i + 1].toFixed(1)}`,
      value: b,
    }));
  }),
  formatLegendValue: jest.fn((value: number) => value.toFixed(2)),
  SEQUENTIAL_PALETTES: {
    viridis: ["#440154", "#31688e", "#35b779", "#fde724"],
    blues: ["#f7fbff", "#6baed6", "#2171b5", "#08306b"],
    greens: ["#f7fcf5", "#74c476", "#238b45", "#00441b"],
    ylOrRd: ["#ffffb2", "#fecc5c", "#fd8d3c", "#e31a1c"],
    plasma: ["#0d0887", "#7e03a8", "#cc4778", "#f0f921"],
  },
}));

describe("Extruded3DChoropleth", () => {
  describe("hexToRgba", () => {
    it("should convert hex color to RGBA with default alpha", () => {
      const result = hexToRgba("#ff0000");
      expect(result).toEqual([255, 0, 0, 255]);
    });

    it("should convert hex color to RGBA with custom alpha", () => {
      const result = hexToRgba("#00ff00", 128);
      expect(result).toEqual([0, 255, 0, 128]);
    });

    it("should handle hex colors without # prefix", () => {
      const result = hexToRgba("0000ff", 200);
      expect(result).toEqual([0, 0, 255, 200]);
    });

    it("should handle white color", () => {
      const result = hexToRgba("#ffffff");
      expect(result).toEqual([255, 255, 255, 255]);
    });

    it("should handle black color", () => {
      const result = hexToRgba("#000000");
      expect(result).toEqual([0, 0, 0, 255]);
    });

    it("should handle lowercase hex values", () => {
      const result = hexToRgba("#abc123");
      expect(result).toEqual([171, 193, 35, 255]);
    });

    it("should handle uppercase hex values", () => {
      const result = hexToRgba("#ABC123");
      expect(result).toEqual([171, 193, 35, 255]);
    });
  });

  describe("createExtruded3DChoropleth", () => {
    const mockData: FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          geometry: { type: "Polygon", coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]] },
          properties: { height: 100, population: 5000 },
        },
        {
          type: "Feature",
          geometry: { type: "Polygon", coordinates: [[[2, 2], [3, 2], [3, 3], [2, 3], [2, 2]]] },
          properties: { height: 200, population: 10000 },
        },
        {
          type: "Feature",
          geometry: { type: "Polygon", coordinates: [[[4, 4], [5, 4], [5, 5], [4, 5], [4, 4]]] },
          properties: { height: 150, population: 7500 },
        },
      ],
    };

    it("should create layer with choropleth configuration", () => {
      const result = createExtruded3DChoropleth({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-choropleth",
          data: mockData,
          heightAttribute: "height",
          colorAttribute: "population",
        },
      });

      expect(result.layer).toBeInstanceOf(MockGeoJsonLayer);
      expect(result.layer.config.id).toBe("test-choropleth");
      expect(result.legendItems).toBeDefined();
      expect(result.colorBreaks).toBeDefined();
      expect(result.heightStats).toBeDefined();
    });

    it("should calculate height statistics", () => {
      const result = createExtruded3DChoropleth({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-choropleth",
          data: mockData,
          heightAttribute: "height",
          colorAttribute: "population",
        },
      });

      expect(result.heightStats).toEqual({
        max: 200,
        scale: 1,
      });
    });

    it("should apply heightScale to elevation", () => {
      const result = createExtruded3DChoropleth({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-choropleth",
          data: mockData,
          heightAttribute: "height",
          colorAttribute: "population",
          heightScale: 2,
        },
      });

      expect(result.heightStats.scale).toBe(2);
      const feature = mockData.features[0] as Feature;
      const elevation = result.layer.config.getElevation(feature);
      expect(elevation).toBe(200); // 100 * 2
    });

    it("should return 0 elevation for missing height attribute", () => {
      const result = createExtruded3DChoropleth({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-choropleth",
          data: mockData,
          heightAttribute: "missingAttribute",
          colorAttribute: "population",
        },
      });

      const feature = mockData.features[0] as Feature;
      const elevation = result.layer.config.getElevation(feature);
      expect(elevation).toBe(0);
    });

    it("should return 0 elevation for null values", () => {
      const featureWithNull: Feature = {
        type: "Feature",
        geometry: { type: "Polygon", coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]] },
        properties: { height: null, population: 5000 },
      };

      const result = createExtruded3DChoropleth({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-choropleth",
          data: mockData,
          heightAttribute: "height",
          colorAttribute: "population",
        },
      });

      const elevation = result.layer.config.getElevation(featureWithNull);
      expect(elevation).toBe(0);
    });

    it("should return gray color for missing color attribute", () => {
      const featureWithoutColor: Feature = {
        type: "Feature",
        geometry: { type: "Polygon", coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]] },
        properties: { height: 100 },
      };

      const result = createExtruded3DChoropleth({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-choropleth",
          data: mockData,
          heightAttribute: "height",
          colorAttribute: "population",
        },
      });

      const color = result.layer.config.getFillColor(featureWithoutColor);
      expect(color).toEqual([128, 128, 128, 200]); // Gray for missing values
    });

    it("should return gray color for null color values", () => {
      const featureWithNull: Feature = {
        type: "Feature",
        geometry: { type: "Polygon", coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]] },
        properties: { height: 100, population: null },
      };

      const result = createExtruded3DChoropleth({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-choropleth",
          data: mockData,
          heightAttribute: "height",
          colorAttribute: "population",
        },
      });

      const color = result.layer.config.getFillColor(featureWithNull);
      expect(color).toEqual([128, 128, 128, 200]);
    });

    it("should apply wireframe mode", () => {
      const result = createExtruded3DChoropleth({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-choropleth",
          data: mockData,
          heightAttribute: "height",
          colorAttribute: "population",
          wireframe: true,
        },
      });

      expect(result.layer.config.wireframe).toBe(true);
    });

    it("should handle click events", () => {
      const onFeatureClick = jest.fn();
      const onClick = jest.fn();

      const result = createExtruded3DChoropleth({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-choropleth",
          data: mockData,
          heightAttribute: "height",
          colorAttribute: "population",
          onFeatureClick,
          onClick,
        },
      });

      const mockInfo = { object: mockData.features[0] };
      result.layer.config.onClick(mockInfo);

      expect(onFeatureClick).toHaveBeenCalledWith(mockData.features[0]);
      expect(onClick).toHaveBeenCalledWith(mockInfo);
    });

    it("should handle click without object", () => {
      const onFeatureClick = jest.fn();

      const result = createExtruded3DChoropleth({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-choropleth",
          data: mockData,
          heightAttribute: "height",
          colorAttribute: "population",
          onFeatureClick,
        },
      });

      const mockInfo = { object: undefined };
      result.layer.config.onClick(mockInfo);

      expect(onFeatureClick).not.toHaveBeenCalled();
    });

    it("should apply custom opacity", () => {
      const result = createExtruded3DChoropleth({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-choropleth",
          data: mockData,
          heightAttribute: "height",
          colorAttribute: "population",
          opacity: 0.5,
        },
      });

      expect(result.layer.config.opacity).toBe(0.5);
    });

    it("should set visibility correctly", () => {
      const result = createExtruded3DChoropleth({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-choropleth",
          data: mockData,
          heightAttribute: "height",
          colorAttribute: "population",
          visible: false,
        },
      });

      expect(result.layer.config.visible).toBe(false);
    });

    it("should enable picking and auto-highlight by default", () => {
      const result = createExtruded3DChoropleth({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-choropleth",
          data: mockData,
          heightAttribute: "height",
          colorAttribute: "population",
        },
      });

      expect(result.layer.config.pickable).toBe(true);
      expect(result.layer.config.autoHighlight).toBe(true);
    });

    it("should apply material settings for 3D lighting", () => {
      const result = createExtruded3DChoropleth({
        GeoJsonLayerClass: MockGeoJsonLayer,
        props: {
          id: "test-choropleth",
          data: mockData,
          heightAttribute: "height",
          colorAttribute: "population",
        },
      });

      expect(result.layer.config.material).toBeDefined();
      expect(result.layer.config.material).toHaveProperty("ambient");
      expect(result.layer.config.material).toHaveProperty("diffuse");
      expect(result.layer.config.material).toHaveProperty("shininess");
      expect(result.layer.config.material).toHaveProperty("specularColor");
    });
  });

  describe("CHOROPLETH_3D_PRESETS", () => {
    it("should have all expected presets", () => {
      expect(CHOROPLETH_3D_PRESETS).toHaveProperty("population");
      expect(CHOROPLETH_3D_PRESETS).toHaveProperty("economic");
      expect(CHOROPLETH_3D_PRESETS).toHaveProperty("environmental");
      expect(CHOROPLETH_3D_PRESETS).toHaveProperty("accessible");
      expect(CHOROPLETH_3D_PRESETS).toHaveProperty("heat");
    });

    it("should have colorScale and description for each preset", () => {
      Object.values(CHOROPLETH_3D_PRESETS).forEach((preset) => {
        expect(preset).toHaveProperty("colorScale");
        expect(preset).toHaveProperty("description");
        expect(Array.isArray(preset.colorScale)).toBe(true);
        expect(typeof preset.description).toBe("string");
      });
    });

    it("should have valid color scales", () => {
      Object.values(CHOROPLETH_3D_PRESETS).forEach((preset) => {
        expect(preset.colorScale.length).toBeGreaterThan(0);
      });
    });
  });
});
