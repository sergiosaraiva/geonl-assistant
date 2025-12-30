/**
 * Color Scale Utilities
 * Provides color palettes, classification methods, and utility functions
 * for data-driven map visualizations.
 */

import type {
  ColorScale,
  ClassificationMethod,
  LegendItem,
} from "@/types/visualization";

// ============================================================================
// Color Palettes
// ============================================================================

/** Sequential color palettes - for ordered data (low to high) */
export const SEQUENTIAL_PALETTES: Record<string, readonly string[]> = {
  // Blues - good for single-hue sequential
  blues: ["#eff3ff", "#bdd7e7", "#6baed6", "#3182bd", "#08519c"] as const,

  // Greens - nature/environment themes
  greens: ["#edf8e9", "#bae4b3", "#74c476", "#31a354", "#006d2c"] as const,

  // YlOrRd - Yellow-Orange-Red, high visibility
  ylOrRd: ["#ffffcc", "#ffeda0", "#feb24c", "#f03b20", "#bd0026"] as const,

  // Viridis - colorblind-safe, perceptually uniform
  viridis: ["#fde725", "#5ec962", "#21918c", "#3b528b", "#440154"] as const,

  // Plasma - colorblind-safe alternative
  plasma: ["#f0f921", "#fca636", "#e16462", "#b12a90", "#0d0887"] as const,

  // Cividis - colorblind-safe, optimized for CVD
  cividis: ["#00204d", "#414d6b", "#7c7b78", "#bcac6a", "#ffea46"] as const,
} as const;

/** Diverging color palettes - for data with a meaningful midpoint */
export const DIVERGING_PALETTES: Record<string, readonly string[]> = {
  // Red-Blue - classic diverging
  rdBu: [
    "#d73027",
    "#f46d43",
    "#fdae61",
    "#fee090",
    "#ffffbf",
    "#e0f3f8",
    "#abd9e9",
    "#74add1",
    "#4575b4",
  ] as const,

  // Brown-Teal
  brBG: [
    "#8c510a",
    "#bf812d",
    "#dfc27d",
    "#f6e8c3",
    "#f5f5f5",
    "#c7eae5",
    "#80cdc1",
    "#35978f",
    "#01665e",
  ] as const,

  // Purple-Green
  pRGn: [
    "#762a83",
    "#9970ab",
    "#c2a5cf",
    "#e7d4e8",
    "#f7f7f7",
    "#d9f0d3",
    "#a6dba0",
    "#5aae61",
    "#1b7837",
  ] as const,
} as const;

/** Categorical color palettes - for distinct categories */
export const CATEGORICAL_PALETTES: Record<string, readonly string[]> = {
  // Set1 - bold, distinct colors
  set1: [
    "#e41a1c",
    "#377eb8",
    "#4daf4a",
    "#984ea3",
    "#ff7f00",
    "#ffff33",
    "#a65628",
    "#f781bf",
  ] as const,

  // Tableau10 - balanced, professional
  tableau10: [
    "#4e79a7",
    "#f28e2c",
    "#e15759",
    "#76b7b2",
    "#59a14f",
    "#edc949",
    "#af7aa1",
    "#ff9da7",
    "#9c755f",
    "#bab0ab",
  ] as const,

  // Pastel - softer tones
  pastel: [
    "#fbb4ae",
    "#b3cde3",
    "#ccebc5",
    "#decbe4",
    "#fed9a6",
    "#ffffcc",
    "#e5d8bd",
    "#fddaec",
  ] as const,
} as const;

/** Default color scale configurations */
export const COLOR_SCALES: Record<string, ColorScale> = {
  viridis: {
    name: "Viridis",
    colors: SEQUENTIAL_PALETTES.viridis,
    type: "sequential",
  },
  blues: {
    name: "Blues",
    colors: SEQUENTIAL_PALETTES.blues,
    type: "sequential",
  },
  ylOrRd: {
    name: "Yellow-Orange-Red",
    colors: SEQUENTIAL_PALETTES.ylOrRd,
    type: "sequential",
  },
  greens: {
    name: "Greens",
    colors: SEQUENTIAL_PALETTES.greens,
    type: "sequential",
  },
  plasma: {
    name: "Plasma",
    colors: SEQUENTIAL_PALETTES.plasma,
    type: "sequential",
  },
  cividis: {
    name: "Cividis (Colorblind Safe)",
    colors: SEQUENTIAL_PALETTES.cividis,
    type: "sequential",
  },
  rdBu: {
    name: "Red-Blue Diverging",
    colors: DIVERGING_PALETTES.rdBu,
    type: "diverging",
  },
  brBG: {
    name: "Brown-Teal Diverging",
    colors: DIVERGING_PALETTES.brBG,
    type: "diverging",
  },
} as const;

// ============================================================================
// Classification Methods
// ============================================================================

/**
 * Calculate class breaks using the specified classification method.
 * Returns an array of break points including min and max values.
 */
export function calculateBreaks(
  values: number[],
  numClasses: number,
  method: ClassificationMethod
): number[] {
  if (values.length === 0) return [];
  if (values.length === 1) return [values[0], values[0]];

  const sorted = [...values].sort((a, b) => a - b);
  const min = sorted[0];
  const max = sorted[sorted.length - 1];

  // Handle case where all values are the same
  if (min === max) {
    return [min, max];
  }

  // Clamp numClasses to valid range
  const effectiveClasses = Math.min(Math.max(numClasses, 2), sorted.length);

  switch (method) {
    case "equalInterval":
      return calculateEqualIntervalBreaks(min, max, effectiveClasses);
    case "quantile":
      return calculateQuantileBreaks(sorted, effectiveClasses);
    case "jenks":
    case "natural":
      return calculateNaturalBreaks(sorted, effectiveClasses);
    default:
      return calculateQuantileBreaks(sorted, effectiveClasses);
  }
}

/**
 * Equal interval classification - divides range into equal-sized classes.
 * Best for evenly distributed data.
 */
function calculateEqualIntervalBreaks(
  min: number,
  max: number,
  numClasses: number
): number[] {
  const step = (max - min) / numClasses;
  const breaks: number[] = [];

  for (let i = 0; i <= numClasses; i++) {
    breaks.push(min + step * i);
  }

  // Ensure max is exact
  breaks[breaks.length - 1] = max;
  return breaks;
}

/**
 * Quantile classification - each class has approximately equal number of features.
 * Best for skewed distributions.
 */
function calculateQuantileBreaks(
  sortedValues: number[],
  numClasses: number
): number[] {
  const breaks: number[] = [sortedValues[0]];

  for (let i = 1; i < numClasses; i++) {
    const idx = Math.floor((i / numClasses) * sortedValues.length);
    breaks.push(sortedValues[idx]);
  }

  breaks.push(sortedValues[sortedValues.length - 1]);

  // Remove duplicates while preserving order
  return Array.from(new Set(breaks));
}

/**
 * Natural breaks (Jenks) classification - minimizes within-class variance.
 * Best for naturally clustered data.
 * Simplified implementation using Fisher-Jenks algorithm approximation.
 */
function calculateNaturalBreaks(
  sortedValues: number[],
  numClasses: number
): number[] {
  const n = sortedValues.length;

  // For small datasets, fall back to quantiles
  if (n <= numClasses * 2) {
    return calculateQuantileBreaks(sortedValues, numClasses);
  }

  // Simplified Jenks: find gaps in the data
  const gaps: { index: number; gap: number }[] = [];
  for (let i = 1; i < n; i++) {
    gaps.push({
      index: i,
      gap: sortedValues[i] - sortedValues[i - 1],
    });
  }

  // Sort by gap size descending
  gaps.sort((a, b) => b.gap - a.gap);

  // Take the largest (numClasses - 1) gaps as break points
  const breakIndices = gaps
    .slice(0, numClasses - 1)
    .map((g) => g.index)
    .sort((a, b) => a - b);

  const breaks: number[] = [sortedValues[0]];
  breakIndices.forEach((idx) => {
    breaks.push(sortedValues[idx]);
  });
  breaks.push(sortedValues[n - 1]);

  return breaks;
}

// ============================================================================
// Utility Functions
// ============================================================================

/**
 * Get color for a value based on class breaks and color scale.
 * Handles edge cases: empty arrays, NaN/Infinity values.
 */
export function getColorForValue(
  value: number,
  breaks: number[],
  colors: readonly string[]
): string {
  const DEFAULT_COLOR = "#ccc";

  // Guard against non-finite values
  if (!isFinite(value)) return DEFAULT_COLOR;

  // Guard against empty colors array
  if (colors.length === 0) return DEFAULT_COLOR;
  if (breaks.length < 2) return colors[0];

  for (let i = 0; i < breaks.length - 1; i++) {
    if (value <= breaks[i + 1]) {
      const colorIndex = Math.min(i, colors.length - 1);
      return colors[colorIndex] ?? DEFAULT_COLOR;
    }
  }

  return colors[colors.length - 1] ?? DEFAULT_COLOR;
}

/**
 * Generate legend items from breaks and colors.
 */
export function generateLegendItems(
  breaks: number[],
  colors: readonly string[],
  formatValue: (n: number) => string = (n) => n.toLocaleString()
): LegendItem[] {
  if (breaks.length < 2) return [];

  const items: LegendItem[] = [];
  const numClasses = Math.min(breaks.length - 1, colors.length);

  for (let i = 0; i < numClasses; i++) {
    items.push({
      color: colors[i],
      label: `${formatValue(breaks[i])} - ${formatValue(breaks[i + 1])}`,
      min: breaks[i],
      max: breaks[i + 1],
    });
  }

  return items;
}

/** Dangerous property keys that could enable prototype pollution */
const DANGEROUS_KEYS = ["__proto__", "constructor", "prototype"] as const;

/**
 * Extract numeric values from GeoJSON features for a given attribute.
 * Filters out null, undefined, NaN values, and validates attribute name.
 */
export function extractNumericValues(
  data: GeoJSON.FeatureCollection,
  attribute: string
): number[] {
  // Validate attribute name against prototype pollution
  if (
    !attribute ||
    typeof attribute !== "string" ||
    DANGEROUS_KEYS.includes(attribute as (typeof DANGEROUS_KEYS)[number])
  ) {
    return [];
  }

  return data.features
    .map((f) => {
      if (
        f?.properties &&
        Object.prototype.hasOwnProperty.call(f.properties, attribute)
      ) {
        return f.properties[attribute];
      }
      return undefined;
    })
    .filter(
      (v): v is number => typeof v === "number" && !isNaN(v) && isFinite(v)
    );
}

/**
 * Detect numeric attributes in a GeoJSON feature collection.
 * Uses null-prototype object to prevent prototype pollution.
 */
export function detectNumericAttributes(
  data: GeoJSON.FeatureCollection
): string[] {
  if (!data?.features?.length) return [];

  // Use null prototype to prevent prototype pollution
  const attributeCounts: Record<string, number> = Object.create(null);
  const sampleSize = Math.min(data.features.length, 100);

  for (let i = 0; i < sampleSize; i++) {
    const feature = data.features[i];
    if (!feature?.properties) continue;

    // Iterate only own properties
    for (const key of Object.keys(feature.properties)) {
      // Skip dangerous keys
      if (DANGEROUS_KEYS.includes(key as (typeof DANGEROUS_KEYS)[number])) {
        continue;
      }

      if (!Object.prototype.hasOwnProperty.call(feature.properties, key)) {
        continue;
      }

      const value = feature.properties[key];
      if (typeof value === "number" && !isNaN(value) && isFinite(value)) {
        attributeCounts[key] = (attributeCounts[key] ?? 0) + 1;
      }
    }
  }

  // Return attributes that are numeric in at least 50% of sampled features
  const threshold = sampleSize * 0.5;
  return Object.entries(attributeCounts)
    .filter(([, count]) => count >= threshold)
    .map(([key]) => key)
    .sort();
}

/**
 * Format a number for display in legends.
 */
export function formatLegendValue(value: number): string {
  if (Math.abs(value) >= 1000000) {
    return (value / 1000000).toFixed(1) + "M";
  }
  if (Math.abs(value) >= 1000) {
    return (value / 1000).toFixed(1) + "K";
  }
  if (Number.isInteger(value)) {
    return value.toLocaleString();
  }
  return value.toFixed(2);
}

/**
 * Detect temporal/date attributes in a GeoJSON feature collection.
 * Returns attribute names that contain valid date/timestamp values.
 */
export function detectTemporalAttributes(
  data: GeoJSON.FeatureCollection
): string[] {
  if (!data?.features?.length) return [];

  // Use null prototype to prevent prototype pollution
  const attributeCounts: Record<string, number> = Object.create(null);
  const sampleSize = Math.min(data.features.length, 100);

  for (let i = 0; i < sampleSize; i++) {
    const feature = data.features[i];
    if (!feature?.properties) continue;

    for (const key of Object.keys(feature.properties)) {
      // Skip dangerous keys
      if (DANGEROUS_KEYS.includes(key as (typeof DANGEROUS_KEYS)[number])) {
        continue;
      }

      if (!Object.prototype.hasOwnProperty.call(feature.properties, key)) {
        continue;
      }

      const value = feature.properties[key];
      if (isValidTemporalValue(value)) {
        attributeCounts[key] = (attributeCounts[key] ?? 0) + 1;
      }
    }
  }

  // Return attributes that are temporal in at least 50% of sampled features
  const threshold = sampleSize * 0.5;
  return Object.entries(attributeCounts)
    .filter(([, count]) => count >= threshold)
    .map(([key]) => key)
    .sort();
}

/**
 * Check if a value is a valid temporal/date value.
 */
function isValidTemporalValue(value: unknown): boolean {
  if (value === null || value === undefined) return false;

  // Unix timestamp (number)
  if (typeof value === "number" && isFinite(value)) {
    // Check if it's a reasonable timestamp (after year 2000, before year 2100)
    const ms = value < 1e12 ? value * 1000 : value;
    return ms > 946684800000 && ms < 4102444800000;
  }

  // ISO date string
  if (typeof value === "string") {
    // Check for common date patterns
    const datePatterns = [
      /^\d{4}-\d{2}-\d{2}/, // YYYY-MM-DD
      /^\d{4}\/\d{2}\/\d{2}/, // YYYY/MM/DD
      /^\d{2}\/\d{2}\/\d{4}/, // MM/DD/YYYY
      /^\d{4}-\d{2}-\d{2}T/, // ISO 8601
    ];

    if (datePatterns.some((pattern) => pattern.test(value))) {
      const date = new Date(value);
      return !isNaN(date.getTime());
    }
  }

  return false;
}

/**
 * Analyze geometry types in a feature collection.
 * Handles null geometries and invalid features per GeoJSON spec.
 */
export function analyzeGeometryTypes(data: GeoJSON.FeatureCollection): {
  hasPoints: boolean;
  hasPolygons: boolean;
  hasLines: boolean;
  pointCount: number;
  polygonCount: number;
  lineCount: number;
} {
  // Guard against invalid input
  if (!data?.features || !Array.isArray(data.features)) {
    return {
      hasPoints: false,
      hasPolygons: false,
      hasLines: false,
      pointCount: 0,
      polygonCount: 0,
      lineCount: 0,
    };
  }

  let pointCount = 0;
  let polygonCount = 0;
  let lineCount = 0;

  data.features.forEach((f) => {
    // Skip null/undefined features and null geometries (per GeoJSON spec)
    if (!f || !f.geometry) return;

    const type = f.geometry.type;
    if (type === "Point" || type === "MultiPoint") {
      pointCount++;
    } else if (type === "Polygon" || type === "MultiPolygon") {
      polygonCount++;
    } else if (type === "LineString" || type === "MultiLineString") {
      lineCount++;
    }
  });

  return {
    hasPoints: pointCount > 0,
    hasPolygons: polygonCount > 0,
    hasLines: lineCount > 0,
    pointCount,
    polygonCount,
    lineCount,
  };
}
