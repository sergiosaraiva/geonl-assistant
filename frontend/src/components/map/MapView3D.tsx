"use client";

/**
 * MapView3D Component
 * 3D map visualization using deck.gl with MapLibre GL JS basemap.
 * Supports extruded polygons, 3D choropleth, and orbit controls.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useAppStore } from "@/stores/appStore";
import type { FeatureCollection, Feature, Geometry } from "geojson";
import type { ViewState3D } from "@/types/visualization3d";
import type { LegendItem } from "@/types/visualization";
import { MAPLIBRE_STYLES, detectWebGLCapabilities } from "@/types/visualization3d";

// Dynamic deck.gl types - loaded at runtime
let DeckGL: any = null;
let GeoJsonLayer: any = null;
let MapView: any = null;

interface MapView3DProps {
  className?: string;
  data?: FeatureCollection | null;
  onFeatureClick?: (feature: Feature<Geometry>) => void;
  onLegendChange?: (items: LegendItem[]) => void;
}

// Tooltip component for hover
interface TooltipInfo {
  x: number;
  y: number;
  object?: Feature;
}

function Tooltip3D({ x, y, object }: TooltipInfo) {
  if (!object?.properties) return null;

  const excludeKeys = ["_layer", "geom", "geometry", "id", "__proto__"];
  const entries = Object.entries(object.properties).filter(
    ([key]) =>
      !excludeKeys.includes(key.toLowerCase()) &&
      Object.prototype.hasOwnProperty.call(object.properties, key)
  );

  if (entries.length === 0) return null;

  return (
    <div
      className="pointer-events-none absolute z-50 max-w-xs rounded bg-black/80 px-3 py-2 text-xs text-white shadow-lg"
      style={{ left: x + 10, top: y + 10 }}
    >
      <table className="w-full">
        <tbody>
          {entries.slice(0, 6).map(([key, value]) => (
            <tr key={key}>
              <td className="pr-2 capitalize text-gray-400">
                {escapeHtml(key.replace(/_/g, " "))}:
              </td>
              <td className="font-medium">
                {escapeHtml(value === null ? "N/A" : String(value))}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// Helper: escape HTML to prevent XSS
function escapeHtml(unsafe: string): string {
  return unsafe
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

// Inner component that runs only on client
function MapView3DInner({
  className,
  data,
  onFeatureClick,
}: MapView3DProps) {
  const {
    viewState3D,
    setViewState3D,
    extrusionConfig,
    visualizationConfig,
    basemap,
    setSelectedFeature,
  } = useAppStore();

  const [tooltip, setTooltip] = useState<TooltipInfo | null>(null);
  const [deckLoaded, setDeckLoaded] = useState(false);
  const isMountedRef = useRef(true);
  const deckRef = useRef<any>(null);

  // Dynamically load deck.gl modules
  useEffect(() => {
    let cancelled = false;

    async function loadDeck() {
      try {
        const [deckReact, deckLayers, deckCore] = await Promise.all([
          import("@deck.gl/react"),
          import("@deck.gl/layers"),
          import("@deck.gl/core"),
        ]);

        if (cancelled) return;

        DeckGL = deckReact.default;
        GeoJsonLayer = deckLayers.GeoJsonLayer;
        MapView = deckCore.MapView;

        if (isMountedRef.current) {
          setDeckLoaded(true);
        }
      } catch (err) {
        console.error("Failed to load deck.gl:", err);
      }
    }

    loadDeck();

    return () => {
      cancelled = true;
    };
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  // Get MapLibre style URL based on basemap selection
  const mapStyle = useMemo(() => {
    switch (basemap) {
      case "satellite":
        return MAPLIBRE_STYLES.dark;
      case "terrain":
        return MAPLIBRE_STYLES.terrain;
      default:
        return MAPLIBRE_STYLES.streets;
    }
  }, [basemap]);

  // Create fill color function based on visualization
  const getFillColor = useCallback(
    (feature: Feature): [number, number, number, number] => {
      const props = feature.properties || {};

      // Default color
      const defaultColor: [number, number, number, number] = [100, 149, 237, 200]; // Cornflower blue

      // Color by attribute if specified
      if (extrusionConfig.colorAttribute && props[extrusionConfig.colorAttribute] !== undefined) {
        // Simple color scale based on value - can be enhanced with classification
        const value = Number(props[extrusionConfig.colorAttribute]) || 0;
        // Map value to a blue-red gradient (simplified)
        const normalized = Math.min(1, Math.max(0, value / 100));
        return [
          Math.round(59 + normalized * 196), // 59 to 255
          Math.round(130 - normalized * 80), // 130 to 50
          Math.round(246 - normalized * 180), // 246 to 66
          200,
        ];
      }

      // Layer-based coloring
      const layerName = (props.layer_name || props._layer || "").toLowerCase();
      if (layerName.includes("park")) return [34, 197, 94, 200];
      if (layerName.includes("restaurant")) return [245, 158, 11, 200];
      if (layerName.includes("hospital")) return [239, 68, 68, 200];
      if (layerName.includes("district")) return [59, 130, 246, 200];
      if (layerName.includes("flood")) return [220, 38, 38, 200];

      return defaultColor;
    },
    [extrusionConfig.colorAttribute]
  );

  // Get elevation for extrusion
  const getElevation = useCallback(
    (feature: Feature): number => {
      if (!extrusionConfig.heightAttribute) return extrusionConfig.baseHeight;

      const props = feature.properties || {};
      const value = Number(props[extrusionConfig.heightAttribute]) || 0;

      return Math.min(
        extrusionConfig.baseHeight + value * extrusionConfig.heightScale,
        extrusionConfig.maxHeight
      );
    },
    [extrusionConfig]
  );

  // Handle view state changes
  const handleViewStateChange = useCallback(
    ({ viewState }: { viewState: any }) => {
      setViewState3D({
        longitude: viewState.longitude,
        latitude: viewState.latitude,
        zoom: viewState.zoom,
        pitch: viewState.pitch ?? 45,
        bearing: viewState.bearing ?? 0,
      });
    },
    [setViewState3D]
  );

  // Handle feature hover
  const handleHover = useCallback(
    (info: { x: number; y: number; object?: Feature }) => {
      if (info.object) {
        setTooltip({ x: info.x, y: info.y, object: info.object });
      } else {
        setTooltip(null);
      }
    },
    []
  );

  // Handle feature click
  const handleClick = useCallback(
    (info: { object?: Feature }) => {
      if (info.object) {
        setSelectedFeature(info.object as Feature<Geometry>);
        onFeatureClick?.(info.object as Feature<Geometry>);
      }
    },
    [setSelectedFeature, onFeatureClick]
  );

  // Build deck.gl layers
  const layers = useMemo(() => {
    if (!data?.features?.length || !GeoJsonLayer) return [];

    const shouldExtrude =
      visualizationConfig.type === "extruded3d" ||
      visualizationConfig.type === "3d-choropleth";

    return [
      new GeoJsonLayer({
        id: "geojson-3d-layer",
        data: data,
        pickable: true,
        stroked: true,
        filled: true,
        extruded: shouldExtrude,
        wireframe: extrusionConfig.wireframe,
        // Point styling
        pointType: "circle",
        getPointRadius: 100,
        pointRadiusMinPixels: 4,
        pointRadiusMaxPixels: 20,
        // Polygon styling
        getFillColor: getFillColor as (f: unknown) => [number, number, number, number],
        getLineColor: [255, 255, 255, 100],
        getLineWidth: 2,
        lineWidthMinPixels: 1,
        // Extrusion
        getElevation: shouldExtrude ? (getElevation as (f: unknown) => number) : 0,
        elevationScale: 1,
        // Material for 3D lighting
        material: shouldExtrude
          ? {
              ambient: 0.35,
              diffuse: 0.6,
              shininess: 32,
              specularColor: [60, 64, 70],
            }
          : false,
        // Interaction
        autoHighlight: true,
        highlightColor: [255, 255, 0, 100],
        onHover: handleHover,
        onClick: handleClick,
        // Updates
        updateTriggers: {
          getFillColor: [extrusionConfig.colorAttribute],
          getElevation: [
            extrusionConfig.heightAttribute,
            extrusionConfig.heightScale,
            extrusionConfig.baseHeight,
          ],
        },
      }),
    ];
  }, [
    data,
    visualizationConfig.type,
    extrusionConfig,
    getFillColor,
    getElevation,
    handleHover,
    handleClick,
  ]);

  // Show loading while deck.gl loads
  if (!deckLoaded || !DeckGL) {
    return (
      <div
        className={`flex h-full w-full items-center justify-center bg-muted ${className || ""}`}
      >
        <div className="text-muted-foreground">Loading 3D view...</div>
      </div>
    );
  }

  return (
    <div className={`relative h-full w-full ${className || ""}`}>
      <DeckGL
        ref={deckRef}
        initialViewState={viewState3D}
        controller={true}
        onViewStateChange={handleViewStateChange}
        layers={layers}
        views={MapView ? new MapView({ repeat: true }) : undefined}
        style={{ width: "100%", height: "100%" }}
      >
        {/* MapLibre basemap - dynamically imported */}
        <MapLibreBasemap mapStyle={mapStyle} />
      </DeckGL>

      {/* Tooltip on hover */}
      {tooltip && <Tooltip3D {...tooltip} />}

      {/* 3D navigation help */}
      <div className="absolute bottom-4 left-4 rounded bg-black/60 px-3 py-2 text-xs text-white">
        <div>Drag to pan | Scroll to zoom</div>
        <div>Right-drag or Ctrl+drag to rotate</div>
        <div>Shift+drag to tilt</div>
      </div>
    </div>
  );
}

// Separate component for MapLibre basemap (loaded dynamically)
function MapLibreBasemap({ mapStyle }: { mapStyle: string }) {
  const [Map, setMap] = useState<any>(null);
  const [maplibregl, setMaplibregl] = useState<any>(null);

  useEffect(() => {
    Promise.all([
      import("react-map-gl"),
      import("maplibre-gl"),
    ]).then(([reactMapGl, maplibre]) => {
      setMap(() => reactMapGl.Map);
      setMaplibregl(() => maplibre);
    });
  }, []);

  if (!Map || !maplibregl) return null;

  return (
    <Map
      mapStyle={mapStyle}
      mapLib={maplibregl}
      style={{ position: "absolute", width: "100%", height: "100%" }}
      attributionControl={false}
    />
  );
}

// Main export - handles SSR and WebGL detection
export function MapView3D(props: MapView3DProps) {
  const [mounted, setMounted] = useState(false);
  const [webglSupported, setWebglSupported] = useState(true);

  useEffect(() => {
    setMounted(true);

    // Check WebGL support
    const capabilities = detectWebGLCapabilities();
    if (!capabilities.supported) {
      setWebglSupported(false);
    }
  }, []);

  if (!mounted) {
    return (
      <div
        className={`flex h-full w-full items-center justify-center bg-muted ${props.className || ""}`}
      >
        <div className="text-muted-foreground">Loading 3D view...</div>
      </div>
    );
  }

  if (!webglSupported) {
    return (
      <div
        className={`flex h-full w-full flex-col items-center justify-center bg-muted ${props.className || ""}`}
      >
        <div className="text-muted-foreground">
          3D view requires WebGL support
        </div>
        <div className="mt-2 text-sm text-muted-foreground">
          Please use a modern browser with WebGL enabled
        </div>
      </div>
    );
  }

  return <MapView3DInner {...props} />;
}

export default MapView3D;
