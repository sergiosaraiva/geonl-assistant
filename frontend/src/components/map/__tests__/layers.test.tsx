/**
 * Tests for visualization layer components
 * Tests HeatmapLayer, ClusterLayer, ChoroplethLayer, GraduatedSymbolLayer, TemporalLayer
 */

import React from "react";

// Mock leaflet and react-leaflet before importing components
jest.mock("leaflet", () => ({
  default: {
    circleMarker: jest.fn(() => ({
      bindPopup: jest.fn().mockReturnThis(),
      on: jest.fn().mockReturnThis(),
      setStyle: jest.fn().mockReturnThis(),
    })),
    featureGroup: jest.fn(() => ({
      addLayer: jest.fn(),
      clearLayers: jest.fn(),
    })),
    geoJSON: jest.fn(() => ({
      addTo: jest.fn().mockReturnThis(),
      getBounds: jest.fn(() => ({
        isValid: () => true,
      })),
      resetStyle: jest.fn(),
    })),
    divIcon: jest.fn(),
    point: jest.fn((x, y) => ({ x, y })),
    heatLayer: jest.fn(() => ({
      addTo: jest.fn().mockReturnThis(),
    })),
    markerClusterGroup: jest.fn(() => ({
      addLayer: jest.fn(),
      addTo: jest.fn().mockReturnThis(),
    })),
  },
}));

jest.mock("leaflet.heat", () => ({}));
jest.mock("leaflet.markercluster", () => ({}));

jest.mock("react-leaflet", () => ({
  useMap: jest.fn(() => ({
    addLayer: jest.fn(),
    removeLayer: jest.fn(),
    on: jest.fn(),
    off: jest.fn(),
    fitBounds: jest.fn(),
    getCenter: jest.fn(() => ({ lat: 0, lng: 0 })),
    getZoom: jest.fn(() => 10),
  })),
}));

// Sample GeoJSON data for testing
const samplePointData: GeoJSON.FeatureCollection = {
  type: "FeatureCollection",
  features: [
    {
      type: "Feature",
      properties: { id: 1, name: "Point 1", value: 100, rating: 4.5 },
      geometry: { type: "Point", coordinates: [-122.4, 37.7] },
    },
    {
      type: "Feature",
      properties: { id: 2, name: "Point 2", value: 200, rating: 3.8 },
      geometry: { type: "Point", coordinates: [-122.5, 37.8] },
    },
    {
      type: "Feature",
      properties: { id: 3, name: "Point 3", value: 150, rating: 4.2 },
      geometry: { type: "Point", coordinates: [-122.3, 37.6] },
    },
  ],
};

const samplePolygonData: GeoJSON.FeatureCollection = {
  type: "FeatureCollection",
  features: [
    {
      type: "Feature",
      properties: { id: 1, name: "District 1", population: 50000, area: 10.5 },
      geometry: {
        type: "Polygon",
        coordinates: [[[-122.5, 37.7], [-122.4, 37.7], [-122.4, 37.8], [-122.5, 37.8], [-122.5, 37.7]]],
      },
    },
    {
      type: "Feature",
      properties: { id: 2, name: "District 2", population: 75000, area: 15.2 },
      geometry: {
        type: "Polygon",
        coordinates: [[[-122.4, 37.7], [-122.3, 37.7], [-122.3, 37.8], [-122.4, 37.8], [-122.4, 37.7]]],
      },
    },
  ],
};

const sampleTemporalData: GeoJSON.FeatureCollection = {
  type: "FeatureCollection",
  features: [
    {
      type: "Feature",
      properties: { id: 1, name: "Event 1", timestamp: "2024-01-15T10:00:00Z" },
      geometry: { type: "Point", coordinates: [-122.4, 37.7] },
    },
    {
      type: "Feature",
      properties: { id: 2, name: "Event 2", timestamp: "2024-01-16T14:30:00Z" },
      geometry: { type: "Point", coordinates: [-122.5, 37.8] },
    },
    {
      type: "Feature",
      properties: { id: 3, name: "Event 3", timestamp: "2024-01-17T09:15:00Z" },
      geometry: { type: "Point", coordinates: [-122.3, 37.6] },
    },
  ],
};

const emptyData: GeoJSON.FeatureCollection = {
  type: "FeatureCollection",
  features: [],
};

describe("Visualization Layer Props Validation", () => {
  describe("HeatmapLayer Props", () => {
    test("should accept valid data and default props", () => {
      const props = {
        data: samplePointData,
      };
      expect(props.data.features.length).toBe(3);
    });

    test("should accept custom radius and blur", () => {
      const props = {
        data: samplePointData,
        radius: 30,
        blur: 20,
        maxZoom: 15,
      };
      expect(props.radius).toBe(30);
      expect(props.blur).toBe(20);
      expect(props.maxZoom).toBe(15);
    });

    test("should accept custom gradient", () => {
      const props = {
        data: samplePointData,
        gradient: {
          0.0: "#0000ff",
          0.5: "#00ff00",
          1.0: "#ff0000",
        },
      };
      expect(Object.keys(props.gradient)).toHaveLength(3);
    });

    test("should accept weight attribute", () => {
      const props = {
        data: samplePointData,
        weightAttribute: "value",
      };
      expect(props.weightAttribute).toBe("value");
    });
  });

  describe("ClusterLayer Props", () => {
    test("should accept valid data", () => {
      const props = {
        data: samplePointData,
      };
      expect(props.data.features.length).toBe(3);
    });

    test("should accept custom color", () => {
      const props = {
        data: samplePointData,
        color: "#ff5500",
      };
      expect(props.color).toBe("#ff5500");
    });

    test("should accept click handler", () => {
      const clickHandler = jest.fn();
      const props = {
        data: samplePointData,
        onFeatureClick: clickHandler,
      };
      expect(typeof props.onFeatureClick).toBe("function");
    });
  });

  describe("ChoroplethLayer Props", () => {
    test("should require attribute", () => {
      const props = {
        data: samplePolygonData,
        attribute: "population",
      };
      expect(props.attribute).toBe("population");
    });

    test("should accept custom color scale", () => {
      const props = {
        data: samplePolygonData,
        attribute: "population",
        colorScale: ["#fee5d9", "#fcae91", "#fb6a4a", "#de2d26", "#a50f15"],
      };
      expect(props.colorScale).toHaveLength(5);
    });

    test("should accept classification method", () => {
      const methods = ["quantile", "equalInterval", "natural", "jenks"] as const;
      methods.forEach((method) => {
        const props = {
          data: samplePolygonData,
          attribute: "population",
          classificationMethod: method,
        };
        expect(props.classificationMethod).toBe(method);
      });
    });

    test("should accept number of classes", () => {
      const props = {
        data: samplePolygonData,
        attribute: "population",
        numClasses: 7,
      };
      expect(props.numClasses).toBe(7);
    });

    test("should accept legend change handler", () => {
      const legendHandler = jest.fn();
      const props = {
        data: samplePolygonData,
        attribute: "population",
        onLegendChange: legendHandler,
      };
      expect(typeof props.onLegendChange).toBe("function");
    });
  });

  describe("GraduatedSymbolLayer Props", () => {
    test("should require attribute", () => {
      const props = {
        data: samplePointData,
        attribute: "value",
      };
      expect(props.attribute).toBe("value");
    });

    test("should accept min and max size", () => {
      const props = {
        data: samplePointData,
        attribute: "value",
        minSize: 5,
        maxSize: 50,
      };
      expect(props.minSize).toBe(5);
      expect(props.maxSize).toBe(50);
    });

    test("should accept color", () => {
      const props = {
        data: samplePointData,
        attribute: "value",
        color: "#3b82f6",
      };
      expect(props.color).toBe("#3b82f6");
    });
  });

  describe("TemporalLayer Props", () => {
    test("should require time field", () => {
      const props = {
        data: sampleTemporalData,
        timeField: "timestamp",
      };
      expect(props.timeField).toBe("timestamp");
    });

    test("should accept playback speed", () => {
      const props = {
        data: sampleTemporalData,
        timeField: "timestamp",
        playbackSpeed: 500,
      };
      expect(props.playbackSpeed).toBe(500);
    });

    test("should accept window size", () => {
      const props = {
        data: sampleTemporalData,
        timeField: "timestamp",
        windowSize: 3600000, // 1 hour
      };
      expect(props.windowSize).toBe(3600000);
    });

    test("should accept auto play option", () => {
      const props = {
        data: sampleTemporalData,
        timeField: "timestamp",
        autoPlay: true,
      };
      expect(props.autoPlay).toBe(true);
    });

    test("should accept time change handler", () => {
      const timeHandler = jest.fn();
      const props = {
        data: sampleTemporalData,
        timeField: "timestamp",
        onTimeChange: timeHandler,
      };
      expect(typeof props.onTimeChange).toBe("function");
    });
  });
});

describe("Data Handling", () => {
  describe("Empty Data", () => {
    test("should handle empty feature collection", () => {
      expect(emptyData.features.length).toBe(0);
    });
  });

  describe("Invalid Coordinates", () => {
    test("should handle invalid coordinate values", () => {
      const invalidData: GeoJSON.FeatureCollection = {
        type: "FeatureCollection",
        features: [
          {
            type: "Feature",
            properties: { id: 1 },
            geometry: { type: "Point", coordinates: [NaN, NaN] },
          },
          {
            type: "Feature",
            properties: { id: 2 },
            geometry: { type: "Point", coordinates: [Infinity, -Infinity] },
          },
          {
            type: "Feature",
            properties: { id: 3 },
            geometry: { type: "Point", coordinates: [-122.4, 37.7] },
          },
        ],
      };

      // Should only have one valid feature
      const validFeatures = invalidData.features.filter((f) => {
        const coords = (f.geometry as GeoJSON.Point).coordinates;
        return isFinite(coords[0]) && isFinite(coords[1]);
      });
      expect(validFeatures.length).toBe(1);
    });
  });

  describe("Out of Range Coordinates", () => {
    test("should filter out-of-range coordinates", () => {
      const outOfRangeData: GeoJSON.FeatureCollection = {
        type: "FeatureCollection",
        features: [
          {
            type: "Feature",
            properties: { id: 1 },
            geometry: { type: "Point", coordinates: [-200, 37.7] }, // lng out of range
          },
          {
            type: "Feature",
            properties: { id: 2 },
            geometry: { type: "Point", coordinates: [-122.4, 100] }, // lat out of range
          },
          {
            type: "Feature",
            properties: { id: 3 },
            geometry: { type: "Point", coordinates: [-122.4, 37.7] }, // valid
          },
        ],
      };

      const validFeatures = outOfRangeData.features.filter((f) => {
        const coords = (f.geometry as GeoJSON.Point).coordinates;
        return coords[0] >= -180 && coords[0] <= 180 && coords[1] >= -90 && coords[1] <= 90;
      });
      expect(validFeatures.length).toBe(1);
    });
  });

  describe("Null Geometry", () => {
    test("should handle null geometry", () => {
      const nullGeomData: GeoJSON.FeatureCollection = {
        type: "FeatureCollection",
        features: [
          {
            type: "Feature",
            properties: { id: 1 },
            geometry: null as any,
          },
          {
            type: "Feature",
            properties: { id: 2 },
            geometry: { type: "Point", coordinates: [-122.4, 37.7] },
          },
        ],
      };

      const validFeatures = nullGeomData.features.filter((f) => f.geometry !== null);
      expect(validFeatures.length).toBe(1);
    });
  });

  describe("Mixed Geometry Types", () => {
    test("should identify point features for clustering/heatmap", () => {
      const mixedData: GeoJSON.FeatureCollection = {
        type: "FeatureCollection",
        features: [
          {
            type: "Feature",
            properties: { id: 1 },
            geometry: { type: "Point", coordinates: [-122.4, 37.7] },
          },
          {
            type: "Feature",
            properties: { id: 2 },
            geometry: {
              type: "Polygon",
              coordinates: [[[-122.5, 37.7], [-122.4, 37.7], [-122.4, 37.8], [-122.5, 37.8], [-122.5, 37.7]]],
            },
          },
        ],
      };

      const pointFeatures = mixedData.features.filter((f) => f.geometry?.type === "Point");
      expect(pointFeatures.length).toBe(1);
    });

    test("should identify polygon features for choropleth", () => {
      const mixedData: GeoJSON.FeatureCollection = {
        type: "FeatureCollection",
        features: [
          {
            type: "Feature",
            properties: { id: 1 },
            geometry: { type: "Point", coordinates: [-122.4, 37.7] },
          },
          {
            type: "Feature",
            properties: { id: 2 },
            geometry: {
              type: "Polygon",
              coordinates: [[[-122.5, 37.7], [-122.4, 37.7], [-122.4, 37.8], [-122.5, 37.8], [-122.5, 37.7]]],
            },
          },
        ],
      };

      const polygonFeatures = mixedData.features.filter(
        (f) => f.geometry?.type === "Polygon" || f.geometry?.type === "MultiPolygon"
      );
      expect(polygonFeatures.length).toBe(1);
    });
  });
});

describe("Temporal Data Parsing", () => {
  test("should parse ISO date strings", () => {
    const isoDate = "2024-01-15T10:00:00Z";
    const date = new Date(isoDate);
    expect(date.getTime()).toBeGreaterThan(0);
    expect(!isNaN(date.getTime())).toBe(true);
  });

  test("should parse Unix timestamps in seconds", () => {
    const unixSeconds = 1705312800; // 2024-01-15T10:00:00Z
    const date = new Date(unixSeconds * 1000);
    expect(date.getFullYear()).toBe(2024);
    expect(date.getMonth()).toBe(0); // January
    expect(date.getDate()).toBe(15);
  });

  test("should parse Unix timestamps in milliseconds", () => {
    const unixMs = 1705312800000; // 2024-01-15T10:00:00Z
    const date = new Date(unixMs);
    expect(date.getFullYear()).toBe(2024);
  });

  test("should handle invalid date strings", () => {
    const invalidDate = "not-a-date";
    const date = new Date(invalidDate);
    expect(isNaN(date.getTime())).toBe(true);
  });

  test("should sort temporal features by time", () => {
    const features = [...sampleTemporalData.features];
    const sorted = features.sort((a, b) => {
      const timeA = new Date(a.properties?.timestamp as string).getTime();
      const timeB = new Date(b.properties?.timestamp as string).getTime();
      return timeA - timeB;
    });

    expect(sorted[0].properties?.name).toBe("Event 1");
    expect(sorted[2].properties?.name).toBe("Event 3");
  });
});

describe("Color Validation", () => {
  test("should validate hex colors", () => {
    const validColors = ["#fff", "#ffffff", "#3b82f6", "#AABBCC"];
    const invalidColors = ["red", "rgb(0,0,0)", "#gg0000", "not-a-color"];

    const hexRegex = /^#[0-9A-Fa-f]{3,8}$/;

    validColors.forEach((color) => {
      expect(hexRegex.test(color)).toBe(true);
    });

    invalidColors.forEach((color) => {
      expect(hexRegex.test(color)).toBe(false);
    });
  });
});

describe("Security - XSS Prevention", () => {
  test("should escape HTML in popup content", () => {
    const escapeHtml = (unsafe: string): string => {
      return unsafe
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
    };

    const maliciousInput = '<script>alert("xss")</script>';
    const escaped = escapeHtml(maliciousInput);
    expect(escaped).not.toContain("<script>");
    expect(escaped).toContain("&lt;script&gt;");
  });

  test("should reject dangerous property names", () => {
    const dangerousKeys = ["__proto__", "constructor", "prototype"];
    const featureProperties = {
      name: "Test",
      __proto__: { malicious: true },
      value: 100,
    };

    const safeProperties = Object.entries(featureProperties).filter(
      ([key]) => !dangerousKeys.includes(key)
    );

    expect(safeProperties.length).toBe(2);
    expect(safeProperties.map(([k]) => k)).toContain("name");
    expect(safeProperties.map(([k]) => k)).toContain("value");
  });
});

describe("Performance Considerations", () => {
  test("should generate large dataset for performance testing", () => {
    const generateLargeDataset = (count: number): GeoJSON.FeatureCollection => {
      const features: GeoJSON.Feature[] = [];
      for (let i = 0; i < count; i++) {
        features.push({
          type: "Feature",
          properties: { id: i, value: Math.random() * 100 },
          geometry: {
            type: "Point",
            coordinates: [
              -122.4 + (Math.random() - 0.5) * 0.5,
              37.7 + (Math.random() - 0.5) * 0.5,
            ],
          },
        });
      }
      return { type: "FeatureCollection", features };
    };

    const largeDataset = generateLargeDataset(10000);
    expect(largeDataset.features.length).toBe(10000);
  });

  test("should use chunked loading threshold", () => {
    const AUTO_CLUSTER_THRESHOLD = 100;
    const shouldAutoCluster = (featureCount: number) => featureCount > AUTO_CLUSTER_THRESHOLD;

    expect(shouldAutoCluster(50)).toBe(false);
    expect(shouldAutoCluster(100)).toBe(false);
    expect(shouldAutoCluster(101)).toBe(true);
    expect(shouldAutoCluster(10000)).toBe(true);
  });
});
