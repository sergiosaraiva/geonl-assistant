"use client";

/**
 * Extruded3DChoropleth
 * Combines 3D polygon extrusion with choropleth color classification.
 * Height represents one attribute, color represents another (or the same).
 */

import { useMemo, useEffect } from "react";
import type { Feature, FeatureCollection } from "geojson";
import type { LegendItem } from "@/types/visualization";
import type { Extruded3DChoroplethProps } from "@/types/visualization3d";
import {
  calculateBreaks,
  extractNumericValues,
  generateLegendItems,
  formatLegendValue,
  SEQUENTIAL_PALETTES,
} from "../../utils/colorScales";

// Type for deck.gl PickingInfo
interface PickingInfo {
  x: number;
  y: number;
  object?: Feature;
}

interface Extruded3DChoroplethConfig {
  GeoJsonLayerClass: any;
  props: Extruded3DChoroplethProps;
}

/**
 * Creates a deck.gl GeoJsonLayer configured for 3D choropleth visualization.
 */
export function createExtruded3DChoropleth({
  GeoJsonLayerClass,
  props,
}: Extruded3DChoroplethConfig) {
  const {
    id,
    data,
    visible = true,
    opacity = 0.8,
    pickable = true,
    autoHighlight = true,
    heightAttribute,
    colorAttribute,
    heightScale = 1,
    colorScale = SEQUENTIAL_PALETTES.viridis,
    classificationMethod = "quantile",
    numClasses = 5,
    wireframe = false,
    onLegendChange,
    onFeatureClick,
    onHover,
    onClick,
  } = props;

  // Calculate color breaks
  const colorValues = extractNumericValues(data, colorAttribute);
  const colorBreaks = calculateBreaks(colorValues, numClasses, classificationMethod);

  // Calculate height statistics
  const heightValues = extractNumericValues(data, heightAttribute);
  const maxHeight = heightValues.length > 0 ? Math.max(...heightValues) : 1;

  // Generate legend
  const legendItems = generateLegendItems(colorBreaks, colorScale, formatLegendValue);

  // Color lookup function with class breaks
  const getColorForFeature = (feature: Feature): [number, number, number, number] => {
    const value = feature.properties?.[colorAttribute];
    if (value === undefined || value === null || typeof value !== "number") {
      return [128, 128, 128, 200]; // Gray for missing values
    }

    // Find the appropriate class
    for (let i = 0; i < colorBreaks.length - 1; i++) {
      if (value <= colorBreaks[i + 1]) {
        const hexColor = colorScale[Math.min(i, colorScale.length - 1)];
        return hexToRgba(hexColor, 200);
      }
    }

    // Default to last color
    return hexToRgba(colorScale[colorScale.length - 1], 200);
  };

  // Height function
  const getElevation = (feature: Feature): number => {
    const value = feature.properties?.[heightAttribute];
    if (value === undefined || value === null || typeof value !== "number") {
      return 0;
    }
    return value * heightScale;
  };

  // Handle click with custom callback
  const handleClick = (info: any) => {
    if (info.object && onFeatureClick) {
      onFeatureClick(info.object);
    }
    onClick?.(info);
  };

  return {
    layer: new GeoJsonLayerClass({
      id,
      data,
      visible,
      opacity,
      pickable,
      stroked: true,
      filled: true,
      extruded: true,
      wireframe,
      // Styling
      getFillColor: getColorForFeature as (f: unknown) => [number, number, number, number],
      getLineColor: [255, 255, 255, 100],
      getLineWidth: 2,
      lineWidthMinPixels: 1,
      // Extrusion
      getElevation: getElevation as (f: unknown) => number,
      elevationScale: 1,
      // Material for realistic 3D lighting
      material: {
        ambient: 0.35,
        diffuse: 0.6,
        shininess: 32,
        specularColor: [60, 64, 70],
      },
      // Interaction
      autoHighlight,
      highlightColor: [255, 255, 0, 100],
      onHover,
      onClick: handleClick,
      // Update triggers
      updateTriggers: {
        getFillColor: [colorAttribute, colorBreaks, colorScale],
        getElevation: [heightAttribute, heightScale],
      },
    }),
    legendItems,
    colorBreaks,
    heightStats: {
      max: maxHeight,
      scale: heightScale,
    },
  };
}

/**
 * Hook to create an extruded 3D choropleth layer with memoization.
 */
export function useExtruded3DChoropleth(
  GeoJsonLayerClass: any,
  data: FeatureCollection | null,
  options: {
    id?: string;
    visible?: boolean;
    opacity?: number;
    pickable?: boolean;
    autoHighlight?: boolean;
    heightAttribute: string;
    colorAttribute: string;
    heightScale?: number;
    colorScale?: readonly string[];
    classificationMethod?: "quantile" | "equalInterval" | "natural";
    numClasses?: number;
    wireframe?: boolean;
    onLegendChange?: (items: LegendItem[]) => void;
    onFeatureClick?: (feature: Feature) => void;
    onHover?: (info: any) => void;
    onClick?: (info: any) => void;
  }
) {
  const {
    id = "extruded-3d-choropleth",
    visible = true,
    opacity = 0.8,
    pickable = true,
    autoHighlight = true,
    heightAttribute,
    colorAttribute,
    heightScale = 1,
    colorScale = SEQUENTIAL_PALETTES.viridis,
    classificationMethod = "quantile",
    numClasses = 5,
    wireframe = false,
    onLegendChange,
    onFeatureClick,
    onHover,
    onClick,
  } = options;

  const result = useMemo(() => {
    if (!GeoJsonLayerClass || !data?.features?.length) {
      return { layer: null, legendItems: [], colorBreaks: [], heightStats: null };
    }

    return createExtruded3DChoropleth({
      GeoJsonLayerClass,
      props: {
        id,
        data,
        visible,
        opacity,
        pickable,
        autoHighlight,
        heightAttribute,
        colorAttribute,
        heightScale,
        colorScale,
        classificationMethod,
        numClasses,
        wireframe,
        onLegendChange,
        onFeatureClick,
        onHover,
        onClick,
      },
    });
  }, [
    GeoJsonLayerClass,
    data,
    id,
    visible,
    opacity,
    pickable,
    autoHighlight,
    heightAttribute,
    colorAttribute,
    heightScale,
    colorScale,
    classificationMethod,
    numClasses,
    wireframe,
    onLegendChange,
    onFeatureClick,
    onHover,
    onClick,
  ]);

  // Notify parent of legend changes
  useEffect(() => {
    if (onLegendChange && result.legendItems.length > 0) {
      onLegendChange(result.legendItems);
    }
  }, [result.legendItems, onLegendChange]);

  return result;
}

/**
 * Convert hex color to RGBA tuple
 */
export function hexToRgba(hex: string, alpha: number = 255): [number, number, number, number] {
  // Remove # if present
  const cleanHex = hex.replace("#", "");

  // Parse RGB values
  const r = parseInt(cleanHex.substring(0, 2), 16);
  const g = parseInt(cleanHex.substring(2, 4), 16);
  const b = parseInt(cleanHex.substring(4, 6), 16);

  return [r, g, b, alpha];
}

/**
 * Color scale presets for 3D visualization
 */
export const CHOROPLETH_3D_PRESETS = {
  // Height-based (single color, intensity varies)
  population: {
    colorScale: SEQUENTIAL_PALETTES.ylOrRd,
    description: "Yellow to Red - good for population/density",
  },
  // Value-based (blue intensity)
  economic: {
    colorScale: SEQUENTIAL_PALETTES.blues,
    description: "Blues - good for economic/financial data",
  },
  // Environmental
  environmental: {
    colorScale: SEQUENTIAL_PALETTES.greens,
    description: "Greens - good for environmental/nature data",
  },
  // Colorblind-safe
  accessible: {
    colorScale: SEQUENTIAL_PALETTES.viridis,
    description: "Viridis - colorblind safe, perceptually uniform",
  },
  // Heat intensity
  heat: {
    colorScale: SEQUENTIAL_PALETTES.plasma,
    description: "Plasma - high contrast for heat/intensity",
  },
} as const;

export default createExtruded3DChoropleth;
