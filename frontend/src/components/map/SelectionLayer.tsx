"use client";

/**
 * Selection Layer Component
 *
 * Renders selected features with a highlight style.
 * Also shows buffer circles when bufferMeters is set.
 */

import { useEffect, useRef } from "react";
import { useMap } from "react-leaflet";
import L from "leaflet";
import type { Geometry, Feature } from "geojson";
import {
  useMapInteractionStore,
  type SelectedFeature,
} from "@/stores/mapInteractionStore";

// Highlight style for selected features
const SELECTION_STYLE: L.PathOptions = {
  color: "#f97316", // Orange
  weight: 3,
  opacity: 1,
  fillColor: "#f97316",
  fillOpacity: 0.3,
  dashArray: "5, 5",
};

// Buffer circle style
const BUFFER_STYLE: L.PathOptions = {
  color: "#a855f7", // Purple
  weight: 2,
  opacity: 0.8,
  fillColor: "#a855f7",
  fillOpacity: 0.1,
  dashArray: "10, 5",
};

export function SelectionLayer() {
  const map = useMap();
  const selectionGroupRef = useRef<L.FeatureGroup | null>(null);
  const bufferGroupRef = useRef<L.FeatureGroup | null>(null);

  const { selectedFeatures, bufferMeters } = useMapInteractionStore();

  // Initialize feature groups
  useEffect(() => {
    if (!selectionGroupRef.current) {
      selectionGroupRef.current = new L.FeatureGroup();
      map.addLayer(selectionGroupRef.current);
    }

    if (!bufferGroupRef.current) {
      bufferGroupRef.current = new L.FeatureGroup();
      map.addLayer(bufferGroupRef.current);
    }

    return () => {
      if (selectionGroupRef.current) {
        map.removeLayer(selectionGroupRef.current);
        selectionGroupRef.current = null;
      }
      if (bufferGroupRef.current) {
        map.removeLayer(bufferGroupRef.current);
        bufferGroupRef.current = null;
      }
    };
  }, [map]);

  // Render selected features
  useEffect(() => {
    if (!selectionGroupRef.current) return;

    selectionGroupRef.current.clearLayers();

    selectedFeatures.forEach((sf) => {
      const layer = createLayerFromSelectedFeature(sf);
      if (layer) {
        if (layer instanceof L.Path) {
          layer.setStyle(SELECTION_STYLE);
        }
        selectionGroupRef.current?.addLayer(layer);
      }
    });
  }, [selectedFeatures]);

  // Render buffer circles around selected features
  useEffect(() => {
    if (!bufferGroupRef.current) return;

    bufferGroupRef.current.clearLayers();

    if (!bufferMeters || bufferMeters <= 0) return;

    selectedFeatures.forEach((sf) => {
      const center = getFeatureCenter(sf);
      if (center) {
        const bufferCircle = L.circle(center, {
          radius: bufferMeters,
          ...BUFFER_STYLE,
        });
        bufferGroupRef.current?.addLayer(bufferCircle);
      }
    });
  }, [selectedFeatures, bufferMeters]);

  return null;
}

/**
 * Create a Leaflet layer from a SelectedFeature
 */
function createLayerFromSelectedFeature(sf: SelectedFeature): L.Layer | null {
  if (!sf.geometry) return null;

  try {
    return L.geoJSON(
      {
        type: "Feature",
        geometry: sf.geometry,
        properties: sf.properties || {},
      } as Feature<Geometry>,
      {
        pointToLayer: (feature, latlng) => {
          return L.circleMarker(latlng, {
            radius: 10,
            ...SELECTION_STYLE,
          });
        },
      }
    );
  } catch {
    return null;
  }
}

/**
 * Get the center point of a feature for buffer circles
 */
function getFeatureCenter(sf: SelectedFeature): L.LatLng | null {
  if (!sf.geometry) return null;

  try {
    const geom = sf.geometry;

    switch (geom.type) {
      case "Point":
        return L.latLng(geom.coordinates[1], geom.coordinates[0]);

      case "MultiPoint":
        if (geom.coordinates.length > 0) {
          const first = geom.coordinates[0];
          return L.latLng(first[1], first[0]);
        }
        return null;

      case "Polygon":
      case "MultiPolygon":
      case "LineString":
      case "MultiLineString": {
        // Calculate centroid using bounding box center
        const geoJsonLayer = L.geoJSON({
          type: "Feature",
          geometry: geom,
          properties: {},
        } as Feature<Geometry>);
        const bounds = geoJsonLayer.getBounds();
        if (bounds.isValid()) {
          return bounds.getCenter();
        }
        return null;
      }

      default:
        return null;
    }
  } catch {
    return null;
  }
}

export default SelectionLayer;
