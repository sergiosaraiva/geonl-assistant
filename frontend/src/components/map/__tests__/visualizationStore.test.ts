/**
 * Tests for visualization state in appStore
 * Tests state management for visualization config, basemap, and legend
 */

import { useAppStore } from "@/stores/appStore";

describe("Visualization Store State", () => {
  beforeEach(() => {
    // Reset store to initial state before each test
    useAppStore.setState({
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

  describe("visualizationConfig", () => {
    test("should have correct default values", () => {
      const { visualizationConfig } = useAppStore.getState();
      expect(visualizationConfig.type).toBe("default");
      expect(visualizationConfig.classificationMethod).toBe("quantile");
      expect(visualizationConfig.numClasses).toBe(5);
      expect(visualizationConfig.radius).toBe(25);
      expect(visualizationConfig.blur).toBe(15);
      expect(visualizationConfig.maxZoom).toBe(17);
      expect(visualizationConfig.minSize).toBe(5);
      expect(visualizationConfig.maxSize).toBe(30);
    });

    test("setVisualizationType should update type", () => {
      const { setVisualizationType } = useAppStore.getState();
      setVisualizationType("cluster");

      const { visualizationConfig } = useAppStore.getState();
      expect(visualizationConfig.type).toBe("cluster");
    });

    test("setVisualizationType should accept all valid types", () => {
      const { setVisualizationType } = useAppStore.getState();
      const types = ["default", "cluster", "heatmap", "choropleth", "graduated"] as const;

      types.forEach((type) => {
        setVisualizationType(type);
        const { visualizationConfig } = useAppStore.getState();
        expect(visualizationConfig.type).toBe(type);
      });
    });

    test("setVisualizationAttribute should update attribute", () => {
      const { setVisualizationAttribute } = useAppStore.getState();
      setVisualizationAttribute("population");

      const { visualizationConfig } = useAppStore.getState();
      expect(visualizationConfig.attribute).toBe("population");
    });

    test("setVisualizationAttribute should accept undefined", () => {
      const { setVisualizationAttribute } = useAppStore.getState();
      setVisualizationAttribute("population");
      setVisualizationAttribute(undefined);

      const { visualizationConfig } = useAppStore.getState();
      expect(visualizationConfig.attribute).toBeUndefined();
    });

    test("setVisualizationConfig should partially update config", () => {
      const { setVisualizationConfig } = useAppStore.getState();
      setVisualizationConfig({ radius: 50, blur: 20 });

      const { visualizationConfig } = useAppStore.getState();
      expect(visualizationConfig.radius).toBe(50);
      expect(visualizationConfig.blur).toBe(20);
      // Other values should remain unchanged
      expect(visualizationConfig.type).toBe("default");
      expect(visualizationConfig.numClasses).toBe(5);
    });

    test("setVisualizationConfig should update classification method", () => {
      const { setVisualizationConfig } = useAppStore.getState();
      setVisualizationConfig({ classificationMethod: "equalInterval" });

      const { visualizationConfig } = useAppStore.getState();
      expect(visualizationConfig.classificationMethod).toBe("equalInterval");
    });

    test("setVisualizationConfig should filter out __proto__", () => {
      const { setVisualizationConfig } = useAppStore.getState();
      setVisualizationConfig({
        radius: 50,
        __proto__: { malicious: true },
      } as any);

      const { visualizationConfig } = useAppStore.getState();
      expect(visualizationConfig.radius).toBe(50);
      expect((visualizationConfig as any).__proto__).not.toHaveProperty("malicious");
    });

    test("setVisualizationConfig should filter out constructor", () => {
      const { setVisualizationConfig } = useAppStore.getState();
      setVisualizationConfig({
        radius: 50,
        constructor: () => {},
      } as any);

      const { visualizationConfig } = useAppStore.getState();
      expect(visualizationConfig.radius).toBe(50);
    });

    test("setVisualizationConfig should filter out prototype", () => {
      const { setVisualizationConfig } = useAppStore.getState();
      setVisualizationConfig({
        radius: 50,
        prototype: {},
      } as any);

      const { visualizationConfig } = useAppStore.getState();
      expect(visualizationConfig.radius).toBe(50);
    });
  });

  describe("basemap", () => {
    test("should have correct default value", () => {
      const { basemap } = useAppStore.getState();
      expect(basemap).toBe("street");
    });

    test("setBasemap should update basemap", () => {
      const { setBasemap } = useAppStore.getState();
      setBasemap("satellite");

      const { basemap } = useAppStore.getState();
      expect(basemap).toBe("satellite");
    });

    test("setBasemap should accept all valid types", () => {
      const { setBasemap } = useAppStore.getState();
      const types = ["street", "satellite", "terrain"] as const;

      types.forEach((type) => {
        setBasemap(type);
        const { basemap } = useAppStore.getState();
        expect(basemap).toBe(type);
      });
    });
  });

  describe("legendItems", () => {
    test("should have empty default array", () => {
      const { legendItems } = useAppStore.getState();
      expect(legendItems).toEqual([]);
    });

    test("setLegendItems should update legend items", () => {
      const { setLegendItems } = useAppStore.getState();
      const items = [
        { color: "#ff0000", label: "0 - 100", min: 0, max: 100 },
        { color: "#00ff00", label: "100 - 200", min: 100, max: 200 },
      ];
      setLegendItems(items);

      const { legendItems } = useAppStore.getState();
      expect(legendItems).toHaveLength(2);
      expect(legendItems[0].color).toBe("#ff0000");
      expect(legendItems[1].label).toBe("100 - 200");
    });

    test("setLegendItems should replace existing items", () => {
      const { setLegendItems } = useAppStore.getState();
      setLegendItems([{ color: "#000", label: "First" }]);
      setLegendItems([{ color: "#fff", label: "Second" }]);

      const { legendItems } = useAppStore.getState();
      expect(legendItems).toHaveLength(1);
      expect(legendItems[0].label).toBe("Second");
    });

    test("setLegendItems should accept empty array", () => {
      const { setLegendItems } = useAppStore.getState();
      setLegendItems([{ color: "#000", label: "Item" }]);
      setLegendItems([]);

      const { legendItems } = useAppStore.getState();
      expect(legendItems).toEqual([]);
    });
  });

  describe("combined state updates", () => {
    test("should maintain separate state for different visualization settings", () => {
      const store = useAppStore.getState();

      // Set up choropleth visualization
      store.setVisualizationType("choropleth");
      store.setVisualizationAttribute("population");
      store.setVisualizationConfig({ classificationMethod: "natural", numClasses: 7 });
      store.setLegendItems([
        { color: "#fee5d9", label: "Low" },
        { color: "#a50f15", label: "High" },
      ]);
      store.setBasemap("satellite");

      // Verify all settings
      const state = useAppStore.getState();
      expect(state.visualizationConfig.type).toBe("choropleth");
      expect(state.visualizationConfig.attribute).toBe("population");
      expect(state.visualizationConfig.classificationMethod).toBe("natural");
      expect(state.visualizationConfig.numClasses).toBe(7);
      expect(state.legendItems).toHaveLength(2);
      expect(state.basemap).toBe("satellite");
    });
  });
});
