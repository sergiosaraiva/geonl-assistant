"use client";

/**
 * MapView Component
 * Main map visualization component with support for multiple visualization types:
 * - Default: Standard markers and fills
 * - Cluster: Groups nearby points into clusters
 * - Heatmap: Point density visualization
 * - Choropleth: Polygon coloring by attribute
 * - Graduated: Point sizing by attribute
 * - 3D Extrusion: Extruded polygons with height (deck.gl)
 */

import { useEffect, useMemo, useRef, useState, useCallback } from "react";
import dynamic from "next/dynamic";
import { useAppStore } from "@/stores/appStore";
import {
  useMapInteractionStore,
  type SelectedFeature,
} from "@/stores/mapInteractionStore";
import { useAnalyticsStore } from "@/stores/analyticsStore";
import type { Feature, Geometry, FeatureCollection } from "geojson";
import type { Map as LeafletMap } from "leaflet";
import type { LegendItem, VisualizationType } from "@/types/visualization";

// Import visualization components
import { ClusterLayer } from "./layers/ClusterLayer";
import { HeatmapLayer } from "./layers/HeatmapLayer";
import { ChoroplethLayer } from "./layers/ChoroplethLayer";
import { GraduatedSymbolLayer } from "./layers/GraduatedSymbolLayer";
import { TemporalLayer } from "./layers/TemporalLayer";
import { Legend } from "./Legend";
import { BasemapControl, BasemapTileLayer } from "./controls/BasemapSwitcher";
import { VisualizationSelector } from "./controls/VisualizationSelector";
import { ViewToggle } from "./controls/ViewToggle";
import { analyzeGeometryTypes } from "./utils/colorScales";

// Import drawing/selection components
import { DrawingTools } from "./DrawingTools";
import { DrawingLayer } from "./DrawingLayer";
import { SelectionLayer } from "./SelectionLayer";
import { BufferControl } from "./BufferControl";
import { CatchmentOverlay } from "./CatchmentOverlay";
import MapContextMenu from "./MapContextMenu";

// Dynamic import for 3D view (heavy dependency, load only when needed)
const MapView3D = dynamic(() => import("./MapView3D"), {
  ssr: false,
  loading: () => (
    <div className="flex h-full w-full items-center justify-center bg-muted">
      <div className="text-muted-foreground">Loading 3D view...</div>
    </div>
  ),
});

// GIS-specific colors for default visualization
const GEO_COLORS = {
  park: "#22c55e",
  restaurant: "#f59e0b",
  hospital: "#ef4444",
  district: "#3b82f6",
  flood: "#dc2626",
  default: "#6b7280",
};

/** Auto-clustering threshold */
const AUTO_CLUSTER_THRESHOLD = 100;

interface MapViewProps {
  className?: string;
}

// Dynamic imports to avoid SSR issues with Leaflet
const MapContainer = dynamic(
  () => import("react-leaflet").then((mod) => mod.MapContainer),
  { ssr: false }
);
const GeoJSON = dynamic(
  () => import("react-leaflet").then((mod) => mod.GeoJSON),
  { ssr: false }
);

// Component to fit bounds when GeoJSON changes (must be child of MapContainer)
function FitBoundsController({
  geojson,
}: {
  geojson: FeatureCollection | null;
}) {
  const MapUpdater = () => {
    // Dynamic require for SSR
    const reactLeaflet = require("react-leaflet") as {
      useMap: () => LeafletMap;
    };
    const map = reactLeaflet.useMap();

    useEffect(() => {
      if (!map || !geojson?.features?.length) return;

      // Dynamic require for SSR
      const leaflet = require("leaflet") as typeof import("leaflet");
      const geoJsonLayer = leaflet.geoJSON(geojson);
      const bounds = geoJsonLayer.getBounds();

      if (bounds.isValid()) {
        map.fitBounds(bounds, { padding: [50, 50], maxZoom: 15 });
      }
      // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [map, geojson?.features?.length]);

    return null;
  };

  return <MapUpdater />;
}

// Inner map component (client-side only)
function LeafletMapInner({ className }: MapViewProps) {
  const {
    queryResults,
    setSelectedFeature,
    mapState,
    setMapState,
    visualizationConfig,
    basemap,
    legendItems,
    setVisualizationType,
    setVisualizationAttribute,
    setVisualizationConfig,
    setBasemap,
    setLegendItems,
    is3DEnabled,
  } = useAppStore();

  // Map interaction store for drawing/selection
  const { interactionMode, selectFeature } = useMapInteractionStore();

  // Analytics store for location analysis
  const { openPanel } = useAnalyticsStore();

  const mapRef = useRef<LeafletMap | null>(null);
  const prevResultsRef = useRef<string | null>(null);

  // Context menu state
  const [contextMenuPosition, setContextMenuPosition] = useState<{
    x: number;
    y: number;
  } | null>(null);
  const [contextMenuLatLng, setContextMenuLatLng] = useState<{
    lat: number;
    lng: number;
  } | null>(null);

  // Generate a key to force GeoJSON re-render when data changes
  const geoJsonKey = useMemo(() => {
    return queryResults
      ? JSON.stringify(queryResults).slice(0, 100) + Date.now()
      : "empty";
  }, [queryResults]);

  // Auto-detect best visualization when results change
  useEffect(() => {
    if (!queryResults?.features?.length) return;

    // Create a simple hash to detect if results changed
    const resultsHash = `${queryResults.features.length}-${queryResults.features[0]?.geometry?.type}`;
    if (resultsHash === prevResultsRef.current) return;
    prevResultsRef.current = resultsHash;

    const geometryInfo = analyzeGeometryTypes(queryResults);

    // Auto-cluster if many points
    if (
      geometryInfo.hasPoints &&
      geometryInfo.pointCount > AUTO_CLUSTER_THRESHOLD
    ) {
      setVisualizationType("cluster");
    } else if (visualizationConfig.type !== "default") {
      // Reset to default for new data unless user explicitly changed
      // This prevents confusion when switching between datasets
    }
  }, [queryResults, setVisualizationType, visualizationConfig.type]);

  // Get style based on feature/layer type (for default visualization)
  const getFeatureStyle = useCallback((feature: Feature | undefined) => {
    const color = getLayerColor(feature);
    const geometryType = feature?.geometry?.type;

    if (geometryType === "Point" || geometryType === "MultiPoint") {
      return {
        radius: 8,
        fillColor: color,
        color: "#ffffff",
        weight: 2,
        opacity: 1,
        fillOpacity: 0.8,
      };
    }

    return {
      fillColor: color,
      color: color,
      weight: 2,
      opacity: 1,
      fillOpacity: 0.4,
    };
  }, []);

  // Handle each feature - bind popup and click handler (for default visualization)
  const onEachFeature = useCallback(
    (feature: Feature, layer: L.Layer) => {
      const popupContent = createPopupContent(feature.properties || {});
      layer.bindPopup(popupContent);

      layer.on("click", (e: L.LeafletMouseEvent) => {
        // If in select mode, add to selection instead of just showing details
        if (interactionMode === "select") {
          const selectedFeature: SelectedFeature = {
            layerName: feature.properties?.layer_name || feature.properties?._layer || "unknown",
            featureId: feature.id ?? feature.properties?.id ?? null,
            geometry: feature.geometry,
            properties: feature.properties,
          };
          // Shift+click for multi-select
          selectFeature(selectedFeature, e.originalEvent.shiftKey);
        } else {
          // Default: show feature details
          setSelectedFeature(feature as Feature<Geometry>);
        }
      });
    },
    [setSelectedFeature, interactionMode, selectFeature]
  );

  // Render points as circle markers (for default visualization)
  const pointToLayer = useCallback(
    (feature: Feature, latlng: L.LatLng) => {
      // Dynamic require for SSR
      const leaflet = require("leaflet") as typeof import("leaflet");
      const style = getFeatureStyle(feature);
      return leaflet.circleMarker(latlng, style);
    },
    [getFeatureStyle]
  );

  // Handle map initialization
  const handleMapReady = useCallback(
    (map: LeafletMap) => {
      mapRef.current = map;

      map.on("moveend", () => {
        const center = map.getCenter();
        setMapState({
          center: [center.lng, center.lat],
          zoom: map.getZoom(),
        });
      });

      // Handle right-click for context menu
      map.on("contextmenu", (e: L.LeafletMouseEvent) => {
        e.originalEvent.preventDefault();
        setContextMenuPosition({
          x: e.originalEvent.clientX,
          y: e.originalEvent.clientY,
        });
        setContextMenuLatLng({
          lat: e.latlng.lat,
          lng: e.latlng.lng,
        });
      });

      // Close context menu on map click
      map.on("click", () => {
        setContextMenuPosition(null);
        setContextMenuLatLng(null);
      });
    },
    [setMapState]
  );

  // Context menu handlers
  const handleContextMenuClose = useCallback(() => {
    setContextMenuPosition(null);
    setContextMenuLatLng(null);
  }, []);

  const handleAnalyzeLocation = useCallback(
    (latLng: { lat: number; lng: number }) => {
      openPanel(latLng);
      handleContextMenuClose();
    },
    [openPanel, handleContextMenuClose]
  );

  const handleCenterMap = useCallback(
    (latLng: { lat: number; lng: number }) => {
      if (mapRef.current) {
        mapRef.current.setView([latLng.lat, latLng.lng], mapRef.current.getZoom());
      }
      handleContextMenuClose();
    },
    [handleContextMenuClose]
  );

  // Handle feature click from visualization layers
  const handleFeatureClick = useCallback(
    (feature: GeoJSON.Feature) => {
      setSelectedFeature(feature as Feature<Geometry>);
    },
    [setSelectedFeature]
  );

  // Handle legend changes from data-driven layers
  const handleLegendChange = useCallback(
    (items: LegendItem[]) => {
      setLegendItems(items);
    },
    [setLegendItems]
  );

  // Handle visualization type change
  const handleVisualizationTypeChange = useCallback(
    (type: VisualizationType) => {
      setVisualizationType(type);
    },
    [setVisualizationType]
  );

  // Handle attribute change
  const handleAttributeChange = useCallback(
    (attribute: string | undefined) => {
      setVisualizationAttribute(attribute);
    },
    [setVisualizationAttribute]
  );

  // Handle classification method change
  const handleClassificationChange = useCallback(
    (method: "quantile" | "equalInterval" | "jenks" | "natural") => {
      setVisualizationConfig({ classificationMethod: method });
    },
    [setVisualizationConfig]
  );

  // Render the appropriate data layer based on visualization type
  const renderDataLayer = () => {
    if (!queryResults?.features?.length) return null;

    switch (visualizationConfig.type) {
      case "cluster":
        return (
          <ClusterLayer
            data={queryResults}
            color={GEO_COLORS.default}
            onFeatureClick={handleFeatureClick}
          />
        );

      case "heatmap":
        return (
          <HeatmapLayer
            data={queryResults}
            radius={visualizationConfig.radius}
            blur={visualizationConfig.blur}
            maxZoom={visualizationConfig.maxZoom}
          />
        );

      case "choropleth":
        return visualizationConfig.attribute ? (
          <ChoroplethLayer
            data={queryResults}
            attribute={visualizationConfig.attribute}
            numClasses={visualizationConfig.numClasses}
            classificationMethod={visualizationConfig.classificationMethod}
            onLegendChange={handleLegendChange}
            onFeatureClick={handleFeatureClick}
          />
        ) : null;

      case "graduated":
        return visualizationConfig.attribute ? (
          <GraduatedSymbolLayer
            data={queryResults}
            attribute={visualizationConfig.attribute}
            minSize={visualizationConfig.minSize}
            maxSize={visualizationConfig.maxSize}
            color={GEO_COLORS.default}
            onLegendChange={handleLegendChange}
            onFeatureClick={handleFeatureClick}
          />
        ) : null;

      case "temporal":
        return visualizationConfig.attribute ? (
          <TemporalLayer
            data={queryResults}
            timeField={visualizationConfig.attribute}
            playbackSpeed={visualizationConfig.playbackSpeed}
            windowSize={visualizationConfig.windowSize}
            color={GEO_COLORS.default}
            onFeatureClick={handleFeatureClick}
          />
        ) : null;

      default:
        // Default GeoJSON rendering
        return (
          <GeoJSON
            key={geoJsonKey}
            data={queryResults}
            style={getFeatureStyle}
            pointToLayer={pointToLayer}
            onEachFeature={onEachFeature}
          />
        );
    }
  };

  // Determine if legend should be shown
  const showLegend =
    (visualizationConfig.type === "choropleth" ||
      visualizationConfig.type === "graduated" ||
      visualizationConfig.type === "3d-choropleth") &&
    legendItems.length > 0 &&
    visualizationConfig.attribute;

  // Render 3D view when enabled
  if (is3DEnabled) {
    return (
      <div className={`relative h-full w-full ${className || ""}`}>
        <MapView3D
          data={queryResults}
          onFeatureClick={handleFeatureClick}
          onLegendChange={handleLegendChange}
        />

        {/* UI Controls overlay */}
        <DrawingTools position="topleft" />
        <ViewToggle position="topright" className="mr-14" />
        <BasemapControl current={basemap} onChange={setBasemap} />

        {/* Visualization selector - top left */}
        <VisualizationSelector
          data={queryResults}
          currentType={visualizationConfig.type}
          currentAttribute={visualizationConfig.attribute}
          currentClassification={visualizationConfig.classificationMethod}
          onTypeChange={handleVisualizationTypeChange}
          onAttributeChange={handleAttributeChange}
          onClassificationChange={handleClassificationChange}
          className="left-14"
        />

        {/* Buffer control - bottom center */}
        <BufferControl position="bottomcenter" />

        {/* Legend - bottom right */}
        {showLegend && (
          <Legend
            title={visualizationConfig.attribute || "Legend"}
            items={legendItems}
            position="bottomright"
          />
        )}
      </div>
    );
  }

  // Render 2D Leaflet view (default)
  return (
    <div className={`relative h-full w-full ${className || ""}`}>
      <MapContainer
        center={[mapState.center[1], mapState.center[0]]} // Leaflet uses [lat, lng]
        zoom={mapState.zoom}
        className="h-full w-full"
        ref={(map) => {
          if (map) handleMapReady(map);
        }}
      >
        {/* Basemap tile layer */}
        <BasemapTileLayer basemap={basemap} />

        {/* Data layer based on visualization type */}
        {renderDataLayer()}

        {/* Drawing layer for polygon/circle/rectangle drawing */}
        <DrawingLayer />

        {/* Selection layer for highlighting selected features */}
        <SelectionLayer />

        {/* Catchment overlay for analytics */}
        <CatchmentOverlay />

        {/* Fit bounds when data changes */}
        <FitBoundsController geojson={queryResults} />
      </MapContainer>

      {/* Context menu for right-click actions */}
      <MapContextMenu
        position={contextMenuPosition}
        latLng={contextMenuLatLng}
        onAnalyze={handleAnalyzeLocation}
        onCenterMap={handleCenterMap}
        onClose={handleContextMenuClose}
      />

      {/* UI Controls (positioned absolutely over the map) */}

      {/* Drawing tools - top left */}
      <DrawingTools position="topleft" />

      {/* View toggle - 2D/3D */}
      <ViewToggle position="topright" className="mr-14" />

      {/* Basemap switcher - top right */}
      <BasemapControl current={basemap} onChange={setBasemap} />

      {/* Visualization selector - top left, offset for drawing tools */}
      <VisualizationSelector
        data={queryResults}
        currentType={visualizationConfig.type}
        currentAttribute={visualizationConfig.attribute}
        currentClassification={visualizationConfig.classificationMethod}
        onTypeChange={handleVisualizationTypeChange}
        onAttributeChange={handleAttributeChange}
        onClassificationChange={handleClassificationChange}
        className="left-14"
      />

      {/* Buffer control - bottom center */}
      <BufferControl position="bottomcenter" />

      {/* Legend - bottom right */}
      {showLegend && (
        <Legend
          title={visualizationConfig.attribute || "Legend"}
          items={legendItems}
          position="bottomright"
        />
      )}
    </div>
  );
}

// Main export - handles SSR by showing loading state until mounted
export function MapView({ className }: MapViewProps) {
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) {
    return (
      <div
        className={`flex h-full w-full items-center justify-center bg-muted ${className || ""}`}
      >
        <div className="text-muted-foreground">Loading map...</div>
      </div>
    );
  }

  return <LeafletMapInner className={className} />;
}

// Helper: get color based on layer name
function getLayerColor(feature: Feature | undefined): string {
  if (!feature?.properties) return GEO_COLORS.default;

  const layerName = (
    feature.properties.layer_name ||
    feature.properties._layer ||
    ""
  ).toLowerCase();

  if (layerName.includes("park")) return GEO_COLORS.park;
  if (layerName.includes("restaurant")) return GEO_COLORS.restaurant;
  if (layerName.includes("hospital")) return GEO_COLORS.hospital;
  if (layerName.includes("district")) return GEO_COLORS.district;
  if (layerName.includes("flood")) return GEO_COLORS.flood;

  return GEO_COLORS.default;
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

// Helper: create popup HTML content from feature properties
function createPopupContent(properties: Record<string, unknown>): string {
  const excludeKeys = ["_layer", "geom", "geometry", "id", "__proto__"];
  const entries = Object.entries(properties).filter(
    ([key]) =>
      !excludeKeys.includes(key.toLowerCase()) &&
      Object.prototype.hasOwnProperty.call(properties, key)
  );

  if (entries.length === 0) {
    return "<p style='color: #6b7280; font-size: 14px;'>No properties</p>";
  }

  const rows = entries
    .slice(0, 8)
    .map(([key, value]) => {
      const displayKey = escapeHtml(
        key.replace(/_/g, " ").replace(/\b\w/g, (l) => l.toUpperCase())
      );
      const displayValue = escapeHtml(value === null ? "N/A" : String(value));
      return `
        <tr>
          <td style="padding-right: 8px; font-size: 12px; color: #6b7280;">${displayKey}</td>
          <td style="font-size: 12px; font-weight: 500;">${displayValue}</td>
        </tr>
      `;
    })
    .join("");

  return `<table style="font-size: 14px;"><tbody>${rows}</tbody></table>`;
}
