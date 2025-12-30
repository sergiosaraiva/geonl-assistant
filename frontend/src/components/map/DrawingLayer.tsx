"use client";

/**
 * Drawing Layer Component
 *
 * Integrates leaflet-draw with the map to enable drawing polygons, circles, and rectangles.
 * Drawn shapes are stored in mapInteractionStore for use in spatial queries.
 */

import { useEffect, useRef } from "react";
import { useMap } from "react-leaflet";
import L from "leaflet";
import "leaflet-draw";
import "leaflet-draw/dist/leaflet-draw.css";
import {
  useMapInteractionStore,
  type DrawingMode,
  type DrawnGeometry,
} from "@/stores/mapInteractionStore";

// Drawing style configuration
const DRAW_OPTIONS: L.DrawOptions.PolygonOptions &
  L.DrawOptions.CircleOptions &
  L.DrawOptions.RectangleOptions = {
  shapeOptions: {
    color: "#3b82f6",
    weight: 2,
    opacity: 1,
    fillColor: "#3b82f6",
    fillOpacity: 0.2,
  },
};

// Style for completed drawings
const DRAWN_STYLE: L.PathOptions = {
  color: "#3b82f6",
  weight: 2,
  opacity: 1,
  fillColor: "#3b82f6",
  fillOpacity: 0.2,
  dashArray: "5, 5",
};

export function DrawingLayer() {
  const map = useMap();
  const drawnItemsRef = useRef<L.FeatureGroup | null>(null);
  const currentDrawHandlerRef = useRef<L.Draw.Polygon | L.Draw.Circle | L.Draw.Rectangle | null>(null);

  const {
    interactionMode,
    drawingMode,
    drawnGeometry,
    isDrawing,
    completeDrawing,
    clearDrawing,
  } = useMapInteractionStore();

  // Initialize feature group for drawn items
  useEffect(() => {
    if (!map) return;

    if (!drawnItemsRef.current) {
      drawnItemsRef.current = new L.FeatureGroup();
      map.addLayer(drawnItemsRef.current);
    }

    return () => {
      if (drawnItemsRef.current && map) {
        map.removeLayer(drawnItemsRef.current);
        drawnItemsRef.current = null;
      }
    };
  }, [map]);

  // Handle drawing mode changes
  useEffect(() => {
    if (!map) return;

    // Clean up any existing draw handler
    if (currentDrawHandlerRef.current) {
      currentDrawHandlerRef.current.disable();
      currentDrawHandlerRef.current = null;
    }

    if (interactionMode !== "draw" || drawingMode === "none" || !isDrawing) {
      return;
    }

    // Create appropriate draw handler based on mode
    let handler: L.Draw.Polygon | L.Draw.Circle | L.Draw.Rectangle | null = null;

    // Cast to any to avoid type incompatibility between Leaflet Map and DrawMap
    const drawMap = map as unknown as L.DrawMap;

    switch (drawingMode) {
      case "polygon":
        handler = new L.Draw.Polygon(drawMap, {
          allowIntersection: false,
          showArea: true,
          ...DRAW_OPTIONS,
        });
        break;
      case "circle":
        handler = new L.Draw.Circle(drawMap, {
          showRadius: true,
          metric: true,
          ...DRAW_OPTIONS,
        });
        break;
      case "rectangle":
        handler = new L.Draw.Rectangle(drawMap, DRAW_OPTIONS);
        break;
      case "point":
        // Point drawing not implemented yet - could use L.Draw.Marker
        return;
    }

    if (handler) {
      currentDrawHandlerRef.current = handler;
      handler.enable();
    }

    return () => {
      if (handler) {
        handler.disable();
      }
    };
  }, [map, interactionMode, drawingMode, isDrawing]);

  // Listen for draw:created event
  useEffect(() => {
    if (!map) return;

    const handleDrawCreated = (e: L.LeafletEvent) => {
      const event = e as L.DrawEvents.Created;
      const layer = event.layer;

      // Clear previous drawings
      if (drawnItemsRef.current) {
        drawnItemsRef.current.clearLayers();
      }

      // Add new layer with drawn style
      if (layer instanceof L.Path) {
        layer.setStyle(DRAWN_STYLE);
      }
      drawnItemsRef.current?.addLayer(layer);

      // Convert to DrawnGeometry format using safe wrapper
      const geometry = safeConvertLayerToGeometry(layer, event.layerType);
      if (geometry) {
        completeDrawing(geometry);
      } else {
        console.error("Failed to convert drawn layer to geometry format");
        // Optionally show user-facing error message here
      }
    };

    map.on(L.Draw.Event.CREATED, handleDrawCreated);

    return () => {
      map.off(L.Draw.Event.CREATED, handleDrawCreated);
    };
  }, [map, completeDrawing]);

  // Render existing drawn geometry when it changes externally
  useEffect(() => {
    if (!drawnItemsRef.current) return;

    // Clear existing
    drawnItemsRef.current.clearLayers();

    if (!drawnGeometry) return;

    // Recreate the layer from stored geometry
    const layer = createLayerFromGeometry(drawnGeometry);
    if (layer) {
      if (layer instanceof L.Path) {
        layer.setStyle(DRAWN_STYLE);
      }
      drawnItemsRef.current.addLayer(layer);
    }
  }, [drawnGeometry]);

  // Handle clearing
  useEffect(() => {
    if (!drawnGeometry && drawnItemsRef.current) {
      drawnItemsRef.current.clearLayers();
    }
  }, [drawnGeometry]);

  return null;
}

/**
 * Safe wrapper for convertLayerToGeometry with error handling
 */
function safeConvertLayerToGeometry(
  layer: L.Layer,
  layerType: string
): DrawnGeometry | null {
  try {
    return convertLayerToGeometry(layer, layerType);
  } catch (error) {
    console.error("Failed to convert layer to geometry:", error);
    return null;
  }
}

/**
 * Convert a Leaflet layer to DrawnGeometry format
 */
function convertLayerToGeometry(
  layer: L.Layer,
  layerType: string
): DrawnGeometry | null {
  if (layerType === "circle" && layer instanceof L.Circle) {
    const center = layer.getLatLng();
    const radius = layer.getRadius();
    return {
      type: "Circle",
      coordinates: [[center.lng, center.lat]],
      radiusMeters: radius,
      center: [center.lng, center.lat],
    };
  }

  if (
    (layerType === "polygon" || layerType === "rectangle") &&
    layer instanceof L.Polygon
  ) {
    const latlngs = layer.getLatLngs()[0] as L.LatLng[];
    const coordinates = latlngs.map((ll) => [ll.lng, ll.lat]);
    // Close the polygon
    if (
      coordinates.length > 0 &&
      (coordinates[0][0] !== coordinates[coordinates.length - 1][0] ||
        coordinates[0][1] !== coordinates[coordinates.length - 1][1])
    ) {
      coordinates.push([...coordinates[0]]);
    }
    return {
      type: "Polygon",
      coordinates: [coordinates],
    };
  }

  return null;
}

/**
 * Create a Leaflet layer from DrawnGeometry
 */
function createLayerFromGeometry(geometry: DrawnGeometry): L.Layer | null {
  if (geometry.type === "Circle" && geometry.center && geometry.radiusMeters) {
    return L.circle([geometry.center[1], geometry.center[0]], {
      radius: geometry.radiusMeters,
    });
  }

  if (geometry.type === "Polygon" && Array.isArray(geometry.coordinates[0])) {
    const coords = geometry.coordinates[0] as number[][];
    const latlngs = coords.map((coord) => [coord[1], coord[0]] as L.LatLngTuple);
    return L.polygon(latlngs);
  }

  return null;
}

export default DrawingLayer;
