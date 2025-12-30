"use client";

/**
 * ChoroplethLayer Component
 * Colors polygon features based on attribute values using classification methods.
 * Supports quantile, equal interval, and natural breaks classification.
 */

import { useEffect, useMemo, useCallback, useRef, useState } from "react";
import type { ChoroplethLayerProps, LegendItem } from "@/types/visualization";
import type L from "leaflet";
import {
  calculateBreaks,
  extractNumericValues,
  getColorForValue,
  generateLegendItems,
  formatLegendValue,
  SEQUENTIAL_PALETTES,
} from "../utils/colorScales";

/** Validates hex color format */
function isValidHexColor(color: string): boolean {
  return /^#[0-9A-Fa-f]{3,8}$/.test(color);
}

/** Escapes HTML to prevent XSS in popups */
function escapeHtml(unsafe: string): string {
  return unsafe
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

/** Creates popup content from feature properties */
function createPopupContent(
  properties: Record<string, unknown> | null,
  highlightAttribute?: string
): string {
  if (!properties) {
    return '<p class="text-gray-500 text-sm">No properties</p>';
  }

  const excludeKeys = ["_layer", "geom", "geometry", "id", "__proto__"];
  const entries = Object.entries(properties).filter(
    ([key]) =>
      !excludeKeys.includes(key.toLowerCase()) &&
      Object.prototype.hasOwnProperty.call(properties, key)
  );

  if (entries.length === 0) {
    return '<p class="text-gray-500 text-sm">No properties</p>';
  }

  // Sort to put highlighted attribute first
  const sortedEntries = entries.sort(([a], [b]) => {
    if (highlightAttribute) {
      if (a === highlightAttribute) return -1;
      if (b === highlightAttribute) return 1;
    }
    return 0;
  });

  const rows = sortedEntries
    .slice(0, 8)
    .map(([key, value]) => {
      const displayKey = escapeHtml(
        key.replace(/_/g, " ").replace(/\b\w/g, (l) => l.toUpperCase())
      );
      const displayValue = escapeHtml(
        value === null || value === undefined ? "N/A" : String(value)
      );
      const isHighlighted = key === highlightAttribute;
      return `
        <tr${isHighlighted ? ' style="background-color: #fef3c7;"' : ""}>
          <td style="padding: 2px 8px 2px 0; font-size: 12px; color: #6b7280;${isHighlighted ? " font-weight: bold;" : ""}">${displayKey}</td>
          <td style="font-size: 12px; font-weight: ${isHighlighted ? "bold" : "500"};">${displayValue}</td>
        </tr>
      `;
    })
    .join("");

  return `<table style="font-size: 14px;"><tbody>${rows}</tbody></table>`;
}

/** Inner hook component that accesses react-leaflet context */
function UseMapHook({
  onMapReady,
}: {
  onMapReady: (map: L.Map) => void;
}): null {
  // Dynamic require for SSR compatibility
  const { useMap } = require("react-leaflet") as {
    useMap: () => L.Map;
  };
  const map = useMap();

  useEffect(() => {
    if (map) {
      onMapReady(map);
    }
  }, [map, onMapReady]);

  return null;
}

/** Map consumer component - gets map reference from react-leaflet context */
function MapConsumer({
  onMapReady,
}: {
  onMapReady: (map: L.Map) => void;
}): React.ReactElement | null {
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) return null;

  return <UseMapHook onMapReady={onMapReady} />;
}

export function ChoroplethLayer({
  data,
  attribute,
  colorScale = SEQUENTIAL_PALETTES.viridis,
  numClasses = 5,
  classificationMethod = "quantile",
  onLegendChange,
  onFeatureClick,
}: ChoroplethLayerProps) {
  const geoJsonLayerRef = useRef<L.GeoJSON | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const isMountedRef = useRef(true);

  // Validate color scale
  const safeColorScale = useMemo(() => {
    if (!Array.isArray(colorScale) || colorScale.length === 0) {
      return SEQUENTIAL_PALETTES.viridis;
    }
    const validColors = colorScale.filter(
      (c) => typeof c === "string" && isValidHexColor(c)
    );
    return validColors.length >= 2 ? validColors : SEQUENTIAL_PALETTES.viridis;
  }, [colorScale]);

  // Stable callback for feature clicks using ref pattern
  const onFeatureClickRef = useRef(onFeatureClick);
  useEffect(() => {
    onFeatureClickRef.current = onFeatureClick;
  }, [onFeatureClick]);

  // Calculate class breaks and generate legend
  const { breaks, legendItems } = useMemo(() => {
    if (!data?.features?.length || !attribute) {
      return { breaks: [], legendItems: [] };
    }

    const values = extractNumericValues(data, attribute);
    if (values.length === 0) {
      return { breaks: [], legendItems: [] };
    }

    const effectiveClasses = Math.min(
      Math.max(numClasses, 2),
      Math.min(9, values.length)
    );
    const breaks = calculateBreaks(values, effectiveClasses, classificationMethod);
    const legendItems = generateLegendItems(
      breaks,
      safeColorScale,
      formatLegendValue
    );

    return { breaks, legendItems };
  }, [data, attribute, numClasses, classificationMethod, safeColorScale]);

  // Notify parent of legend changes
  useEffect(() => {
    if (onLegendChange) {
      onLegendChange(legendItems);
    }
  }, [legendItems, onLegendChange]);

  // Callback for map ready
  const handleMapReady = useCallback((map: L.Map) => {
    mapRef.current = map;
  }, []);

  useEffect(() => {
    isMountedRef.current = true;

    // Only run on client
    if (typeof window === "undefined") return;
    if (!data?.features?.length) return;
    if (breaks.length < 2) return;

    const initializeChoropleth = async () => {
      const map = mapRef.current;
      if (!map) {
        // Wait for map
        await new Promise<void>((resolve) => {
          const check = () => {
            if (!isMountedRef.current) return;
            if (mapRef.current) {
              resolve();
            } else {
              setTimeout(check, 50);
            }
          };
          check();
        });
      }

      if (!isMountedRef.current || !mapRef.current) return;
      const currentMap = mapRef.current;

      // Dynamic import
      const leaflet = (await import("leaflet")).default;

      if (!isMountedRef.current) return;

      // Cleanup previous layer
      if (geoJsonLayerRef.current) {
        currentMap.removeLayer(geoJsonLayerRef.current);
        geoJsonLayerRef.current = null;
      }

      // Style function for choropleth
      const style = (feature: GeoJSON.Feature | undefined) => {
        const defaultStyle = {
          fillColor: "#ccc",
          fillOpacity: 0.7,
          weight: 1,
          color: "#ffffff",
          opacity: 1,
        };

        if (!feature?.properties || !attribute) return defaultStyle;

        const value = feature.properties[attribute];
        if (typeof value !== "number" || !isFinite(value)) {
          return defaultStyle;
        }

        const color = getColorForValue(value, breaks, safeColorScale);

        return {
          fillColor: color,
          fillOpacity: 0.7,
          weight: 1,
          color: "#ffffff",
          opacity: 1,
        };
      };

      // Highlight style on hover
      const highlightStyle = {
        weight: 3,
        color: "#333",
        fillOpacity: 0.9,
      };

      // Create GeoJSON layer
      const geoJsonLayer = leaflet.geoJSON(data, {
        style: style as L.StyleFunction,
        onEachFeature: (feature: GeoJSON.Feature, layer: L.Layer) => {
          // Popup
          const popupContent = createPopupContent(
            feature.properties,
            attribute
          );
          layer.bindPopup(popupContent);

          // Hover effects
          layer.on({
            mouseover: (e: L.LeafletMouseEvent) => {
              const target = e.target as L.Path;
              target.setStyle(highlightStyle);
              target.bringToFront();
            },
            mouseout: (e: L.LeafletMouseEvent) => {
              const target = e.target as L.Path;
              geoJsonLayer.resetStyle(target);
            },
            click: () => {
              if (onFeatureClickRef.current) {
                onFeatureClickRef.current(feature);
              }
            },
          });
        },
        // Filter to only include polygons
        filter: (feature) => {
          const type = feature.geometry?.type;
          return type === "Polygon" || type === "MultiPolygon";
        },
      });

      if (!isMountedRef.current) return;

      currentMap.addLayer(geoJsonLayer);
      geoJsonLayerRef.current = geoJsonLayer;
    };

    initializeChoropleth().catch(console.error);

    // Cleanup on unmount
    return () => {
      isMountedRef.current = false;
      if (geoJsonLayerRef.current && mapRef.current) {
        try {
          mapRef.current.removeLayer(geoJsonLayerRef.current);
        } catch {
          // Map may already be destroyed
        }
        geoJsonLayerRef.current = null;
      }
    };
  }, [data, attribute, breaks, safeColorScale]);

  return <MapConsumer onMapReady={handleMapReady} />;
}

export default ChoroplethLayer;
