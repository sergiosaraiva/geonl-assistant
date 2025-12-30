"use client";

/**
 * GraduatedSymbolLayer Component
 * Renders point features with sizes proportional to an attribute value.
 * Symbol sizes scale linearly between minSize and maxSize based on data range.
 */

import { useEffect, useMemo, useCallback, useRef, useState } from "react";
import type {
  GraduatedSymbolLayerProps,
  LegendItem,
} from "@/types/visualization";
import type L from "leaflet";
import {
  extractNumericValues,
  formatLegendValue,
} from "../utils/colorScales";

/** Validates hex color format to prevent CSS injection */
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

export function GraduatedSymbolLayer({
  data,
  attribute,
  minSize = 5,
  maxSize = 30,
  color = "#3b82f6",
  onLegendChange,
  onFeatureClick,
}: GraduatedSymbolLayerProps) {
  const markersLayerRef = useRef<L.FeatureGroup | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const isMountedRef = useRef(true);

  // Validate and sanitize color
  const safeColor = isValidHexColor(color) ? color : "#3b82f6";

  // Clamp sizes to reasonable values
  const safeMinSize = Math.max(2, Math.min(minSize, 50));
  const safeMaxSize = Math.max(safeMinSize + 1, Math.min(maxSize, 100));

  // Stable callback for feature clicks using ref pattern
  const onFeatureClickRef = useRef(onFeatureClick);
  useEffect(() => {
    onFeatureClickRef.current = onFeatureClick;
  }, [onFeatureClick]);

  // Calculate value range and generate legend
  const { minValue, maxValue, legendItems } = useMemo(() => {
    if (!data?.features?.length || !attribute) {
      return { minValue: 0, maxValue: 0, legendItems: [] };
    }

    const values = extractNumericValues(data, attribute);
    if (values.length === 0) {
      return { minValue: 0, maxValue: 0, legendItems: [] };
    }

    const minValue = Math.min(...values);
    const maxValue = Math.max(...values);

    // Generate legend items showing size scale
    const legendItems: LegendItem[] = [];
    if (minValue !== maxValue) {
      const steps = 4;
      for (let i = 0; i <= steps; i++) {
        const value = minValue + (maxValue - minValue) * (i / steps);
        const size = safeMinSize + (safeMaxSize - safeMinSize) * (i / steps);
        legendItems.push({
          color: safeColor,
          label: `${formatLegendValue(value)} (${Math.round(size)}px)`,
          min: i === 0 ? minValue : undefined,
          max: i === steps ? maxValue : undefined,
        });
      }
    } else {
      // All same value
      legendItems.push({
        color: safeColor,
        label: formatLegendValue(minValue),
        min: minValue,
        max: maxValue,
      });
    }

    return { minValue, maxValue, legendItems };
  }, [data, attribute, safeMinSize, safeMaxSize, safeColor]);

  // Notify parent of legend changes
  useEffect(() => {
    if (onLegendChange) {
      onLegendChange(legendItems);
    }
  }, [legendItems, onLegendChange]);

  // Calculate radius based on value
  const getRadius = useCallback(
    (value: number): number => {
      if (maxValue === minValue) return (safeMinSize + safeMaxSize) / 2;
      const normalized = (value - minValue) / (maxValue - minValue);
      return safeMinSize + normalized * (safeMaxSize - safeMinSize);
    },
    [minValue, maxValue, safeMinSize, safeMaxSize]
  );

  // Callback for map ready
  const handleMapReady = useCallback((map: L.Map) => {
    mapRef.current = map;
  }, []);

  useEffect(() => {
    isMountedRef.current = true;

    // Only run on client
    if (typeof window === "undefined") return;
    if (!data?.features?.length) return;
    if (!attribute) return;

    const initializeGraduatedSymbols = async () => {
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
      if (markersLayerRef.current) {
        currentMap.removeLayer(markersLayerRef.current);
        markersLayerRef.current = null;
      }

      // Create feature group for markers
      const markersLayer = leaflet.featureGroup();

      // Add markers for point features
      data.features.forEach((feature) => {
        if (!feature?.geometry) return;
        if (
          feature.geometry.type !== "Point" &&
          feature.geometry.type !== "MultiPoint"
        )
          return;

        const geometry = feature.geometry as GeoJSON.Point;
        const [lng, lat] = geometry.coordinates;

        // Validate coordinates
        if (
          !isFinite(lng) ||
          !isFinite(lat) ||
          lat < -90 ||
          lat > 90 ||
          lng < -180 ||
          lng > 180
        ) {
          return;
        }

        // Get value for sizing
        const value = feature.properties?.[attribute];
        if (typeof value !== "number" || !isFinite(value)) {
          return;
        }

        const radius = getRadius(value);

        // Create circle marker with proportional size
        const marker = leaflet.circleMarker([lat, lng], {
          radius,
          fillColor: safeColor,
          fillOpacity: 0.7,
          color: "#ffffff",
          weight: 2,
        });

        // Bind popup
        const popupContent = createPopupContent(feature.properties, attribute);
        marker.bindPopup(popupContent);

        // Hover effects
        marker.on({
          mouseover: () => {
            marker.setStyle({
              weight: 3,
              color: "#333",
              fillOpacity: 0.9,
            });
          },
          mouseout: () => {
            marker.setStyle({
              weight: 2,
              color: "#ffffff",
              fillOpacity: 0.7,
            });
          },
          click: () => {
            if (onFeatureClickRef.current) {
              onFeatureClickRef.current(feature);
            }
          },
        });

        markersLayer.addLayer(marker);
      });

      if (!isMountedRef.current) return;

      currentMap.addLayer(markersLayer);
      markersLayerRef.current = markersLayer;
    };

    initializeGraduatedSymbols().catch(console.error);

    // Cleanup on unmount
    return () => {
      isMountedRef.current = false;
      if (markersLayerRef.current && mapRef.current) {
        try {
          mapRef.current.removeLayer(markersLayerRef.current);
        } catch {
          // Map may already be destroyed
        }
        markersLayerRef.current = null;
      }
    };
  }, [data, attribute, getRadius, safeColor]);

  return <MapConsumer onMapReady={handleMapReady} />;
}

export default GraduatedSymbolLayer;
