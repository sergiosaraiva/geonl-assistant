"use client";

/**
 * ExtrudedPolygonLayer
 * Renders GeoJSON polygons as 3D extruded shapes using deck.gl GeoJsonLayer.
 * Height is determined by a configurable attribute.
 */

import { useMemo, useCallback } from "react";
import type { Feature, FeatureCollection, Geometry } from "geojson";
import type { ExtrudedPolygonLayerProps } from "@/types/visualization3d";

// GeoJsonLayer is passed from parent to avoid duplicate imports
interface ExtrudedPolygonLayerConfig {
  GeoJsonLayerClass: any;
  props: ExtrudedPolygonLayerProps;
}

/**
 * Creates a deck.gl GeoJsonLayer configured for 3D polygon extrusion.
 * Returns the layer instance to be used in DeckGL layers array.
 */
export function createExtrudedPolygonLayer({
  GeoJsonLayerClass,
  props,
}: ExtrudedPolygonLayerConfig) {
  const {
    id,
    data,
    visible = true,
    opacity = 0.8,
    pickable = true,
    autoHighlight = true,
    heightAttribute,
    heightScale = 1,
    fillColor = [100, 149, 237, 200],
    lineColor = [255, 255, 255, 100],
    lineWidth = 2,
    extruded = true,
    wireframe = false,
    material = true,
    onHover,
    onClick,
  } = props;

  // Get elevation from feature properties
  const getElevation = (feature: Feature): number => {
    if (!heightAttribute) return 0;
    const value = Number(feature.properties?.[heightAttribute]) || 0;
    return value * heightScale;
  };

  // Get fill color (can be static or function)
  const getFillColor =
    typeof fillColor === "function"
      ? fillColor
      : () => fillColor;

  return new GeoJsonLayerClass({
    id,
    data,
    visible,
    opacity,
    pickable,
    stroked: true,
    filled: true,
    extruded,
    wireframe,
    // Polygon styling
    getFillColor: getFillColor as (f: unknown) => [number, number, number, number],
    getLineColor: () => lineColor,
    getLineWidth: lineWidth,
    lineWidthMinPixels: 1,
    lineWidthMaxPixels: 5,
    // Extrusion
    getElevation: extruded ? (getElevation as (f: unknown) => number) : () => 0,
    elevationScale: 1,
    // Material for realistic 3D lighting
    material: material
      ? {
          ambient: 0.35,
          diffuse: 0.6,
          shininess: 32,
          specularColor: [60, 64, 70],
        }
      : false,
    // Interaction
    autoHighlight,
    highlightColor: [255, 255, 0, 100],
    onHover,
    onClick,
    // Update triggers for reactive updates
    updateTriggers: {
      getFillColor: [fillColor],
      getElevation: [heightAttribute, heightScale],
    },
  });
}

/**
 * Hook to create an extruded polygon layer with memoization.
 */
export function useExtrudedPolygonLayer(
  GeoJsonLayerClass: any,
  data: FeatureCollection | null,
  options: Omit<ExtrudedPolygonLayerProps, "id" | "data"> & { id?: string }
): any {
  const {
    id = "extruded-polygon-layer",
    visible = true,
    opacity = 0.8,
    pickable = true,
    autoHighlight = true,
    heightAttribute,
    heightScale = 1,
    fillColor = [100, 149, 237, 200],
    lineColor = [255, 255, 255, 100],
    lineWidth = 2,
    extruded = true,
    wireframe = false,
    material = true,
    onHover,
    onClick,
  } = options;

  return useMemo(() => {
    if (!GeoJsonLayerClass || !data?.features?.length) return null;

    return createExtrudedPolygonLayer({
      GeoJsonLayerClass,
      props: {
        id,
        data,
        visible,
        opacity,
        pickable,
        autoHighlight,
        heightAttribute,
        heightScale,
        fillColor,
        lineColor,
        lineWidth,
        extruded,
        wireframe,
        material,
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
    heightScale,
    fillColor,
    lineColor,
    lineWidth,
    extruded,
    wireframe,
    material,
    onHover,
    onClick,
  ]);
}

/**
 * Color presets for common layer types
 */
export const LAYER_COLORS: Record<string, [number, number, number, number]> = {
  park: [34, 197, 94, 200],
  restaurant: [245, 158, 11, 200],
  hospital: [239, 68, 68, 200],
  district: [59, 130, 246, 200],
  flood: [220, 38, 38, 200],
  default: [100, 149, 237, 200],
};

/**
 * Get color based on feature layer name
 */
export function getLayerBasedColor(
  feature: Feature
): [number, number, number, number] {
  const props = feature.properties || {};
  const layerName = (props.layer_name || props._layer || "").toLowerCase();

  if (layerName.includes("park")) return LAYER_COLORS.park;
  if (layerName.includes("restaurant")) return LAYER_COLORS.restaurant;
  if (layerName.includes("hospital")) return LAYER_COLORS.hospital;
  if (layerName.includes("district")) return LAYER_COLORS.district;
  if (layerName.includes("flood")) return LAYER_COLORS.flood;

  return LAYER_COLORS.default;
}

export default createExtrudedPolygonLayer;
