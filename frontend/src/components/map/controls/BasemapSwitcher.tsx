"use client";

/**
 * BasemapSwitcher Component
 * Provides UI controls for switching between different basemap tile layers.
 * Also exports BasemapTileLayer for use in MapContainer.
 */

import { useEffect, useCallback, useRef, useState } from "react";
import type { BasemapType, BasemapConfig } from "@/types/visualization";
import type L from "leaflet";

/** Basemap configurations */
export const BASEMAPS: Record<BasemapType, BasemapConfig> = {
  street: {
    id: "street",
    name: "Street",
    url: "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
    attribution:
      '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    maxZoom: 19,
  },
  satellite: {
    id: "satellite",
    name: "Satellite",
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attribution: '&copy; <a href="https://www.esri.com/">Esri</a>',
    maxZoom: 18,
  },
  terrain: {
    id: "terrain",
    name: "Terrain",
    url: "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png",
    attribution: '&copy; <a href="https://opentopomap.org">OpenTopoMap</a>',
    maxZoom: 17,
  },
};

/** Props for BasemapControl UI component */
export interface BasemapControlProps {
  /** Current selected basemap */
  current: BasemapType;
  /** Callback when basemap changes */
  onChange: (basemap: BasemapType) => void;
  /** Optional class name for styling */
  className?: string;
}

/**
 * BasemapControl - UI control for switching basemaps
 * Renders as a button group in the top-right of the map
 */
export function BasemapControl({
  current,
  onChange,
  className = "",
}: BasemapControlProps) {
  const basemapOptions: BasemapType[] = ["street", "satellite", "terrain"];

  return (
    <div
      className={`absolute top-2 right-2 sm:top-4 sm:right-4 z-[1000] bg-white rounded-lg shadow-lg p-1 ${className}`}
      role="group"
      aria-label="Basemap selection"
    >
      <div className="flex gap-1">
        {basemapOptions.map((type) => (
          <button
            key={type}
            onClick={() => onChange(type)}
            className={`px-3 py-1.5 text-xs font-medium rounded transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-1 ${
              current === type
                ? "bg-blue-500 text-white"
                : "bg-gray-100 text-gray-700 hover:bg-gray-200"
            }`}
            aria-pressed={current === type}
            aria-label={`Select ${BASEMAPS[type].name} basemap`}
          >
            {BASEMAPS[type].name}
          </button>
        ))}
      </div>
    </div>
  );
}

/** Props for BasemapTileLayer component */
export interface BasemapTileLayerProps {
  /** Basemap type to display */
  basemap: BasemapType;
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

/** Map consumer to get map reference */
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

/**
 * BasemapTileLayer - Manages the basemap tile layer on the map
 * Should be placed inside MapContainer
 */
export function BasemapTileLayer({ basemap }: BasemapTileLayerProps) {
  const tileLayerRef = useRef<L.TileLayer | null>(null);
  const mapRef = useRef<L.Map | null>(null);

  const handleMapReady = useCallback((map: L.Map) => {
    mapRef.current = map;
  }, []);

  useEffect(() => {
    if (typeof window === "undefined") return;
    if (!mapRef.current) return;

    const initializeTileLayer = async () => {
      const map = mapRef.current;
      if (!map) return;

      const leaflet = (await import("leaflet")).default;
      const config = BASEMAPS[basemap];

      // Remove existing tile layer
      if (tileLayerRef.current) {
        map.removeLayer(tileLayerRef.current);
        tileLayerRef.current = null;
      }

      // Add new tile layer
      const tileLayer = leaflet.tileLayer(config.url, {
        attribution: config.attribution,
        maxZoom: config.maxZoom,
      });

      tileLayer.addTo(map);
      // Move to back so data layers are on top
      tileLayer.bringToBack();
      tileLayerRef.current = tileLayer;
    };

    initializeTileLayer().catch(console.error);

    return () => {
      if (tileLayerRef.current && mapRef.current) {
        try {
          mapRef.current.removeLayer(tileLayerRef.current);
        } catch {
          // Map may already be destroyed
        }
        tileLayerRef.current = null;
      }
    };
  }, [basemap]);

  return <MapConsumer onMapReady={handleMapReady} />;
}

export default BasemapControl;
