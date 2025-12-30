/**
 * Tests for appStore 3D view state management
 */

import { describe, it, expect, beforeEach } from "@jest/globals";
import { useAppStore } from "./appStore";
import { DEFAULT_VIEW_STATE_3D, DEFAULT_EXTRUSION_CONFIG } from "@/types/visualization3d";

describe("appStore - 3D view state", () => {
  beforeEach(() => {
    // Reset store to initial state
    const { clearMessages, set3DEnabled, setViewState3D, setExtrusionConfig } = useAppStore.getState();
    clearMessages();
    set3DEnabled(false);
    setViewState3D(DEFAULT_VIEW_STATE_3D);
    setExtrusionConfig(DEFAULT_EXTRUSION_CONFIG);
  });

  describe("initial state", () => {
    it("should have 3D disabled by default", () => {
      const { is3DEnabled } = useAppStore.getState();
      expect(is3DEnabled).toBe(false);
    });

    it("should have default 3D view state", () => {
      const { viewState3D } = useAppStore.getState();
      expect(viewState3D).toEqual(DEFAULT_VIEW_STATE_3D);
    });

    it("should have default extrusion config", () => {
      const { extrusionConfig } = useAppStore.getState();
      expect(extrusionConfig).toEqual(DEFAULT_EXTRUSION_CONFIG);
    });
  });

  describe("toggle3DView", () => {
    it("should toggle from 2D to 3D", () => {
      const { toggle3DView } = useAppStore.getState();

      toggle3DView();

      const { is3DEnabled } = useAppStore.getState();
      expect(is3DEnabled).toBe(true);
    });

    it("should toggle from 3D to 2D", () => {
      const { toggle3DView, set3DEnabled } = useAppStore.getState();

      set3DEnabled(true);
      toggle3DView();

      const { is3DEnabled } = useAppStore.getState();
      expect(is3DEnabled).toBe(false);
    });

    it("should toggle multiple times", () => {
      const { toggle3DView } = useAppStore.getState();

      toggle3DView();
      expect(useAppStore.getState().is3DEnabled).toBe(true);

      toggle3DView();
      expect(useAppStore.getState().is3DEnabled).toBe(false);

      toggle3DView();
      expect(useAppStore.getState().is3DEnabled).toBe(true);
    });
  });

  describe("set3DEnabled", () => {
    it("should enable 3D view", () => {
      const { set3DEnabled } = useAppStore.getState();

      set3DEnabled(true);

      const { is3DEnabled } = useAppStore.getState();
      expect(is3DEnabled).toBe(true);
    });

    it("should disable 3D view", () => {
      const { set3DEnabled } = useAppStore.getState();

      set3DEnabled(true);
      set3DEnabled(false);

      const { is3DEnabled } = useAppStore.getState();
      expect(is3DEnabled).toBe(false);
    });

    it("should be idempotent", () => {
      const { set3DEnabled } = useAppStore.getState();

      set3DEnabled(true);
      set3DEnabled(true);

      const { is3DEnabled } = useAppStore.getState();
      expect(is3DEnabled).toBe(true);
    });
  });

  describe("setViewState3D", () => {
    it("should update longitude", () => {
      const { setViewState3D } = useAppStore.getState();

      setViewState3D({ longitude: -74.006 });

      const { viewState3D } = useAppStore.getState();
      expect(viewState3D.longitude).toBe(-74.006);
    });

    it("should update latitude", () => {
      const { setViewState3D } = useAppStore.getState();

      setViewState3D({ latitude: 40.7128 });

      const { viewState3D } = useAppStore.getState();
      expect(viewState3D.latitude).toBe(40.7128);
    });

    it("should update zoom", () => {
      const { setViewState3D } = useAppStore.getState();

      setViewState3D({ zoom: 15 });

      const { viewState3D } = useAppStore.getState();
      expect(viewState3D.zoom).toBe(15);
    });

    it("should update pitch", () => {
      const { setViewState3D } = useAppStore.getState();

      setViewState3D({ pitch: 60 });

      const { viewState3D } = useAppStore.getState();
      expect(viewState3D.pitch).toBe(60);
    });

    it("should update bearing", () => {
      const { setViewState3D } = useAppStore.getState();

      setViewState3D({ bearing: 45 });

      const { viewState3D } = useAppStore.getState();
      expect(viewState3D.bearing).toBe(45);
    });

    it("should update multiple properties at once", () => {
      const { setViewState3D } = useAppStore.getState();

      setViewState3D({
        longitude: -122.4194,
        latitude: 37.7749,
        zoom: 13,
        pitch: 50,
        bearing: 90,
      });

      const { viewState3D } = useAppStore.getState();
      expect(viewState3D.longitude).toBe(-122.4194);
      expect(viewState3D.latitude).toBe(37.7749);
      expect(viewState3D.zoom).toBe(13);
      expect(viewState3D.pitch).toBe(50);
      expect(viewState3D.bearing).toBe(90);
    });

    it("should merge with existing state", () => {
      const { setViewState3D } = useAppStore.getState();

      setViewState3D({ longitude: -100, latitude: 40 });
      setViewState3D({ zoom: 12 });

      const { viewState3D } = useAppStore.getState();
      expect(viewState3D.longitude).toBe(-100);
      expect(viewState3D.latitude).toBe(40);
      expect(viewState3D.zoom).toBe(12);
    });

    it("should preserve unspecified properties", () => {
      const { setViewState3D } = useAppStore.getState();

      const originalState = { ...useAppStore.getState().viewState3D };
      setViewState3D({ zoom: 10 });

      const { viewState3D } = useAppStore.getState();
      expect(viewState3D.longitude).toBe(originalState.longitude);
      expect(viewState3D.latitude).toBe(originalState.latitude);
      expect(viewState3D.pitch).toBe(originalState.pitch);
      expect(viewState3D.bearing).toBe(originalState.bearing);
    });
  });

  describe("setExtrusionConfig", () => {
    it("should update heightAttribute", () => {
      const { setExtrusionConfig } = useAppStore.getState();

      setExtrusionConfig({ heightAttribute: "building_height" });

      const { extrusionConfig } = useAppStore.getState();
      expect(extrusionConfig.heightAttribute).toBe("building_height");
    });

    it("should update heightScale", () => {
      const { setExtrusionConfig } = useAppStore.getState();

      setExtrusionConfig({ heightScale: 2.5 });

      const { extrusionConfig } = useAppStore.getState();
      expect(extrusionConfig.heightScale).toBe(2.5);
    });

    it("should update colorAttribute", () => {
      const { setExtrusionConfig } = useAppStore.getState();

      setExtrusionConfig({ colorAttribute: "population" });

      const { extrusionConfig } = useAppStore.getState();
      expect(extrusionConfig.colorAttribute).toBe("population");
    });

    it("should update baseHeight", () => {
      const { setExtrusionConfig } = useAppStore.getState();

      setExtrusionConfig({ baseHeight: 10 });

      const { extrusionConfig } = useAppStore.getState();
      expect(extrusionConfig.baseHeight).toBe(10);
    });

    it("should update maxHeight", () => {
      const { setExtrusionConfig } = useAppStore.getState();

      setExtrusionConfig({ maxHeight: 5000 });

      const { extrusionConfig } = useAppStore.getState();
      expect(extrusionConfig.maxHeight).toBe(5000);
    });

    it("should update wireframe", () => {
      const { setExtrusionConfig } = useAppStore.getState();

      setExtrusionConfig({ wireframe: true });

      const { extrusionConfig } = useAppStore.getState();
      expect(extrusionConfig.wireframe).toBe(true);
    });

    it("should update multiple properties at once", () => {
      const { setExtrusionConfig } = useAppStore.getState();

      setExtrusionConfig({
        heightAttribute: "height",
        heightScale: 3,
        colorAttribute: "value",
        wireframe: true,
      });

      const { extrusionConfig } = useAppStore.getState();
      expect(extrusionConfig.heightAttribute).toBe("height");
      expect(extrusionConfig.heightScale).toBe(3);
      expect(extrusionConfig.colorAttribute).toBe("value");
      expect(extrusionConfig.wireframe).toBe(true);
    });

    it("should merge with existing config", () => {
      const { setExtrusionConfig } = useAppStore.getState();

      setExtrusionConfig({ heightAttribute: "height" });
      setExtrusionConfig({ colorAttribute: "color" });

      const { extrusionConfig } = useAppStore.getState();
      expect(extrusionConfig.heightAttribute).toBe("height");
      expect(extrusionConfig.colorAttribute).toBe("color");
    });

    it("should filter out dangerous keys (__proto__)", () => {
      const { setExtrusionConfig } = useAppStore.getState();

      setExtrusionConfig({
        heightScale: 2,
        // @ts-ignore - testing security
        __proto__: { malicious: true },
      });

      const { extrusionConfig } = useAppStore.getState();
      expect(extrusionConfig.heightScale).toBe(2);
      // Check that malicious property was not added
      expect((extrusionConfig as any).malicious).toBeUndefined();
    });

    it("should filter out dangerous keys (constructor)", () => {
      const { setExtrusionConfig } = useAppStore.getState();

      const maliciousConstructor = { malicious: true };
      setExtrusionConfig({
        heightScale: 2,
        // @ts-ignore - testing security
        constructor: maliciousConstructor,
      });

      const { extrusionConfig } = useAppStore.getState();
      expect(extrusionConfig.heightScale).toBe(2);
      // Constructor should remain the default Object constructor, not our malicious one
      expect((extrusionConfig as any).constructor).not.toBe(maliciousConstructor);
    });

    it("should filter out dangerous keys (prototype)", () => {
      const { setExtrusionConfig } = useAppStore.getState();

      const maliciousPrototype = { malicious: true };
      setExtrusionConfig({
        heightScale: 2,
        // @ts-ignore - testing security
        prototype: maliciousPrototype,
      });

      const { extrusionConfig } = useAppStore.getState();
      expect(extrusionConfig.heightScale).toBe(2);
      // Prototype should not be set to our malicious object
      expect((extrusionConfig as any).prototype).not.toBe(maliciousPrototype);
    });
  });

  describe("sync2DTo3D", () => {
    it("should sync 2D map center to 3D longitude/latitude", () => {
      const { setMapState, sync2DTo3D } = useAppStore.getState();

      setMapState({ center: [-74.006, 40.7128] });
      sync2DTo3D();

      const { viewState3D } = useAppStore.getState();
      expect(viewState3D.longitude).toBe(-74.006);
      expect(viewState3D.latitude).toBe(40.7128);
    });

    it("should sync 2D map zoom to 3D zoom", () => {
      const { setMapState, sync2DTo3D } = useAppStore.getState();

      setMapState({ zoom: 15 });
      sync2DTo3D();

      const { viewState3D } = useAppStore.getState();
      expect(viewState3D.zoom).toBe(15);
    });

    it("should preserve 3D pitch and bearing", () => {
      const { setMapState, setViewState3D, sync2DTo3D } = useAppStore.getState();

      setViewState3D({ pitch: 60, bearing: 45 });
      setMapState({ center: [-122.4, 37.8], zoom: 12 });
      sync2DTo3D();

      const { viewState3D } = useAppStore.getState();
      expect(viewState3D.pitch).toBe(60);
      expect(viewState3D.bearing).toBe(45);
    });

    it("should handle negative coordinates", () => {
      const { setMapState, sync2DTo3D } = useAppStore.getState();

      setMapState({ center: [-33.8688, -151.2093] });
      sync2DTo3D();

      const { viewState3D } = useAppStore.getState();
      expect(viewState3D.longitude).toBe(-33.8688);
      expect(viewState3D.latitude).toBe(-151.2093);
    });

    it("should handle zero coordinates", () => {
      const { setMapState, sync2DTo3D } = useAppStore.getState();

      setMapState({ center: [0, 0], zoom: 0 });
      sync2DTo3D();

      const { viewState3D } = useAppStore.getState();
      expect(viewState3D.longitude).toBe(0);
      expect(viewState3D.latitude).toBe(0);
      expect(viewState3D.zoom).toBe(0);
    });
  });

  describe("integration scenarios", () => {
    it("should maintain independent 2D and 3D states until synced", () => {
      const { setMapState, setViewState3D } = useAppStore.getState();

      setMapState({ center: [-74, 40], zoom: 10 });
      setViewState3D({ longitude: -122, latitude: 37, zoom: 12 });

      const state = useAppStore.getState();
      expect(state.mapState.center).toEqual([-74, 40]);
      expect(state.mapState.zoom).toBe(10);
      expect(state.viewState3D.longitude).toBe(-122);
      expect(state.viewState3D.latitude).toBe(37);
      expect(state.viewState3D.zoom).toBe(12);
    });

    it("should sync states when switching to 3D", () => {
      const { setMapState, sync2DTo3D, set3DEnabled } = useAppStore.getState();

      setMapState({ center: [-100, 35], zoom: 8 });
      sync2DTo3D();
      set3DEnabled(true);

      const state = useAppStore.getState();
      expect(state.is3DEnabled).toBe(true);
      expect(state.viewState3D.longitude).toBe(-100);
      expect(state.viewState3D.latitude).toBe(35);
      expect(state.viewState3D.zoom).toBe(8);
    });

    it("should preserve extrusion config when toggling 3D view", () => {
      const { setExtrusionConfig, toggle3DView } = useAppStore.getState();

      setExtrusionConfig({
        heightAttribute: "height",
        heightScale: 2,
        wireframe: true,
      });

      toggle3DView();
      toggle3DView();

      const { extrusionConfig } = useAppStore.getState();
      expect(extrusionConfig.heightAttribute).toBe("height");
      expect(extrusionConfig.heightScale).toBe(2);
      expect(extrusionConfig.wireframe).toBe(true);
    });

    it("should handle rapid state changes", () => {
      const {
        setViewState3D,
        setExtrusionConfig,
        toggle3DView,
      } = useAppStore.getState();

      // Simulate rapid user interactions
      toggle3DView();
      setViewState3D({ zoom: 10 });
      setExtrusionConfig({ heightScale: 1.5 });
      toggle3DView();
      setViewState3D({ zoom: 12 });
      toggle3DView();

      const state = useAppStore.getState();
      expect(state.is3DEnabled).toBe(true);
      expect(state.viewState3D.zoom).toBe(12);
      expect(state.extrusionConfig.heightScale).toBe(1.5);
    });
  });
});
