"use client";

/**
 * ClusterLayer Component
 * Groups nearby point features into clusters using Leaflet.markercluster.
 * Automatically enabled for datasets with > 100 points for better performance.
 */

import { useEffect, useRef, useCallback, useState } from "react";
import type { ClusterLayerProps } from "@/types/visualization";
import type L from "leaflet";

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
  properties: Record<string, unknown> | null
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

  const rows = entries
    .slice(0, 8)
    .map(([key, value]) => {
      const displayKey = escapeHtml(
        key.replace(/_/g, " ").replace(/\b\w/g, (l) => l.toUpperCase())
      );
      const displayValue = escapeHtml(
        value === null || value === undefined ? "N/A" : String(value)
      );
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

/** CSS link IDs to prevent duplicates */
const CLUSTER_CSS_ID = "leaflet-markercluster-css";
const CLUSTER_DEFAULT_CSS_ID = "leaflet-markercluster-default-css";

/** Check if CSS is already loaded */
function ensureClusterCSS(): void {
  if (!document.getElementById(CLUSTER_CSS_ID)) {
    const link1 = document.createElement("link");
    link1.id = CLUSTER_CSS_ID;
    link1.rel = "stylesheet";
    link1.href =
      "https://unpkg.com/leaflet.markercluster@1.5.3/dist/MarkerCluster.css";
    document.head.appendChild(link1);
  }

  if (!document.getElementById(CLUSTER_DEFAULT_CSS_ID)) {
    const link2 = document.createElement("link");
    link2.id = CLUSTER_DEFAULT_CSS_ID;
    link2.rel = "stylesheet";
    link2.href =
      "https://unpkg.com/leaflet.markercluster@1.5.3/dist/MarkerCluster.Default.css";
    document.head.appendChild(link2);
  }
}

/** Inner hook component that accesses react-leaflet context */
function UseMapHook({
  onMapReady,
}: {
  onMapReady: (map: L.Map) => void;
}): null {
  // This component only renders on client, so require is safe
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

  // Only render the hook component on client
  if (!mounted) return null;

  return <UseMapHook onMapReady={onMapReady} />;
}

export function ClusterLayer({
  data,
  color = "#3b82f6",
  onFeatureClick,
}: ClusterLayerProps) {
  const clusterGroupRef = useRef<L.FeatureGroup | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const isMountedRef = useRef(true);

  // Validate and sanitize color to prevent CSS injection
  const safeColor = isValidHexColor(color) ? color : "#3b82f6";

  // Stable callback for feature clicks using ref pattern
  const onFeatureClickRef = useRef(onFeatureClick);
  useEffect(() => {
    onFeatureClickRef.current = onFeatureClick;
  }, [onFeatureClick]);

  // Callback for map ready
  const handleMapReady = useCallback((map: L.Map) => {
    mapRef.current = map;
  }, []);

  useEffect(() => {
    isMountedRef.current = true;

    // Only run on client
    if (typeof window === "undefined") return;
    if (!data?.features?.length) return;

    const initializeCluster = async () => {
      // Wait for map to be ready
      const waitForMap = () => {
        return new Promise<L.Map>((resolve, reject) => {
          const checkMap = () => {
            if (!isMountedRef.current) {
              reject(new Error("Component unmounted"));
              return;
            }
            if (mapRef.current) {
              resolve(mapRef.current);
            } else {
              setTimeout(checkMap, 50);
            }
          };
          checkMap();
        });
      };

      try {
        const map = await waitForMap();
        if (!isMountedRef.current) return;

        // Dynamic imports
        const leaflet = (await import("leaflet")).default;
        await import("leaflet.markercluster");

        // Ensure CSS is loaded (prevents duplicates)
        ensureClusterCSS();

        if (!isMountedRef.current) return;

        // Cleanup previous cluster group
        if (clusterGroupRef.current) {
          map.removeLayer(clusterGroupRef.current);
          clusterGroupRef.current = null;
        }

        // Create cluster group with performance options
        // Leaflet type extensions
        const L = leaflet as any;
        const markers = L.markerClusterGroup({
          chunkedLoading: true,
          maxClusterRadius: 50,
          spiderfyOnMaxZoom: true,
          showCoverageOnHover: false,
          zoomToBoundsOnClick: true,
          iconCreateFunction: (cluster: { getChildCount: () => number }) => {
            const count = cluster.getChildCount();
            let size: "small" | "medium" | "large";
            let diameter: number;

            if (count < 10) {
              size = "small";
              diameter = 30;
            } else if (count < 100) {
              size = "medium";
              diameter = 40;
            } else {
              size = "large";
              diameter = 50;
            }

            return leaflet.divIcon({
              html: `<div style="
                background-color: ${safeColor};
                opacity: 0.9;
                width: ${diameter}px;
                height: ${diameter}px;
                border-radius: 50%;
                display: flex;
                align-items: center;
                justify-content: center;
                color: white;
                font-weight: bold;
                font-size: ${size === "small" ? "12px" : size === "medium" ? "14px" : "16px"};
                border: 3px solid white;
                box-shadow: 0 2px 4px rgba(0,0,0,0.3);
              "><span>${count}</span></div>`,
              className: `marker-cluster marker-cluster-${size}`,
              iconSize: leaflet.point(diameter, diameter),
            });
          },
        });

        // Add markers for point features only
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

          const marker = leaflet.circleMarker([lat, lng], {
            radius: 8,
            fillColor: safeColor,
            fillOpacity: 0.8,
            color: "#ffffff",
            weight: 2,
          });

          // Bind popup with escaped content
          const popupContent = createPopupContent(feature.properties);
          marker.bindPopup(popupContent);

          // Click handler using ref to avoid recreation
          marker.on("click", () => {
            if (onFeatureClickRef.current) {
              onFeatureClickRef.current(feature);
            }
          });

          markers.addLayer(marker);
        });

        if (!isMountedRef.current) return;

        map.addLayer(markers);
        clusterGroupRef.current = markers;
      } catch (error) {
        if (isMountedRef.current) {
          console.error("Failed to initialize cluster layer:", error);
        }
      }
    };

    initializeCluster();

    // Cleanup on unmount
    return () => {
      isMountedRef.current = false;
      if (clusterGroupRef.current && mapRef.current) {
        try {
          mapRef.current.removeLayer(clusterGroupRef.current);
        } catch {
          // Map may already be destroyed
        }
        clusterGroupRef.current = null;
      }
    };
  }, [data, safeColor]);

  return <MapConsumer onMapReady={handleMapReady} />;
}

export default ClusterLayer;
