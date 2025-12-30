/**
 * Advanced Visualization Types
 * Type definitions for clustering, heatmaps, choropleth, and graduated symbols
 */

/** Supported visualization types for map rendering */
export type VisualizationType =
  | "default"
  | "cluster"
  | "heatmap"
  | "choropleth"
  | "graduated"
  | "temporal"
  | "extruded3d"
  | "3d-choropleth";

/** Color scale types for data-driven visualizations */
export type ColorScaleType = "sequential" | "diverging" | "categorical";

/** Classification methods for choropleth/graduated symbols */
export type ClassificationMethod =
  | "quantile"
  | "equalInterval"
  | "jenks"
  | "natural";

/** Basemap options */
export type BasemapType = "street" | "satellite" | "terrain";

/** Definition of a color scale */
export interface ColorScale {
  name: string;
  colors: readonly string[];
  type: ColorScaleType;
}

/** Individual legend item */
export interface LegendItem {
  color: string;
  label: string;
  min?: number;
  max?: number;
  count?: number;
}

/** Configuration for visualization rendering */
export interface VisualizationConfig {
  type: VisualizationType;
  attribute?: string;
  colorScale?: ColorScale;
  classificationMethod: ClassificationMethod;
  numClasses: number;
  // Heatmap specific
  radius?: number;
  blur?: number;
  maxZoom?: number;
  // Graduated symbols specific
  minSize?: number;
  maxSize?: number;
  // Temporal animation specific
  timeField?: string;
  playbackSpeed?: number;
  windowSize?: number;
  // 3D extrusion specific
  heightAttribute?: string;
  heightScale?: number;
  wireframe?: boolean;
}

/** Basemap configuration */
export interface BasemapConfig {
  id: BasemapType;
  name: string;
  url: string;
  attribution: string;
  maxZoom: number;
}

/** Props for cluster layer */
export interface ClusterLayerProps {
  data: GeoJSON.FeatureCollection;
  color?: string;
  onFeatureClick?: (feature: GeoJSON.Feature) => void;
}

/** Props for heatmap layer */
export interface HeatmapLayerProps {
  data: GeoJSON.FeatureCollection;
  radius?: number;
  blur?: number;
  maxZoom?: number;
  max?: number;
  gradient?: Record<number, string>;
  weightAttribute?: string;
}

/** Props for choropleth layer */
export interface ChoroplethLayerProps {
  data: GeoJSON.FeatureCollection;
  attribute: string;
  colorScale?: readonly string[];
  numClasses?: number;
  classificationMethod?: ClassificationMethod;
  onLegendChange?: (items: LegendItem[]) => void;
  onFeatureClick?: (feature: GeoJSON.Feature) => void;
}

/** Props for graduated symbol layer */
export interface GraduatedSymbolLayerProps {
  data: GeoJSON.FeatureCollection;
  attribute: string;
  minSize?: number;
  maxSize?: number;
  color?: string;
  onLegendChange?: (items: LegendItem[]) => void;
  onFeatureClick?: (feature: GeoJSON.Feature) => void;
}

/** Props for temporal animation layer */
export interface TemporalLayerProps {
  data: GeoJSON.FeatureCollection;
  timeField: string;
  playbackSpeed?: number;
  windowSize?: number;
  color?: string;
  autoPlay?: boolean;
  onTimeChange?: (time: Date) => void;
  onFeatureClick?: (feature: GeoJSON.Feature) => void;
}

/** Available data attributes detected from GeoJSON */
export interface DataAttributes {
  numeric: string[];
  categorical: string[];
  all: string[];
}

/** Geometry type detection result */
export interface GeometryInfo {
  hasPoints: boolean;
  hasPolygons: boolean;
  hasLines: boolean;
  featureCount: number;
  primaryType: "Point" | "Polygon" | "LineString" | "Mixed" | "None";
}
