/**
 * Tests for 3D visualization type utilities
 */

import { describe, it, expect, beforeEach, afterEach } from "@jest/globals";
import {
  detectWebGLCapabilities,
  leafletToDeckViewState,
  deckToLeafletViewState,
  DEFAULT_VIEW_STATE_3D,
  DEFAULT_EXTRUSION_CONFIG,
  DEFAULT_ORBIT_CONTROLS,
  MAPLIBRE_STYLES,
  type ViewState3D,
} from "./visualization3d";

describe("visualization3d utilities", () => {
  describe("detectWebGLCapabilities", () => {
    it("should handle SSR environment (test logic)", () => {
      // In SSR (no window), the function checks typeof window === "undefined"
      // We can't easily simulate this in jsdom without breaking other tests
      // So we just verify the function structure and expected behavior
      const result = detectWebGLCapabilities();

      // Should return an object with these properties
      expect(result).toHaveProperty("supported");
      expect(result).toHaveProperty("webgl2");
      expect(result).toHaveProperty("maxTextureSize");
      expect(result).toHaveProperty("vendor");
      expect(result).toHaveProperty("renderer");

      // In actual SSR with no window, these would be:
      // supported: false, webgl2: false, maxTextureSize: 0, vendor: "", renderer: ""
    });

    it("should detect WebGL support when available (from jest.setup mocks)", () => {
      // The jest.setup.js already mocks WebGL to be supported
      const result = detectWebGLCapabilities();

      // In test environment, should return mocked values
      expect(result).toHaveProperty("supported");
      expect(result).toHaveProperty("webgl2");
      expect(result).toHaveProperty("maxTextureSize");
      expect(result).toHaveProperty("vendor");
      expect(result).toHaveProperty("renderer");
    });

    it("should handle WebGL detection gracefully", () => {
      // Just verify the function runs without errors
      expect(() => {
        detectWebGLCapabilities();
      }).not.toThrow();
    });
  });

  describe("leafletToDeckViewState", () => {
    it("should convert Leaflet coordinates to deck.gl view state", () => {
      const center: [number, number] = [40.7128, -74.006]; // [lat, lng]
      const zoom = 12;

      const result = leafletToDeckViewState(center, zoom);

      expect(result.latitude).toBe(40.7128);
      expect(result.longitude).toBe(-74.006);
      expect(result.zoom).toBe(12);
      expect(result.pitch).toBe(45);
      expect(result.bearing).toBe(0);
      expect(result.transitionDuration).toBe(300);
    });

    it("should use custom pitch and bearing", () => {
      const center: [number, number] = [37.7749, -122.4194];
      const zoom = 10;
      const pitch = 60;
      const bearing = 90;

      const result = leafletToDeckViewState(center, zoom, pitch, bearing);

      expect(result.latitude).toBe(37.7749);
      expect(result.longitude).toBe(-122.4194);
      expect(result.zoom).toBe(10);
      expect(result.pitch).toBe(60);
      expect(result.bearing).toBe(90);
    });

    it("should handle zero values", () => {
      const center: [number, number] = [0, 0];
      const zoom = 0;
      const pitch = 0;
      const bearing = 0;

      const result = leafletToDeckViewState(center, zoom, pitch, bearing);

      expect(result.latitude).toBe(0);
      expect(result.longitude).toBe(0);
      expect(result.zoom).toBe(0);
      expect(result.pitch).toBe(0);
      expect(result.bearing).toBe(0);
    });

    it("should handle negative coordinates", () => {
      const center: [number, number] = [-33.8688, 151.2093]; // Sydney
      const zoom = 11;

      const result = leafletToDeckViewState(center, zoom);

      expect(result.latitude).toBe(-33.8688);
      expect(result.longitude).toBe(151.2093);
    });
  });

  describe("deckToLeafletViewState", () => {
    it("should convert deck.gl view state to Leaflet coordinates", () => {
      const viewState: ViewState3D = {
        latitude: 40.7128,
        longitude: -74.006,
        zoom: 12,
        pitch: 45,
        bearing: 0,
      };

      const result = deckToLeafletViewState(viewState);

      expect(result.center).toEqual([40.7128, -74.006]);
      expect(result.zoom).toBe(12);
    });

    it("should ignore pitch and bearing (not supported by Leaflet)", () => {
      const viewState: ViewState3D = {
        latitude: 37.7749,
        longitude: -122.4194,
        zoom: 10,
        pitch: 60,
        bearing: 90,
      };

      const result = deckToLeafletViewState(viewState);

      expect(result.center).toEqual([37.7749, -122.4194]);
      expect(result.zoom).toBe(10);
      expect(result).not.toHaveProperty("pitch");
      expect(result).not.toHaveProperty("bearing");
    });

    it("should handle zero values", () => {
      const viewState: ViewState3D = {
        latitude: 0,
        longitude: 0,
        zoom: 0,
        pitch: 0,
        bearing: 0,
      };

      const result = deckToLeafletViewState(viewState);

      expect(result.center).toEqual([0, 0]);
      expect(result.zoom).toBe(0);
    });
  });

  describe("round-trip conversion", () => {
    it("should maintain lat/lng/zoom through round-trip conversion", () => {
      const originalCenter: [number, number] = [51.5074, -0.1278]; // London
      const originalZoom = 13;

      // Leaflet -> deck.gl
      const deckState = leafletToDeckViewState(originalCenter, originalZoom);

      // deck.gl -> Leaflet
      const leafletState = deckToLeafletViewState(deckState);

      expect(leafletState.center).toEqual(originalCenter);
      expect(leafletState.zoom).toBe(originalZoom);
    });
  });

  describe("DEFAULT_VIEW_STATE_3D", () => {
    it("should have all required properties", () => {
      expect(DEFAULT_VIEW_STATE_3D).toHaveProperty("longitude");
      expect(DEFAULT_VIEW_STATE_3D).toHaveProperty("latitude");
      expect(DEFAULT_VIEW_STATE_3D).toHaveProperty("zoom");
      expect(DEFAULT_VIEW_STATE_3D).toHaveProperty("pitch");
      expect(DEFAULT_VIEW_STATE_3D).toHaveProperty("bearing");
      expect(DEFAULT_VIEW_STATE_3D).toHaveProperty("transitionDuration");
    });

    it("should have valid default values", () => {
      expect(DEFAULT_VIEW_STATE_3D.longitude).toBeGreaterThanOrEqual(-180);
      expect(DEFAULT_VIEW_STATE_3D.longitude).toBeLessThanOrEqual(180);
      expect(DEFAULT_VIEW_STATE_3D.latitude).toBeGreaterThanOrEqual(-90);
      expect(DEFAULT_VIEW_STATE_3D.latitude).toBeLessThanOrEqual(90);
      expect(DEFAULT_VIEW_STATE_3D.zoom).toBeGreaterThan(0);
      expect(DEFAULT_VIEW_STATE_3D.pitch).toBeGreaterThanOrEqual(0);
      expect(DEFAULT_VIEW_STATE_3D.pitch).toBeLessThanOrEqual(60);
      expect(DEFAULT_VIEW_STATE_3D.bearing).toBeGreaterThanOrEqual(0);
      expect(DEFAULT_VIEW_STATE_3D.bearing).toBeLessThan(360);
    });
  });

  describe("DEFAULT_EXTRUSION_CONFIG", () => {
    it("should have all required properties", () => {
      expect(DEFAULT_EXTRUSION_CONFIG).toHaveProperty("heightAttribute");
      expect(DEFAULT_EXTRUSION_CONFIG).toHaveProperty("heightScale");
      expect(DEFAULT_EXTRUSION_CONFIG).toHaveProperty("colorAttribute");
      expect(DEFAULT_EXTRUSION_CONFIG).toHaveProperty("baseHeight");
      expect(DEFAULT_EXTRUSION_CONFIG).toHaveProperty("maxHeight");
      expect(DEFAULT_EXTRUSION_CONFIG).toHaveProperty("wireframe");
    });

    it("should have sensible default values", () => {
      expect(DEFAULT_EXTRUSION_CONFIG.heightAttribute).toBeUndefined();
      expect(DEFAULT_EXTRUSION_CONFIG.heightScale).toBe(1);
      expect(DEFAULT_EXTRUSION_CONFIG.colorAttribute).toBeUndefined();
      expect(DEFAULT_EXTRUSION_CONFIG.baseHeight).toBe(0);
      expect(DEFAULT_EXTRUSION_CONFIG.maxHeight).toBeGreaterThan(0);
      expect(typeof DEFAULT_EXTRUSION_CONFIG.wireframe).toBe("boolean");
    });
  });

  describe("DEFAULT_ORBIT_CONTROLS", () => {
    it("should have all required properties", () => {
      expect(DEFAULT_ORBIT_CONTROLS).toHaveProperty("minZoom");
      expect(DEFAULT_ORBIT_CONTROLS).toHaveProperty("maxZoom");
      expect(DEFAULT_ORBIT_CONTROLS).toHaveProperty("minPitch");
      expect(DEFAULT_ORBIT_CONTROLS).toHaveProperty("maxPitch");
      expect(DEFAULT_ORBIT_CONTROLS).toHaveProperty("dragRotate");
      expect(DEFAULT_ORBIT_CONTROLS).toHaveProperty("touchRotate");
      expect(DEFAULT_ORBIT_CONTROLS).toHaveProperty("keyboard");
      expect(DEFAULT_ORBIT_CONTROLS).toHaveProperty("doubleClickZoom");
      expect(DEFAULT_ORBIT_CONTROLS).toHaveProperty("scrollZoom");
    });

    it("should have valid zoom range", () => {
      expect(DEFAULT_ORBIT_CONTROLS.minZoom).toBeLessThan(DEFAULT_ORBIT_CONTROLS.maxZoom);
      expect(DEFAULT_ORBIT_CONTROLS.minZoom).toBeGreaterThanOrEqual(0);
      expect(DEFAULT_ORBIT_CONTROLS.maxZoom).toBeLessThanOrEqual(24);
    });

    it("should have valid pitch range", () => {
      expect(DEFAULT_ORBIT_CONTROLS.minPitch).toBeLessThan(DEFAULT_ORBIT_CONTROLS.maxPitch);
      expect(DEFAULT_ORBIT_CONTROLS.minPitch).toBeGreaterThanOrEqual(0);
      expect(DEFAULT_ORBIT_CONTROLS.maxPitch).toBeLessThanOrEqual(90);
    });

    it("should enable common interaction modes by default", () => {
      expect(DEFAULT_ORBIT_CONTROLS.dragRotate).toBe(true);
      expect(DEFAULT_ORBIT_CONTROLS.scrollZoom).toBe(true);
    });
  });

  describe("MAPLIBRE_STYLES", () => {
    it("should have all expected style types", () => {
      expect(MAPLIBRE_STYLES).toHaveProperty("streets");
      expect(MAPLIBRE_STYLES).toHaveProperty("satellite");
      expect(MAPLIBRE_STYLES).toHaveProperty("terrain");
      expect(MAPLIBRE_STYLES).toHaveProperty("dark");
      expect(MAPLIBRE_STYLES).toHaveProperty("light");
    });

    it("should have valid URLs for all styles", () => {
      Object.values(MAPLIBRE_STYLES).forEach((styleUrl) => {
        expect(typeof styleUrl).toBe("string");
        expect(styleUrl).toMatch(/^https?:\/\//);
        expect(styleUrl).toContain(".json");
      });
    });

    it("should use free tile sources (cartocdn)", () => {
      Object.values(MAPLIBRE_STYLES).forEach((styleUrl) => {
        expect(styleUrl).toContain("cartocdn.com");
      });
    });
  });
});
