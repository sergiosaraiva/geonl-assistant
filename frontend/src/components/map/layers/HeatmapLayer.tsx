"use client";

/**
 * HeatmapLayer Component
 * Renders point features as a density heatmap using Leaflet.heat.
 * Useful for visualizing concentration patterns in large point datasets.
 */

import { useEffect, useRef, useCallback, useMemo, useState } from "react";
import type { HeatmapLayerProps } from "@/types/visualization";
import type L from "leaflet";

/** Validates hex color format */
function isValidHexColor(color: string): boolean {
  return /^#[0-9A-Fa-f]{3,8}$/.test(color);
}

/** Default heatmap gradient (blue to red) */
const DEFAULT_GRADIENT: Record<number, string> = {
  0.0: "#0000ff",
  0.25: "#00ffff",
  0.5: "#00ff00",
  0.75: "#ffff00",
  1.0: "#ff0000",
};

/** Validates and sanitizes gradient object */
function validateGradient(
  grad: Record<number, string> | undefined
): Record<number, string> {
  if (!grad) return DEFAULT_GRADIENT;

  const validated: Record<number, string> = {};
  for (const [key, value] of Object.entries(grad)) {
    const numKey = Number(key);
    if (
      !isNaN(numKey) &&
      numKey >= 0 &&
      numKey <= 1 &&
      typeof value === "string" &&
      isValidHexColor(value)
    ) {
      validated[numKey] = value;
    }
  }

  return Object.keys(validated).length >= 2 ? validated : DEFAULT_GRADIENT;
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

export function HeatmapLayer({
  data,
  radius = 25,
  blur = 15,
  maxZoom = 17,
  max = 1.0,
  gradient,
  weightAttribute,
}: HeatmapLayerProps) {
  const heatLayerRef = useRef<L.Layer | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const isMountedRef = useRef(true);

  // Validate gradient once and memoize
  const safeGradient = useMemo(() => validateGradient(gradient), [gradient]);

  // Callback for map ready
  const handleMapReady = useCallback((map: L.Map) => {
    mapRef.current = map;
  }, []);

  useEffect(() => {
    isMountedRef.current = true;

    // Only run on client
    if (typeof window === "undefined") return;
    if (!data?.features?.length) return;

    const initializeHeatmap = async () => {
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

        // Dynamic import for SSR compatibility
        const leaflet = (await import("leaflet")).default;
        await import("leaflet.heat");

        if (!isMountedRef.current) return;

        // Cleanup previous heatmap
        if (heatLayerRef.current) {
          map.removeLayer(heatLayerRef.current);
          heatLayerRef.current = null;
        }

        // Extract points with intensity values
        const points: Array<[number, number, number]> = [];
        let maxIntensity = 0;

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

          // Get intensity from weight attribute or default to 1
          let intensity = 1;
          if (weightAttribute && feature.properties) {
            const weight = feature.properties[weightAttribute];
            if (typeof weight === "number" && isFinite(weight) && weight > 0) {
              intensity = weight;
            }
          } else if (feature.properties) {
            // Try common weight property names
            const weight =
              feature.properties.weight ??
              feature.properties.count ??
              feature.properties.value ??
              1;
            if (typeof weight === "number" && isFinite(weight) && weight > 0) {
              intensity = weight;
            }
          }

          maxIntensity = Math.max(maxIntensity, intensity);
          points.push([lat, lng, intensity]);
        });

        if (points.length === 0 || !isMountedRef.current) return;

        // Normalize intensities if we have varying values
        const normalizedPoints =
          maxIntensity > 1
            ? points.map(
                ([lat, lng, intensity]) =>
                  [lat, lng, intensity / maxIntensity] as [
                    number,
                    number,
                    number,
                  ]
              )
            : points;

        // Create heatmap layer with clamped parameters
        // Leaflet type extensions
        const L = leaflet as any;
        const heatLayer = L.heatLayer(normalizedPoints, {
          radius: Math.min(Math.max(radius, 10), 100),
          blur: Math.min(Math.max(blur, 0), 50),
          maxZoom: Math.min(Math.max(maxZoom, 1), 22),
          max: Math.min(Math.max(max, 0.1), 1.0),
          gradient: safeGradient,
          minOpacity: 0.3,
        });

        if (!isMountedRef.current) return;

        map.addLayer(heatLayer);
        heatLayerRef.current = heatLayer;
      } catch (error) {
        if (isMountedRef.current) {
          console.error("Failed to create heatmap layer:", error);
        }
      }
    };

    initializeHeatmap();

    // Cleanup on unmount
    return () => {
      isMountedRef.current = false;
      if (heatLayerRef.current && mapRef.current) {
        try {
          mapRef.current.removeLayer(heatLayerRef.current);
        } catch {
          // Map may already be destroyed
        }
        heatLayerRef.current = null;
      }
    };
  }, [data, radius, blur, maxZoom, max, safeGradient, weightAttribute]);

  return <MapConsumer onMapReady={handleMapReady} />;
}

export default HeatmapLayer;
