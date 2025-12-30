/**
 * 3D Visualization Types
 * Type definitions for deck.gl 3D visualization components.
 */

import type { LegendItem } from "./visualization";

// Custom PickingInfo type to avoid deck.gl dependency at type level
interface PickingInfo {
  x: number;
  y: number;
  object?: unknown;
  layer?: { id: string };
}

/** View state for 3D map (deck.gl/MapLibre) */
export interface ViewState3D {
  longitude: number;
  latitude: number;
  zoom: number;
  pitch: number; // 0-60 degrees
  bearing: number; // 0-360 degrees
  transitionDuration?: number;
  transitionInterpolator?: unknown;
}

/** Configuration for 3D extrusion */
export interface ExtrusionConfig {
  heightAttribute: string | undefined;
  heightScale: number;
  colorAttribute: string | undefined;
  baseHeight: number;
  maxHeight: number;
  wireframe: boolean;
}

/** Default extrusion configuration */
export const DEFAULT_EXTRUSION_CONFIG: ExtrusionConfig = {
  heightAttribute: undefined,
  heightScale: 1,
  colorAttribute: undefined,
  baseHeight: 0,
  maxHeight: 1000,
  wireframe: false,
};

/** Default 3D view state */
export const DEFAULT_VIEW_STATE_3D: ViewState3D = {
  longitude: -122.4,
  latitude: 37.8,
  zoom: 11,
  pitch: 45,
  bearing: 0,
  transitionDuration: 0,
};

/** Base props for all deck.gl layers */
export interface DeckLayerBaseProps {
  id: string;
  data: GeoJSON.FeatureCollection;
  visible?: boolean;
  opacity?: number;
  pickable?: boolean;
  autoHighlight?: boolean;
  onHover?: (info: PickingInfo) => void;
  onClick?: (info: PickingInfo) => void;
}

/** Props for extruded polygon layer */
export interface ExtrudedPolygonLayerProps extends DeckLayerBaseProps {
  heightAttribute?: string;
  heightScale?: number;
  fillColor?: [number, number, number, number] | ((feature: GeoJSON.Feature) => [number, number, number, number]);
  lineColor?: [number, number, number, number];
  lineWidth?: number;
  extruded?: boolean;
  wireframe?: boolean;
  material?: boolean | object;
}

/** Props for 3D choropleth layer */
export interface Extruded3DChoroplethProps extends DeckLayerBaseProps {
  heightAttribute: string;
  colorAttribute: string;
  heightScale?: number;
  colorScale?: readonly string[];
  classificationMethod?: "quantile" | "equalInterval" | "natural";
  numClasses?: number;
  wireframe?: boolean;
  onLegendChange?: (items: LegendItem[]) => void;
  onFeatureClick?: (feature: GeoJSON.Feature) => void;
}

/** Props for MapView3D component */
export interface MapView3DProps {
  className?: string;
  initialViewState?: Partial<ViewState3D>;
  onViewStateChange?: (viewState: ViewState3D) => void;
}

/** MapLibre basemap styles */
export type MapLibreStyle = "streets" | "satellite" | "terrain" | "dark" | "light";

/** MapLibre style URLs (using free tile sources) */
export const MAPLIBRE_STYLES: Record<MapLibreStyle, string> = {
  streets: "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
  satellite: "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json", // No free satellite, use dark as fallback
  terrain: "https://basemaps.cartocdn.com/gl/voyager-gl-style/style.json",
  dark: "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
  light: "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
};

/** Orbit control settings */
export interface OrbitControlSettings {
  minZoom: number;
  maxZoom: number;
  minPitch: number;
  maxPitch: number;
  dragRotate: boolean;
  touchRotate: boolean;
  keyboard: boolean;
  doubleClickZoom: boolean;
  scrollZoom: boolean;
}

/** Default orbit control settings */
export const DEFAULT_ORBIT_CONTROLS: OrbitControlSettings = {
  minZoom: 1,
  maxZoom: 20,
  minPitch: 0,
  maxPitch: 60,
  dragRotate: true,
  touchRotate: true,
  keyboard: true,
  doubleClickZoom: true,
  scrollZoom: true,
};

/** Tooltip content for 3D features */
export interface Tooltip3D {
  x: number;
  y: number;
  object?: GeoJSON.Feature;
  layer?: { id: string };
}

/** 3D view capabilities detection result */
export interface WebGLCapabilities {
  supported: boolean;
  webgl2: boolean;
  maxTextureSize: number;
  vendor: string;
  renderer: string;
}

/**
 * Detect WebGL capabilities for 3D rendering
 */
export function detectWebGLCapabilities(): WebGLCapabilities {
  if (typeof window === "undefined") {
    return {
      supported: false,
      webgl2: false,
      maxTextureSize: 0,
      vendor: "",
      renderer: "",
    };
  }

  const canvas = document.createElement("canvas");
  const gl =
    (canvas.getContext("webgl2") as WebGL2RenderingContext | null) ||
    (canvas.getContext("webgl") as WebGLRenderingContext | null);

  if (!gl) {
    return {
      supported: false,
      webgl2: false,
      maxTextureSize: 0,
      vendor: "",
      renderer: "",
    };
  }

  const debugInfo = gl.getExtension("WEBGL_debug_renderer_info");

  return {
    supported: true,
    webgl2: gl instanceof WebGL2RenderingContext,
    maxTextureSize: gl.getParameter(gl.MAX_TEXTURE_SIZE) as number,
    vendor: debugInfo
      ? (gl.getParameter(debugInfo.UNMASKED_VENDOR_WEBGL) as string)
      : "Unknown",
    renderer: debugInfo
      ? (gl.getParameter(debugInfo.UNMASKED_RENDERER_WEBGL) as string)
      : "Unknown",
  };
}

/**
 * Convert Leaflet view state to deck.gl view state
 */
export function leafletToDeckViewState(
  center: [number, number], // [lat, lng]
  zoom: number,
  pitch: number = 45,
  bearing: number = 0
): ViewState3D {
  return {
    latitude: center[0],
    longitude: center[1],
    zoom: zoom,
    pitch,
    bearing,
    transitionDuration: 300,
  };
}

/**
 * Convert deck.gl view state to Leaflet-compatible state
 */
export function deckToLeafletViewState(viewState: ViewState3D): {
  center: [number, number];
  zoom: number;
} {
  return {
    center: [viewState.latitude, viewState.longitude],
    zoom: viewState.zoom,
  };
}
