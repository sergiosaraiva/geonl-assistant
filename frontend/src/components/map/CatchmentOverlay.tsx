"use client";

/**
 * Catchment Overlay Component
 *
 * Renders catchment polygons from the analytics store on the map.
 * Automatically fits the map bounds when a new catchment polygon is loaded.
 */

import { useEffect, useRef } from "react";
import { useMap } from "react-leaflet";
import L from "leaflet";
import type { Polygon, MultiPolygon, Feature } from "geojson";
import { useAnalyticsStore } from "@/stores/analyticsStore";

// Style for catchment polygons
const CATCHMENT_STYLE: L.PathOptions = {
  color: "#3b82f6", // Blue border
  weight: 2,
  opacity: 1,
  fillColor: "#3b82f6", // Blue fill
  fillOpacity: 0.2,
};

export function CatchmentOverlay() {
  const map = useMap();
  const catchmentGroupRef = useRef<L.FeatureGroup | null>(null);

  const { catchmentPolygon } = useAnalyticsStore();

  // Initialize feature group
  useEffect(() => {
    if (!map) return;

    if (!catchmentGroupRef.current) {
      catchmentGroupRef.current = new L.FeatureGroup();
      map.addLayer(catchmentGroupRef.current);
    }

    return () => {
      if (catchmentGroupRef.current && map) {
        map.removeLayer(catchmentGroupRef.current);
        catchmentGroupRef.current = null;
      }
    };
  }, [map]);

  // Render catchment polygon and fit bounds
  useEffect(() => {
    if (!catchmentGroupRef.current || !map) return;

    // Clear existing layers
    catchmentGroupRef.current.clearLayers();

    if (!catchmentPolygon) return;

    try {
      // Create GeoJSON layer from catchment polygon
      const geoJsonLayer = L.geoJSON(
        {
          type: "Feature",
          geometry: catchmentPolygon,
          properties: {},
        } as Feature<Polygon | MultiPolygon>,
        {
          style: CATCHMENT_STYLE,
        }
      );

      // Add to feature group
      catchmentGroupRef.current.addLayer(geoJsonLayer);

      // Fit map bounds to the polygon
      const bounds = geoJsonLayer.getBounds();
      if (bounds.isValid()) {
        map.fitBounds(bounds, {
          padding: [50, 50],
          maxZoom: 15,
        });
      }
    } catch (error) {
      console.error("Failed to render catchment polygon:", error);
    }
  }, [catchmentPolygon, map]);

  return null;
}

export default CatchmentOverlay;
