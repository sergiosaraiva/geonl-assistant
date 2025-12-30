/**
 * Performance tests for visualization components
 * Tests rendering performance with large datasets
 */

// Utility to generate large GeoJSON datasets
function generateLargePointDataset(count: number): GeoJSON.FeatureCollection {
  const features: GeoJSON.Feature[] = [];
  const centerLat = 37.7;
  const centerLng = -122.4;
  const spread = 0.5;

  for (let i = 0; i < count; i++) {
    features.push({
      type: "Feature",
      properties: {
        id: i,
        value: Math.random() * 100,
        weight: Math.random() * 10,
        rating: 1 + Math.random() * 4,
        timestamp: new Date(
          Date.now() - Math.random() * 365 * 24 * 60 * 60 * 1000
        ).toISOString(),
      },
      geometry: {
        type: "Point",
        coordinates: [
          centerLng + (Math.random() - 0.5) * spread,
          centerLat + (Math.random() - 0.5) * spread,
        ],
      },
    });
  }

  return { type: "FeatureCollection", features };
}

function generateLargePolygonDataset(count: number): GeoJSON.FeatureCollection {
  const features: GeoJSON.Feature[] = [];
  const gridSize = Math.ceil(Math.sqrt(count));
  const cellSize = 0.01;
  const startLat = 37.5;
  const startLng = -122.5;

  let featureCount = 0;
  for (let row = 0; row < gridSize && featureCount < count; row++) {
    for (let col = 0; col < gridSize && featureCount < count; col++) {
      const minLng = startLng + col * cellSize;
      const minLat = startLat + row * cellSize;
      const maxLng = minLng + cellSize;
      const maxLat = minLat + cellSize;

      features.push({
        type: "Feature",
        properties: {
          id: featureCount,
          population: Math.floor(Math.random() * 100000),
          area: Math.random() * 100,
          density: Math.random() * 1000,
        },
        geometry: {
          type: "Polygon",
          coordinates: [
            [
              [minLng, minLat],
              [maxLng, minLat],
              [maxLng, maxLat],
              [minLng, maxLat],
              [minLng, minLat],
            ],
          ],
        },
      });
      featureCount++;
    }
  }

  return { type: "FeatureCollection", features };
}

describe("Performance Tests - Dataset Generation", () => {
  describe("Large Point Dataset Generation", () => {
    test("should generate 1K points quickly", () => {
      const start = performance.now();
      const data = generateLargePointDataset(1000);
      const duration = performance.now() - start;

      expect(data.features.length).toBe(1000);
      expect(duration).toBeLessThan(100); // Should take less than 100ms
    });

    test("should generate 10K points", () => {
      const start = performance.now();
      const data = generateLargePointDataset(10000);
      const duration = performance.now() - start;

      expect(data.features.length).toBe(10000);
      expect(duration).toBeLessThan(500); // Should take less than 500ms
    });

    test("should generate 50K points", () => {
      const start = performance.now();
      const data = generateLargePointDataset(50000);
      const duration = performance.now() - start;

      expect(data.features.length).toBe(50000);
      expect(duration).toBeLessThan(2000); // Should take less than 2s
    });

    test("all generated points should have valid coordinates", () => {
      const data = generateLargePointDataset(1000);
      data.features.forEach((feature) => {
        const coords = (feature.geometry as GeoJSON.Point).coordinates;
        expect(coords[0]).toBeGreaterThanOrEqual(-180);
        expect(coords[0]).toBeLessThanOrEqual(180);
        expect(coords[1]).toBeGreaterThanOrEqual(-90);
        expect(coords[1]).toBeLessThanOrEqual(90);
        expect(isFinite(coords[0])).toBe(true);
        expect(isFinite(coords[1])).toBe(true);
      });
    });
  });

  describe("Large Polygon Dataset Generation", () => {
    test("should generate 100 polygons quickly", () => {
      const start = performance.now();
      const data = generateLargePolygonDataset(100);
      const duration = performance.now() - start;

      expect(data.features.length).toBe(100);
      expect(duration).toBeLessThan(50);
    });

    test("should generate 500 polygons", () => {
      const start = performance.now();
      const data = generateLargePolygonDataset(500);
      const duration = performance.now() - start;

      expect(data.features.length).toBe(500);
      expect(duration).toBeLessThan(200);
    });

    test("all generated polygons should be valid", () => {
      const data = generateLargePolygonDataset(100);
      data.features.forEach((feature) => {
        const coords = (feature.geometry as GeoJSON.Polygon).coordinates[0];
        // Polygon should be closed (first == last)
        expect(coords[0]).toEqual(coords[coords.length - 1]);
        // Polygon should have at least 4 points (triangle + closing point)
        expect(coords.length).toBeGreaterThanOrEqual(4);
      });
    });
  });
});

describe("Performance Tests - Data Processing", () => {
  describe("Coordinate Extraction Performance", () => {
    test("should extract coordinates from 10K points quickly", () => {
      const data = generateLargePointDataset(10000);

      const start = performance.now();
      const points: Array<[number, number]> = data.features
        .filter((f) => f.geometry?.type === "Point")
        .map((f) => {
          const coords = (f.geometry as GeoJSON.Point).coordinates;
          return [coords[1], coords[0]] as [number, number]; // [lat, lng] for Leaflet
        });
      const duration = performance.now() - start;

      expect(points.length).toBe(10000);
      expect(duration).toBeLessThan(50); // Should be very fast
    });
  });

  describe("Weighted Point Extraction Performance", () => {
    test("should extract weighted points from 10K features", () => {
      const data = generateLargePointDataset(10000);

      const start = performance.now();
      const weightedPoints: Array<[number, number, number]> = data.features
        .filter((f) => f.geometry?.type === "Point")
        .map((f) => {
          const coords = (f.geometry as GeoJSON.Point).coordinates;
          const weight = f.properties?.weight ?? 1;
          return [coords[1], coords[0], weight] as [number, number, number];
        });
      const duration = performance.now() - start;

      expect(weightedPoints.length).toBe(10000);
      expect(duration).toBeLessThan(100);
    });
  });

  describe("Numeric Value Extraction Performance", () => {
    test("should extract numeric values from 10K features", () => {
      const data = generateLargePointDataset(10000);
      const attribute = "value";

      const start = performance.now();
      const values = data.features
        .map((f) => f.properties?.[attribute])
        .filter((v): v is number => typeof v === "number" && isFinite(v));
      const duration = performance.now() - start;

      expect(values.length).toBe(10000);
      expect(duration).toBeLessThan(50);
    });
  });

  describe("Temporal Sorting Performance", () => {
    test("should sort 10K temporal features", () => {
      const data = generateLargePointDataset(10000);

      const start = performance.now();
      const sortedFeatures = [...data.features].sort((a, b) => {
        const timeA = new Date(a.properties?.timestamp as string).getTime();
        const timeB = new Date(b.properties?.timestamp as string).getTime();
        return timeA - timeB;
      });
      const duration = performance.now() - start;

      expect(sortedFeatures.length).toBe(10000);
      expect(duration).toBeLessThan(200); // Sorting with Date parsing
    });
  });

  describe("Classification Breaks Performance", () => {
    test("should calculate quantile breaks for 10K values", () => {
      const values: number[] = [];
      for (let i = 0; i < 10000; i++) {
        values.push(Math.random() * 1000);
      }

      const start = performance.now();
      const sorted = [...values].sort((a, b) => a - b);
      const numClasses = 5;
      const breaks: number[] = [sorted[0]];

      for (let i = 1; i < numClasses; i++) {
        const idx = Math.floor((i / numClasses) * sorted.length);
        breaks.push(sorted[idx]);
      }
      breaks.push(sorted[sorted.length - 1]);
      const duration = performance.now() - start;

      expect(breaks.length).toBe(numClasses + 1);
      expect(duration).toBeLessThan(50);
    });

    test("should calculate natural breaks for 10K values", () => {
      const values: number[] = [];
      for (let i = 0; i < 10000; i++) {
        values.push(Math.random() * 1000);
      }

      const start = performance.now();
      const sorted = [...values].sort((a, b) => a - b);

      // Simplified Jenks: find largest gaps
      const gaps: { index: number; gap: number }[] = [];
      for (let i = 1; i < sorted.length; i++) {
        gaps.push({ index: i, gap: sorted[i] - sorted[i - 1] });
      }
      gaps.sort((a, b) => b.gap - a.gap);

      const numClasses = 5;
      const breakIndices = gaps
        .slice(0, numClasses - 1)
        .map((g) => g.index)
        .sort((a, b) => a - b);

      const breaks: number[] = [sorted[0]];
      breakIndices.forEach((idx) => breaks.push(sorted[idx]));
      breaks.push(sorted[sorted.length - 1]);
      const duration = performance.now() - start;

      expect(breaks.length).toBeLessThanOrEqual(numClasses + 1);
      expect(duration).toBeLessThan(100);
    });
  });
});

describe("Performance Tests - Memory Efficiency", () => {
  describe("Feature Filtering", () => {
    test("should efficiently filter visible features by time window", () => {
      const data = generateLargePointDataset(10000);
      const now = Date.now();
      const windowSize = 30 * 24 * 60 * 60 * 1000; // 30 days
      const windowStart = now - windowSize;

      const start = performance.now();
      const visibleFeatures = data.features.filter((f) => {
        const timestamp = new Date(f.properties?.timestamp as string).getTime();
        return timestamp >= windowStart && timestamp <= now;
      });
      const duration = performance.now() - start;

      // Should filter reasonably quickly
      expect(duration).toBeLessThan(100);
      // Approximately 30/365 of features should be visible
      expect(visibleFeatures.length).toBeGreaterThan(0);
    });
  });

  describe("Bounds Calculation", () => {
    test("should calculate bounds for 10K points efficiently", () => {
      const data = generateLargePointDataset(10000);

      const start = performance.now();
      let minLat = Infinity,
        maxLat = -Infinity;
      let minLng = Infinity,
        maxLng = -Infinity;

      data.features.forEach((f) => {
        if (f.geometry?.type === "Point") {
          const [lng, lat] = (f.geometry as GeoJSON.Point).coordinates;
          minLat = Math.min(minLat, lat);
          maxLat = Math.max(maxLat, lat);
          minLng = Math.min(minLng, lng);
          maxLng = Math.max(maxLng, lng);
        }
      });
      const duration = performance.now() - start;

      expect(isFinite(minLat)).toBe(true);
      expect(isFinite(maxLat)).toBe(true);
      expect(duration).toBeLessThan(20);
    });
  });
});

describe("Performance Tests - Heatmap Specific", () => {
  test("should prepare 10K+ points for heatmap rendering", () => {
    const data = generateLargePointDataset(10000);
    const weightAttribute = "weight";

    const start = performance.now();

    // Extract points with intensity values (mimics HeatmapLayer logic)
    const points: Array<[number, number, number]> = [];
    let maxIntensity = 0;

    data.features.forEach((feature) => {
      if (!feature?.geometry) return;
      if (feature.geometry.type !== "Point") return;

      const [lng, lat] = (feature.geometry as GeoJSON.Point).coordinates;

      if (!isFinite(lng) || !isFinite(lat)) return;
      if (lat < -90 || lat > 90 || lng < -180 || lng > 180) return;

      let intensity = 1;
      if (feature.properties) {
        const weight = feature.properties[weightAttribute];
        if (typeof weight === "number" && isFinite(weight) && weight > 0) {
          intensity = weight;
        }
      }

      maxIntensity = Math.max(maxIntensity, intensity);
      points.push([lat, lng, intensity]);
    });

    // Normalize intensities
    const normalizedPoints =
      maxIntensity > 1
        ? points.map(
            ([lat, lng, intensity]) =>
              [lat, lng, intensity / maxIntensity] as [number, number, number]
          )
        : points;

    const duration = performance.now() - start;

    expect(normalizedPoints.length).toBe(10000);
    expect(duration).toBeLessThan(100); // Should complete in <100ms
  });

  test("should handle 50K points for heatmap", () => {
    const data = generateLargePointDataset(50000);

    const start = performance.now();
    const points: Array<[number, number, number]> = [];

    data.features.forEach((feature) => {
      if (feature.geometry?.type !== "Point") return;
      const [lng, lat] = (feature.geometry as GeoJSON.Point).coordinates;
      if (isFinite(lng) && isFinite(lat)) {
        points.push([lat, lng, 1]);
      }
    });

    const duration = performance.now() - start;

    expect(points.length).toBe(50000);
    expect(duration).toBeLessThan(200);
  });
});

describe("Performance Tests - Clustering Specific", () => {
  test("should prepare 10K points for clustering", () => {
    const data = generateLargePointDataset(10000);

    const start = performance.now();

    // Filter valid point features
    const validFeatures = data.features.filter((f) => {
      if (f.geometry?.type !== "Point") return false;
      const [lng, lat] = (f.geometry as GeoJSON.Point).coordinates;
      return (
        isFinite(lng) &&
        isFinite(lat) &&
        lat >= -90 &&
        lat <= 90 &&
        lng >= -180 &&
        lng <= 180
      );
    });

    const duration = performance.now() - start;

    expect(validFeatures.length).toBe(10000);
    expect(duration).toBeLessThan(50);
  });
});

describe("Performance Tests - Choropleth Specific", () => {
  test("should classify 500 polygons for choropleth", () => {
    const data = generateLargePolygonDataset(500);
    const attribute = "population";

    const start = performance.now();

    // Extract values
    const values = data.features
      .map((f) => f.properties?.[attribute])
      .filter((v): v is number => typeof v === "number" && isFinite(v))
      .sort((a, b) => a - b);

    // Calculate quantile breaks
    const numClasses = 5;
    const breaks: number[] = [values[0]];
    for (let i = 1; i < numClasses; i++) {
      const idx = Math.floor((i / numClasses) * values.length);
      breaks.push(values[idx]);
    }
    breaks.push(values[values.length - 1]);

    // Classify each feature
    const classified = data.features.map((f) => {
      const value = f.properties?.[attribute];
      if (typeof value !== "number") return 0;

      for (let i = 0; i < breaks.length - 1; i++) {
        if (value <= breaks[i + 1]) return i;
      }
      return breaks.length - 2;
    });

    const duration = performance.now() - start;

    expect(classified.length).toBe(500);
    expect(duration).toBeLessThan(50);
  });
});

// Export utilities for use in other tests
export { generateLargePointDataset, generateLargePolygonDataset };
