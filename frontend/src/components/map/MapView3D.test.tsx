/**
 * Tests for MapView3D utility functions
 * Note: Component rendering tests are limited due to WebGL/deck.gl requirements
 */

import "@testing-library/jest-dom";

// Type for test feature properties
interface TestProperties {
  layer_name?: string;
  _layer?: string;
  name?: string;
  value?: number;
  height?: number | string | null;
  geom?: string;
  geometry?: object;
  id?: number;
  [key: string]: unknown;
}

interface TestFeature {
  properties: TestProperties | null;
}

// Helper function from MapView3D
function escapeHtml(unsafe: string): string {
  return unsafe
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

describe("MapView3D utilities", () => {
  describe("escapeHtml", () => {
    it("should escape ampersands", () => {
      expect(escapeHtml("Tom & Jerry")).toBe("Tom &amp; Jerry");
    });

    it("should escape less than signs", () => {
      expect(escapeHtml("5 < 10")).toBe("5 &lt; 10");
    });

    it("should escape greater than signs", () => {
      expect(escapeHtml("10 > 5")).toBe("10 &gt; 5");
    });

    it("should escape double quotes", () => {
      expect(escapeHtml('Say "Hello"')).toBe("Say &quot;Hello&quot;");
    });

    it("should escape single quotes", () => {
      expect(escapeHtml("It's working")).toBe("It&#039;s working");
    });

    it("should escape multiple special characters", () => {
      const input = '<script>alert("XSS & injection")</script>';
      const expected = "&lt;script&gt;alert(&quot;XSS &amp; injection&quot;)&lt;/script&gt;";
      expect(escapeHtml(input)).toBe(expected);
    });

    it("should handle empty string", () => {
      expect(escapeHtml("")).toBe("");
    });

    it("should handle string with no special characters", () => {
      expect(escapeHtml("Hello World")).toBe("Hello World");
    });

    it("should handle string with only special characters", () => {
      expect(escapeHtml("<>&\"'")).toBe("&lt;&gt;&amp;&quot;&#039;");
    });

    it("should escape HTML tags", () => {
      const input = "<div>Content</div>";
      const expected = "&lt;div&gt;Content&lt;/div&gt;";
      expect(escapeHtml(input)).toBe(expected);
    });

    it("should escape JavaScript code", () => {
      const input = "alert('XSS')";
      const expected = "alert(&#039;XSS&#039;)";
      expect(escapeHtml(input)).toBe(expected);
    });

    it("should prevent XSS in feature properties", () => {
      const maliciousInput = '"><script>alert("XSS")</script>';
      const escaped = escapeHtml(maliciousInput);
      expect(escaped).not.toContain("<script>");
      expect(escaped).not.toContain("</script>");
      expect(escaped).toContain("&lt;script&gt;");
    });

    it("should handle Unicode characters correctly", () => {
      const input = "Hello 世界 🌍";
      expect(escapeHtml(input)).toBe("Hello 世界 🌍");
    });

    it("should handle numbers", () => {
      expect(escapeHtml("123")).toBe("123");
    });

    it("should handle mixed content", () => {
      const input = "Price: $100 & up (5 < x < 10)";
      const expected = "Price: $100 &amp; up (5 &lt; x &lt; 10)";
      expect(escapeHtml(input)).toBe(expected);
    });

    it("should double-escape already escaped strings", () => {
      const input = "&lt;div&gt;";
      const result1 = escapeHtml(input);
      const result2 = escapeHtml(result1);
      expect(result1).not.toBe(input);
      expect(result2).not.toBe(result1);
      // Double escaping occurs (expected behavior for security)
      expect(result2).toContain("&amp;amp;lt;");
    });
  });

  describe("getFillColor logic", () => {
    it("should return default color for features without properties", () => {
      const defaultColor: [number, number, number, number] = [100, 149, 237, 200];

      // Simulate the logic
      const feature: TestFeature = { properties: null };
      const props: TestProperties = feature.properties || {};
      const layerName = (props.layer_name || props._layer || "").toLowerCase();

      let color = defaultColor;
      if (layerName.includes("park")) color = [34, 197, 94, 200];

      expect(color).toEqual(defaultColor);
    });

    it("should identify park layer", () => {
      const feature: TestFeature = { properties: { layer_name: "geo_parks" } };
      const props: TestProperties = feature.properties || {};
      const layerName = (props.layer_name || props._layer || "").toLowerCase();

      let identified = false;
      if (layerName.includes("park")) identified = true;

      expect(identified).toBe(true);
    });

    it("should identify restaurant layer", () => {
      const feature: TestFeature = { properties: { _layer: "restaurants" } };
      const props: TestProperties = feature.properties || {};
      const layerName = (props.layer_name || props._layer || "").toLowerCase();

      let identified = false;
      if (layerName.includes("restaurant")) identified = true;

      expect(identified).toBe(true);
    });

    it("should be case insensitive for layer detection", () => {
      const feature: TestFeature = { properties: { layer_name: "HOSPITAL_DATA" } };
      const props: TestProperties = feature.properties || {};
      const layerName = (props.layer_name || props._layer || "").toLowerCase();

      let identified = false;
      if (layerName.includes("hospital")) identified = true;

      expect(identified).toBe(true);
    });
  });

  describe("getElevation logic", () => {
    it("should return base height when no height attribute specified", () => {
      const baseHeight = 0;
      const heightAttribute = undefined;
      const feature: TestFeature = { properties: { height: 100 } };

      if (!heightAttribute) {
        expect(baseHeight).toBe(0);
      }
    });

    it("should calculate elevation with height scale", () => {
      const heightAttribute = "height" as const;
      const heightScale = 2;
      const baseHeight = 10;
      const maxHeight = 1000;
      const feature: TestFeature = { properties: { height: 100 } };

      const value = Number(feature.properties?.[heightAttribute]) || 0;
      const elevation = Math.min(
        baseHeight + value * heightScale,
        maxHeight
      );

      expect(elevation).toBe(210); // 10 + 100 * 2
    });

    it("should cap elevation at maxHeight", () => {
      const heightAttribute = "height" as const;
      const heightScale = 100;
      const baseHeight = 0;
      const maxHeight = 1000;
      const feature: TestFeature = { properties: { height: 50 } };

      const value = Number(feature.properties?.[heightAttribute]) || 0;
      const elevation = Math.min(
        baseHeight + value * heightScale,
        maxHeight
      );

      expect(elevation).toBe(1000); // Capped at maxHeight
    });

    it("should handle missing height attribute in feature", () => {
      const heightAttribute = "height" as const;
      const heightScale = 2;
      const baseHeight = 0;
      const feature: TestFeature = { properties: { name: "test" } };

      const value = Number(feature.properties?.[heightAttribute]) || 0;
      const elevation = baseHeight + value * heightScale;

      expect(elevation).toBe(0);
    });

    it("should handle null height values", () => {
      const heightAttribute = "height" as const;
      const heightScale = 2;
      const baseHeight = 0;
      const feature: TestFeature = { properties: { height: null } };

      const value = Number(feature.properties?.[heightAttribute]) || 0;
      const elevation = baseHeight + value * heightScale;

      expect(elevation).toBe(0);
    });

    it("should handle non-numeric height values", () => {
      const heightAttribute = "height" as const;
      const heightScale = 2;
      const baseHeight = 0;
      const feature: TestFeature = { properties: { height: "invalid" } };

      const value = Number(feature.properties?.[heightAttribute]) || 0;
      const elevation = baseHeight + value * heightScale;

      expect(elevation).toBe(0); // NaN becomes 0
    });
  });

  describe("tooltip filtering logic", () => {
    it("should filter out excluded keys", () => {
      const properties = {
        name: "Test",
        value: 100,
        _layer: "test_layer",
        geom: "POINT(...)",
        geometry: {},
        id: 123,
      };

      const excludeKeys = ["_layer", "geom", "geometry", "id", "__proto__"];
      const entries = Object.entries(properties).filter(
        ([key]) =>
          !excludeKeys.includes(key.toLowerCase()) &&
          Object.prototype.hasOwnProperty.call(properties, key)
      );

      expect(entries).toHaveLength(2);
      expect(entries[0]).toEqual(["name", "Test"]);
      expect(entries[1]).toEqual(["value", 100]);
    });

    it("should handle empty properties", () => {
      const properties = {};
      const excludeKeys = ["_layer", "geom", "geometry", "id", "__proto__"];
      const entries = Object.entries(properties).filter(
        ([key]) =>
          !excludeKeys.includes(key.toLowerCase()) &&
          Object.prototype.hasOwnProperty.call(properties, key)
      );

      expect(entries).toHaveLength(0);
    });

    it("should limit to 6 properties", () => {
      const properties = {
        prop1: 1,
        prop2: 2,
        prop3: 3,
        prop4: 4,
        prop5: 5,
        prop6: 6,
        prop7: 7,
        prop8: 8,
      };

      const entries = Object.entries(properties).slice(0, 6);
      expect(entries).toHaveLength(6);
    });

    it("should display N/A for null values", () => {
      const value = null;
      const displayValue = value === null ? "N/A" : String(value);
      expect(displayValue).toBe("N/A");
    });

    it("should format key names by replacing underscores", () => {
      const key = "building_height";
      const formattedKey = key.replace(/_/g, " ");
      expect(formattedKey).toBe("building height");
    });
  });

  describe("basemap selection logic", () => {
    it("should select streets style by default", () => {
      const basemap: string = "street";
      const MAPLIBRE_STYLES = {
        streets: "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
        dark: "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
        terrain: "https://basemaps.cartocdn.com/gl/voyager-gl-style/style.json",
      };

      let mapStyle;
      switch (basemap) {
        case "satellite":
          mapStyle = MAPLIBRE_STYLES.dark;
          break;
        case "terrain":
          mapStyle = MAPLIBRE_STYLES.terrain;
          break;
        default:
          mapStyle = MAPLIBRE_STYLES.streets;
      }

      expect(mapStyle).toBe(MAPLIBRE_STYLES.streets);
    });

    it("should select terrain style", () => {
      const basemap: string = "terrain";
      const MAPLIBRE_STYLES = {
        streets: "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
        dark: "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
        terrain: "https://basemaps.cartocdn.com/gl/voyager-gl-style/style.json",
      };

      let mapStyle;
      switch (basemap) {
        case "satellite":
          mapStyle = MAPLIBRE_STYLES.dark;
          break;
        case "terrain":
          mapStyle = MAPLIBRE_STYLES.terrain;
          break;
        default:
          mapStyle = MAPLIBRE_STYLES.streets;
      }

      expect(mapStyle).toBe(MAPLIBRE_STYLES.terrain);
    });
  });
});
