/**
 * Tests for colorScales utility functions
 * Tests color scale generation, classification methods, and data extraction
 */

import {
  SEQUENTIAL_PALETTES,
  DIVERGING_PALETTES,
  CATEGORICAL_PALETTES,
  COLOR_SCALES,
  calculateBreaks,
  getColorForValue,
  generateLegendItems,
  extractNumericValues,
  detectNumericAttributes,
  detectTemporalAttributes,
  analyzeGeometryTypes,
  formatLegendValue,
} from "../utils/colorScales";

describe("Color Palettes", () => {
  describe("SEQUENTIAL_PALETTES", () => {
    test("should have blues palette", () => {
      expect(SEQUENTIAL_PALETTES.blues).toBeDefined();
      expect(SEQUENTIAL_PALETTES.blues).toHaveLength(5);
    });

    test("should have greens palette", () => {
      expect(SEQUENTIAL_PALETTES.greens).toBeDefined();
      expect(SEQUENTIAL_PALETTES.greens).toHaveLength(5);
    });

    test("should have ylOrRd palette", () => {
      expect(SEQUENTIAL_PALETTES.ylOrRd).toBeDefined();
      expect(SEQUENTIAL_PALETTES.ylOrRd).toHaveLength(5);
    });

    test("should have viridis palette", () => {
      expect(SEQUENTIAL_PALETTES.viridis).toBeDefined();
      expect(SEQUENTIAL_PALETTES.viridis).toHaveLength(5);
    });

    test("palette colors should be valid hex codes", () => {
      const hexRegex = /^#[0-9A-Fa-f]{6}$/;
      SEQUENTIAL_PALETTES.blues.forEach((color) => {
        expect(color).toMatch(hexRegex);
      });
    });
  });

  describe("DIVERGING_PALETTES", () => {
    test("should have rdBu palette", () => {
      expect(DIVERGING_PALETTES.rdBu).toBeDefined();
      expect(DIVERGING_PALETTES.rdBu.length).toBeGreaterThan(0);
    });

    test("should have brBG palette", () => {
      expect(DIVERGING_PALETTES.brBG).toBeDefined();
      expect(DIVERGING_PALETTES.brBG.length).toBeGreaterThan(0);
    });

    test("should have pRGn palette", () => {
      expect(DIVERGING_PALETTES.pRGn).toBeDefined();
      expect(DIVERGING_PALETTES.pRGn.length).toBeGreaterThan(0);
    });
  });

  describe("CATEGORICAL_PALETTES", () => {
    test("should have set1 palette", () => {
      expect(CATEGORICAL_PALETTES.set1).toBeDefined();
      expect(CATEGORICAL_PALETTES.set1.length).toBeGreaterThan(0);
    });

    test("should have tableau10 palette", () => {
      expect(CATEGORICAL_PALETTES.tableau10).toBeDefined();
      expect(CATEGORICAL_PALETTES.tableau10.length).toBeGreaterThan(0);
    });
  });

  describe("COLOR_SCALES", () => {
    test("should have viridis scale", () => {
      expect(COLOR_SCALES.viridis).toBeDefined();
      expect(COLOR_SCALES.viridis.name).toBe("Viridis");
      expect(COLOR_SCALES.viridis.type).toBe("sequential");
    });

    test("should have blues scale", () => {
      expect(COLOR_SCALES.blues).toBeDefined();
      expect(COLOR_SCALES.blues.name).toBe("Blues");
      expect(COLOR_SCALES.blues.type).toBe("sequential");
    });

    test("should have diverging scales", () => {
      expect(COLOR_SCALES.rdBu).toBeDefined();
      expect(COLOR_SCALES.rdBu.type).toBe("diverging");
    });
  });
});

describe("calculateBreaks", () => {
  const values = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100];

  test("should return correct number of breaks with quantile method", () => {
    const breaks = calculateBreaks(values, 5, "quantile");
    expect(breaks.length).toBeGreaterThanOrEqual(2);
    expect(breaks.length).toBeLessThanOrEqual(6);
  });

  test("should return correct number of breaks with equalInterval method", () => {
    const breaks = calculateBreaks(values, 5, "equalInterval");
    expect(breaks).toHaveLength(6);
  });

  test("should return correct number of breaks with natural method", () => {
    const breaks = calculateBreaks(values, 5, "natural");
    expect(breaks.length).toBeGreaterThanOrEqual(2);
  });

  test("should include min and max values", () => {
    const breaks = calculateBreaks(values, 5, "quantile");
    expect(breaks[0]).toBe(10);
    expect(breaks[breaks.length - 1]).toBe(100);
  });

  test("should handle single value array", () => {
    const breaks = calculateBreaks([42], 5, "quantile");
    expect(breaks).toEqual([42, 42]);
  });

  test("should handle empty array", () => {
    const breaks = calculateBreaks([], 5, "quantile");
    expect(breaks).toHaveLength(0);
  });

  test("should handle duplicate values", () => {
    const breaks = calculateBreaks([5, 5, 5, 5, 5], 5, "quantile");
    expect(breaks).toBeDefined();
    expect(breaks[0]).toBe(5);
    expect(breaks[breaks.length - 1]).toBe(5);
  });

  test("should produce sorted breaks", () => {
    const breaks = calculateBreaks([100, 1, 50, 25, 75, 10, 90], 5, "quantile");
    for (let i = 1; i < breaks.length; i++) {
      expect(breaks[i]).toBeGreaterThanOrEqual(breaks[i - 1]);
    }
  });

  describe("equalInterval method", () => {
    test("should create equal intervals", () => {
      // Need enough values to create 5 classes
      const breaks = calculateBreaks([0, 20, 40, 60, 80, 100], 5, "equalInterval");
      expect(breaks[0]).toBe(0);
      expect(breaks[breaks.length - 1]).toBe(100);
      // Check that intervals are approximately equal
      const interval = breaks[1] - breaks[0];
      expect(interval).toBeCloseTo(20, 5);
    });

    test("should handle negative values", () => {
      const breaks = calculateBreaks([-50, -25, 0, 25, 50], 5, "equalInterval");
      expect(breaks[0]).toBe(-50);
      expect(breaks[breaks.length - 1]).toBe(50);
    });
  });

  describe("natural method", () => {
    test("should return breaks for clustered data", () => {
      // Data with natural clusters
      const clusteredData = [1, 2, 3, 10, 11, 12, 50, 51, 52];
      const breaks = calculateBreaks(clusteredData, 3, "natural");
      expect(breaks).toBeDefined();
      expect(breaks.length).toBeGreaterThan(0);
    });

    test("should fall back gracefully for small datasets", () => {
      const breaks = calculateBreaks([1, 2, 3], 5, "natural");
      expect(breaks).toBeDefined();
      expect(breaks.length).toBeGreaterThan(0);
    });
  });
});

describe("getColorForValue", () => {
  const breaks = [0, 25, 50, 75, 100];
  const colors = ["#fee5d9", "#fcae91", "#fb6a4a", "#de2d26", "#a50f15"];

  test("should return first color for values at or below first break", () => {
    const color = getColorForValue(0, breaks, colors);
    expect(color).toBe(colors[0]);
  });

  test("should return last color for values at last break", () => {
    const color = getColorForValue(100, breaks, colors);
    expect(colors).toContain(color);
  });

  test("should return appropriate color for middle values", () => {
    const color = getColorForValue(30, breaks, colors);
    expect(colors).toContain(color);
  });

  test("should handle exact break values", () => {
    const color = getColorForValue(50, breaks, colors);
    expect(colors).toContain(color);
  });

  test("should handle values below range", () => {
    const color = getColorForValue(-10, breaks, colors);
    expect(color).toBe(colors[0]);
  });

  test("should handle values above range", () => {
    const color = getColorForValue(150, breaks, colors);
    expect(color).toBe(colors[colors.length - 1]);
  });

  test("should handle empty breaks array", () => {
    const color = getColorForValue(50, [], colors);
    expect(color).toBe(colors[0]);
  });

  test("should handle NaN value", () => {
    const color = getColorForValue(NaN, breaks, colors);
    expect(color).toBe("#ccc"); // Default color
  });

  test("should handle Infinity value", () => {
    const color = getColorForValue(Infinity, breaks, colors);
    expect(color).toBe("#ccc"); // Default color
  });

  test("should handle empty colors array", () => {
    const color = getColorForValue(50, breaks, []);
    expect(color).toBe("#ccc"); // Default color
  });
});

describe("generateLegendItems", () => {
  const breaks = [0, 50, 100];
  const colors = ["#fee5d9", "#a50f15"];

  test("should generate correct number of legend items", () => {
    const items = generateLegendItems(breaks, colors);
    expect(items).toHaveLength(2);
  });

  test("should include color in each item", () => {
    const items = generateLegendItems(breaks, colors);
    expect(items[0].color).toBe("#fee5d9");
    expect(items[1].color).toBe("#a50f15");
  });

  test("should include min and max in each item", () => {
    const items = generateLegendItems(breaks, colors);
    expect(items[0].min).toBe(0);
    expect(items[0].max).toBe(50);
    expect(items[1].min).toBe(50);
    expect(items[1].max).toBe(100);
  });

  test("should generate label for each item", () => {
    const items = generateLegendItems(breaks, colors);
    expect(items[0].label).toBeDefined();
    expect(items[0].label).toContain("0");
    expect(items[0].label).toContain("50");
  });

  test("should handle empty breaks", () => {
    const items = generateLegendItems([], colors);
    expect(items).toHaveLength(0);
  });

  test("should handle single break", () => {
    const items = generateLegendItems([50], colors);
    expect(items).toHaveLength(0);
  });

  test("should use custom format function", () => {
    const items = generateLegendItems(breaks, colors, (n) => `$${n}`);
    expect(items[0].label).toContain("$0");
    expect(items[0].label).toContain("$50");
  });
});

describe("extractNumericValues", () => {
  const sampleGeoJSON: GeoJSON.FeatureCollection = {
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        properties: { population: 1000, name: "A", value: 10.5 },
        geometry: { type: "Point", coordinates: [0, 0] },
      },
      {
        type: "Feature",
        properties: { population: 2000, name: "B", value: 20.5 },
        geometry: { type: "Point", coordinates: [1, 1] },
      },
      {
        type: "Feature",
        properties: { population: null, name: "C", value: "invalid" },
        geometry: { type: "Point", coordinates: [2, 2] },
      },
    ],
  };

  test("should extract numeric values for valid attribute", () => {
    const values = extractNumericValues(sampleGeoJSON, "population");
    expect(values).toEqual([1000, 2000]);
  });

  test("should filter out non-numeric values", () => {
    const values = extractNumericValues(sampleGeoJSON, "value");
    expect(values).toEqual([10.5, 20.5]);
  });

  test("should return empty array for non-existent attribute", () => {
    const values = extractNumericValues(sampleGeoJSON, "nonexistent");
    expect(values).toEqual([]);
  });

  test("should return empty array for string-only attribute", () => {
    const values = extractNumericValues(sampleGeoJSON, "name");
    expect(values).toEqual([]);
  });

  test("should reject dangerous attribute names (__proto__)", () => {
    const values = extractNumericValues(sampleGeoJSON, "__proto__");
    expect(values).toEqual([]);
  });

  test("should reject dangerous attribute names (constructor)", () => {
    const values = extractNumericValues(sampleGeoJSON, "constructor");
    expect(values).toEqual([]);
  });

  test("should reject dangerous attribute names (prototype)", () => {
    const values = extractNumericValues(sampleGeoJSON, "prototype");
    expect(values).toEqual([]);
  });

  test("should handle empty feature collection", () => {
    const emptyGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [],
    };
    const values = extractNumericValues(emptyGeoJSON, "population");
    expect(values).toEqual([]);
  });

  test("should handle null properties", () => {
    const nullPropsGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: null,
          geometry: { type: "Point", coordinates: [0, 0] },
        },
      ],
    };
    const values = extractNumericValues(nullPropsGeoJSON, "population");
    expect(values).toEqual([]);
  });

  test("should filter out NaN and Infinity", () => {
    const badValuesGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: { value: NaN },
          geometry: { type: "Point", coordinates: [0, 0] },
        },
        {
          type: "Feature",
          properties: { value: Infinity },
          geometry: { type: "Point", coordinates: [1, 1] },
        },
        {
          type: "Feature",
          properties: { value: 42 },
          geometry: { type: "Point", coordinates: [2, 2] },
        },
      ],
    };
    const values = extractNumericValues(badValuesGeoJSON, "value");
    expect(values).toEqual([42]);
  });
});

describe("detectNumericAttributes", () => {
  const sampleGeoJSON: GeoJSON.FeatureCollection = {
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        properties: { id: 1, population: 1000, name: "A", area: 50.5 },
        geometry: { type: "Point", coordinates: [0, 0] },
      },
      {
        type: "Feature",
        properties: { id: 2, population: 2000, name: "B", area: 75.3 },
        geometry: { type: "Point", coordinates: [1, 1] },
      },
    ],
  };

  test("should detect numeric attributes", () => {
    const attrs = detectNumericAttributes(sampleGeoJSON);
    expect(attrs).toContain("population");
    expect(attrs).toContain("area");
  });

  test("should exclude non-numeric attributes", () => {
    const attrs = detectNumericAttributes(sampleGeoJSON);
    expect(attrs).not.toContain("name");
  });

  test("should detect id as numeric if it is numeric", () => {
    // The function doesn't exclude 'id' by default - it detects any numeric attribute
    const attrs = detectNumericAttributes(sampleGeoJSON);
    expect(attrs).toContain("id");
  });

  test("should handle empty feature collection", () => {
    const emptyGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [],
    };
    const attrs = detectNumericAttributes(emptyGeoJSON);
    expect(attrs).toEqual([]);
  });

  test("should handle features with no properties", () => {
    const noPropsGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: null,
          geometry: { type: "Point", coordinates: [0, 0] },
        },
      ],
    };
    const attrs = detectNumericAttributes(noPropsGeoJSON);
    expect(attrs).toEqual([]);
  });
});

describe("analyzeGeometryTypes", () => {
  test("should detect point geometry", () => {
    const pointGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: {},
          geometry: { type: "Point", coordinates: [0, 0] },
        },
      ],
    };
    const result = analyzeGeometryTypes(pointGeoJSON);
    expect(result.hasPoints).toBe(true);
    expect(result.pointCount).toBe(1);
    expect(result.hasPolygons).toBe(false);
    expect(result.hasLines).toBe(false);
  });

  test("should detect polygon geometry", () => {
    const polygonGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: {},
          geometry: {
            type: "Polygon",
            coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
          },
        },
      ],
    };
    const result = analyzeGeometryTypes(polygonGeoJSON);
    expect(result.hasPolygons).toBe(true);
    expect(result.polygonCount).toBe(1);
    expect(result.hasPoints).toBe(false);
  });

  test("should detect line geometry", () => {
    const lineGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: {},
          geometry: {
            type: "LineString",
            coordinates: [[0, 0], [1, 1]],
          },
        },
      ],
    };
    const result = analyzeGeometryTypes(lineGeoJSON);
    expect(result.hasLines).toBe(true);
    expect(result.lineCount).toBe(1);
  });

  test("should detect MultiPoint geometry", () => {
    const multiPointGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: {},
          geometry: { type: "MultiPoint", coordinates: [[0, 0], [1, 1]] },
        },
      ],
    };
    const result = analyzeGeometryTypes(multiPointGeoJSON);
    expect(result.hasPoints).toBe(true);
    expect(result.pointCount).toBe(1);
  });

  test("should detect MultiPolygon geometry", () => {
    const multiPolygonGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: {},
          geometry: {
            type: "MultiPolygon",
            coordinates: [[[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]],
          },
        },
      ],
    };
    const result = analyzeGeometryTypes(multiPolygonGeoJSON);
    expect(result.hasPolygons).toBe(true);
    expect(result.polygonCount).toBe(1);
  });

  test("should handle mixed geometries", () => {
    const mixedGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: {},
          geometry: { type: "Point", coordinates: [0, 0] },
        },
        {
          type: "Feature",
          properties: {},
          geometry: {
            type: "Polygon",
            coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
          },
        },
        {
          type: "Feature",
          properties: {},
          geometry: { type: "LineString", coordinates: [[0, 0], [1, 1]] },
        },
      ],
    };
    const result = analyzeGeometryTypes(mixedGeoJSON);
    expect(result.hasPoints).toBe(true);
    expect(result.hasPolygons).toBe(true);
    expect(result.hasLines).toBe(true);
    expect(result.pointCount).toBe(1);
    expect(result.polygonCount).toBe(1);
    expect(result.lineCount).toBe(1);
  });

  test("should handle empty feature collection", () => {
    const emptyGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [],
    };
    const result = analyzeGeometryTypes(emptyGeoJSON);
    expect(result.hasPoints).toBe(false);
    expect(result.hasPolygons).toBe(false);
    expect(result.hasLines).toBe(false);
    expect(result.pointCount).toBe(0);
  });

  test("should handle null geometry", () => {
    const nullGeomGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: {},
          geometry: null as any,
        },
      ],
    };
    const result = analyzeGeometryTypes(nullGeomGeoJSON);
    expect(result.hasPoints).toBe(false);
    expect(result.pointCount).toBe(0);
  });
});

describe("formatLegendValue", () => {
  test("should format small whole numbers", () => {
    expect(formatLegendValue(100)).toBe("100");
    expect(formatLegendValue(999)).toBe("999");
  });

  test("should format thousands with K suffix", () => {
    // Function uses K/M abbreviations for large numbers
    const result = formatLegendValue(1000);
    expect(result).toMatch(/1.*K/i);
  });

  test("should format millions with M suffix", () => {
    const result = formatLegendValue(1000000);
    expect(result).toMatch(/1.*M/i);
  });

  test("should format decimals appropriately", () => {
    const result = formatLegendValue(10.5);
    expect(result).toMatch(/10\.5/);
  });

  test("should format small decimals", () => {
    const result = formatLegendValue(0.123456);
    expect(result.length).toBeLessThan(12);
  });

  test("should handle zero", () => {
    expect(formatLegendValue(0)).toBe("0");
  });

  test("should handle negative numbers", () => {
    const result = formatLegendValue(-1000);
    expect(result).toContain("-");
    // Uses K/M abbreviations
    expect(result).toMatch(/K/i);
  });
});

describe("detectTemporalAttributes", () => {
  test("should detect ISO date string attributes", () => {
    const dateGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: { id: 1, created_at: "2024-01-15T10:00:00Z", name: "A" },
          geometry: { type: "Point", coordinates: [0, 0] },
        },
        {
          type: "Feature",
          properties: { id: 2, created_at: "2024-01-16T14:30:00Z", name: "B" },
          geometry: { type: "Point", coordinates: [1, 1] },
        },
      ],
    };
    const attrs = detectTemporalAttributes(dateGeoJSON);
    expect(attrs).toContain("created_at");
    expect(attrs).not.toContain("name");
  });

  test("should detect Unix timestamp attributes", () => {
    const timestampGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: { id: 1, timestamp: 1705312800000, value: 100 },
          geometry: { type: "Point", coordinates: [0, 0] },
        },
        {
          type: "Feature",
          properties: { id: 2, timestamp: 1705399200000, value: 200 },
          geometry: { type: "Point", coordinates: [1, 1] },
        },
      ],
    };
    const attrs = detectTemporalAttributes(timestampGeoJSON);
    expect(attrs).toContain("timestamp");
    expect(attrs).not.toContain("value");
  });

  test("should detect YYYY-MM-DD format", () => {
    const dateGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: { event_date: "2024-01-15", name: "Event 1" },
          geometry: { type: "Point", coordinates: [0, 0] },
        },
        {
          type: "Feature",
          properties: { event_date: "2024-02-20", name: "Event 2" },
          geometry: { type: "Point", coordinates: [1, 1] },
        },
      ],
    };
    const attrs = detectTemporalAttributes(dateGeoJSON);
    expect(attrs).toContain("event_date");
  });

  test("should handle empty feature collection", () => {
    const emptyGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [],
    };
    const attrs = detectTemporalAttributes(emptyGeoJSON);
    expect(attrs).toEqual([]);
  });

  test("should handle features with no properties", () => {
    const noPropsGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: null,
          geometry: { type: "Point", coordinates: [0, 0] },
        },
      ],
    };
    const attrs = detectTemporalAttributes(noPropsGeoJSON);
    expect(attrs).toEqual([]);
  });

  test("should reject invalid date strings", () => {
    const invalidDateGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: { date_field: "not-a-date", name: "A" },
          geometry: { type: "Point", coordinates: [0, 0] },
        },
        {
          type: "Feature",
          properties: { date_field: "invalid", name: "B" },
          geometry: { type: "Point", coordinates: [1, 1] },
        },
      ],
    };
    const attrs = detectTemporalAttributes(invalidDateGeoJSON);
    expect(attrs).not.toContain("date_field");
  });

  test("should reject dangerous attribute names", () => {
    const dangerousGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: { __proto__: "2024-01-15", created: "2024-01-15" },
          geometry: { type: "Point", coordinates: [0, 0] },
        },
      ],
    };
    const attrs = detectTemporalAttributes(dangerousGeoJSON);
    expect(attrs).not.toContain("__proto__");
  });

  test("should require threshold percentage of valid temporal values", () => {
    const mixedGeoJSON: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: { maybe_date: "2024-01-15", name: "A" },
          geometry: { type: "Point", coordinates: [0, 0] },
        },
        {
          type: "Feature",
          properties: { maybe_date: "not-a-date", name: "B" },
          geometry: { type: "Point", coordinates: [1, 1] },
        },
        {
          type: "Feature",
          properties: { maybe_date: "also-invalid", name: "C" },
          geometry: { type: "Point", coordinates: [2, 2] },
        },
      ],
    };
    // Only 1/3 valid, below 50% threshold
    const attrs = detectTemporalAttributes(mixedGeoJSON);
    expect(attrs).not.toContain("maybe_date");
  });
});
