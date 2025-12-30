"use client";

/**
 * TemporalLayer Component
 * Animates features over time based on a timestamp field.
 * Provides playback controls and timeline slider.
 */

import {
  useEffect,
  useRef,
  useCallback,
  useState,
  useMemo,
  memo,
} from "react";
import type L from "leaflet";

/** Props for TemporalLayer */
export interface TemporalLayerProps {
  /** GeoJSON data with temporal features */
  data: GeoJSON.FeatureCollection;
  /** Property name containing timestamp (ISO string or Unix timestamp) */
  timeField: string;
  /** Playback speed in milliseconds per time unit */
  playbackSpeed?: number;
  /** Time window size in milliseconds to show features */
  windowSize?: number;
  /** Color for point features */
  color?: string;
  /** Whether to auto-play on mount */
  autoPlay?: boolean;
  /** Callback when current time changes */
  onTimeChange?: (time: Date) => void;
  /** Callback when feature is clicked */
  onFeatureClick?: (feature: GeoJSON.Feature) => void;
}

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
  timeField: string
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

  // Sort to put time field first
  const sortedEntries = entries.sort(([a], [b]) => {
    if (a === timeField) return -1;
    if (b === timeField) return 1;
    return 0;
  });

  const rows = sortedEntries
    .slice(0, 8)
    .map(([key, value]) => {
      const displayKey = escapeHtml(
        key.replace(/_/g, " ").replace(/\b\w/g, (l) => l.toUpperCase())
      );
      let displayValue: string;
      if (key === timeField && value) {
        const date = new Date(value as string | number);
        displayValue = isNaN(date.getTime())
          ? escapeHtml(String(value))
          : date.toLocaleString();
      } else {
        displayValue = escapeHtml(
          value === null || value === undefined ? "N/A" : String(value)
        );
      }
      const isHighlighted = key === timeField;
      return `
        <tr${isHighlighted ? ' style="background-color: #dbeafe;"' : ""}>
          <td style="padding: 2px 8px 2px 0; font-size: 12px; color: #6b7280;${isHighlighted ? " font-weight: bold;" : ""}">${displayKey}</td>
          <td style="font-size: 12px; font-weight: ${isHighlighted ? "bold" : "500"};">${displayValue}</td>
        </tr>
      `;
    })
    .join("");

  return `<table style="font-size: 14px;"><tbody>${rows}</tbody></table>`;
}

/** Parse timestamp from various formats */
function parseTimestamp(value: unknown): number | null {
  if (value === null || value === undefined) return null;

  if (typeof value === "number") {
    // Unix timestamp (seconds or milliseconds)
    return value < 1e12 ? value * 1000 : value;
  }

  if (typeof value === "string") {
    const date = new Date(value);
    return isNaN(date.getTime()) ? null : date.getTime();
  }

  return null;
}

/** Inner hook component that accesses react-leaflet context */
function UseMapHook({
  onMapReady,
}: {
  onMapReady: (map: L.Map) => void;
}): null {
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

/** Map consumer component */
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

/** Temporal playback controls */
interface PlaybackControlsProps {
  isPlaying: boolean;
  currentTime: Date;
  minTime: Date;
  maxTime: Date;
  speed: number;
  onPlayPause: () => void;
  onTimeChange: (time: Date) => void;
  onSpeedChange: (speed: number) => void;
  onReset: () => void;
}

const PlaybackControls = memo(function PlaybackControls({
  isPlaying,
  currentTime,
  minTime,
  maxTime,
  speed,
  onPlayPause,
  onTimeChange,
  onSpeedChange,
  onReset,
}: PlaybackControlsProps) {
  const minMs = minTime.getTime();
  const maxMs = maxTime.getTime();
  const currentMs = currentTime.getTime();
  const progress = maxMs > minMs ? ((currentMs - minMs) / (maxMs - minMs)) * 100 : 0;

  const handleSliderChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = Number(e.target.value);
    const newTime = new Date(minMs + (value / 100) * (maxMs - minMs));
    onTimeChange(newTime);
  };

  const formatDate = (date: Date) => {
    return date.toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
    });
  };

  const formatTime = (date: Date) => {
    return date.toLocaleTimeString("en-US", {
      hour: "2-digit",
      minute: "2-digit",
    });
  };

  return (
    <div
      className="absolute bottom-12 sm:bottom-16 left-1/2 transform -translate-x-1/2 z-[1000] bg-white rounded-lg shadow-lg p-2 sm:p-3 min-w-[260px] sm:min-w-[300px] max-w-[95vw] sm:max-w-[90vw]"
      role="region"
      aria-label="Temporal animation controls"
    >
      {/* Current time display */}
      <div className="text-center mb-2">
        <div className="text-sm font-semibold text-gray-800">
          {formatDate(currentTime)}
        </div>
        <div className="text-xs text-gray-500">{formatTime(currentTime)}</div>
      </div>

      {/* Timeline slider */}
      <div className="mb-2">
        <input
          type="range"
          min="0"
          max="100"
          value={progress}
          onChange={handleSliderChange}
          className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-blue-500"
          aria-label="Timeline position"
        />
        <div className="flex justify-between text-xs text-gray-400 mt-1">
          <span>{formatDate(minTime)}</span>
          <span>{formatDate(maxTime)}</span>
        </div>
      </div>

      {/* Playback controls */}
      <div className="flex items-center justify-center gap-2">
        {/* Reset button */}
        <button
          onClick={onReset}
          className="p-1.5 rounded hover:bg-gray-100 transition-colors"
          aria-label="Reset to beginning"
          title="Reset"
        >
          <svg
            className="w-4 h-4 text-gray-600"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M11 19l-7-7 7-7m8 14l-7-7 7-7"
            />
          </svg>
        </button>

        {/* Play/Pause button */}
        <button
          onClick={onPlayPause}
          className="p-2 rounded-full bg-blue-500 text-white hover:bg-blue-600 transition-colors"
          aria-label={isPlaying ? "Pause" : "Play"}
        >
          {isPlaying ? (
            <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
              <path d="M6 4h4v16H6V4zm8 0h4v16h-4V4z" />
            </svg>
          ) : (
            <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
              <path d="M8 5v14l11-7z" />
            </svg>
          )}
        </button>

        {/* Speed control */}
        <select
          value={speed}
          onChange={(e) => onSpeedChange(Number(e.target.value))}
          className="px-2 py-1 text-xs border border-gray-300 rounded focus:outline-none focus:ring-2 focus:ring-blue-500"
          aria-label="Playback speed"
        >
          <option value={2000}>0.5x</option>
          <option value={1000}>1x</option>
          <option value={500}>2x</option>
          <option value={250}>4x</option>
        </select>
      </div>
    </div>
  );
});

export function TemporalLayer({
  data,
  timeField,
  playbackSpeed = 1000,
  windowSize = 86400000, // 24 hours in milliseconds
  color = "#3b82f6",
  autoPlay = false,
  onTimeChange,
  onFeatureClick,
}: TemporalLayerProps) {
  const markersLayerRef = useRef<L.FeatureGroup | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const animationRef = useRef<number | null>(null);
  const isMountedRef = useRef(true);

  const [isPlaying, setIsPlaying] = useState(autoPlay);
  const [currentTime, setCurrentTime] = useState<Date>(new Date());
  const [speed, setSpeed] = useState(playbackSpeed);

  // Validate and sanitize color
  const safeColor = isValidHexColor(color) ? color : "#3b82f6";

  // Stable callback ref for feature clicks
  const onFeatureClickRef = useRef(onFeatureClick);
  useEffect(() => {
    onFeatureClickRef.current = onFeatureClick;
  }, [onFeatureClick]);

  // Parse and sort features by time
  const { sortedFeatures, minTime, maxTime } = useMemo(() => {
    if (!data?.features?.length || !timeField) {
      return {
        sortedFeatures: [],
        minTime: new Date(),
        maxTime: new Date(),
      };
    }

    const featuresWithTime: Array<{
      feature: GeoJSON.Feature;
      timestamp: number;
    }> = [];

    data.features.forEach((feature) => {
      if (!feature?.properties) return;

      const timestamp = parseTimestamp(feature.properties[timeField]);
      if (timestamp !== null) {
        featuresWithTime.push({ feature, timestamp });
      }
    });

    if (featuresWithTime.length === 0) {
      return {
        sortedFeatures: [],
        minTime: new Date(),
        maxTime: new Date(),
      };
    }

    featuresWithTime.sort((a, b) => a.timestamp - b.timestamp);

    const minTimestamp = featuresWithTime[0].timestamp;
    const maxTimestamp = featuresWithTime[featuresWithTime.length - 1].timestamp;

    return {
      sortedFeatures: featuresWithTime,
      minTime: new Date(minTimestamp),
      maxTime: new Date(maxTimestamp),
    };
  }, [data, timeField]);

  // Initialize current time to min time
  useEffect(() => {
    if (sortedFeatures.length > 0) {
      setCurrentTime(minTime);
    }
  }, [sortedFeatures.length, minTime]);

  // Callback for map ready
  const handleMapReady = useCallback((map: L.Map) => {
    mapRef.current = map;
  }, []);

  // Animation loop
  useEffect(() => {
    if (!isPlaying) {
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
        animationRef.current = null;
      }
      return;
    }

    let lastTime = performance.now();
    const timeRange = maxTime.getTime() - minTime.getTime();
    if (timeRange <= 0) return;

    const animate = (now: number) => {
      if (!isMountedRef.current || !isPlaying) return;

      const delta = now - lastTime;
      lastTime = now;

      // Calculate time increment based on speed
      const timeIncrement = (delta / speed) * (timeRange / 100);

      setCurrentTime((prev) => {
        const newTime = new Date(prev.getTime() + timeIncrement);
        if (newTime.getTime() >= maxTime.getTime()) {
          setIsPlaying(false);
          return maxTime;
        }
        return newTime;
      });

      animationRef.current = requestAnimationFrame(animate);
    };

    animationRef.current = requestAnimationFrame(animate);

    return () => {
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
        animationRef.current = null;
      }
    };
  }, [isPlaying, speed, minTime, maxTime]);

  // Notify parent of time changes
  useEffect(() => {
    if (onTimeChange) {
      onTimeChange(currentTime);
    }
  }, [currentTime, onTimeChange]);

  // Update visible features based on current time
  useEffect(() => {
    if (typeof window === "undefined") return;
    if (!sortedFeatures.length) return;

    const updateFeatures = async () => {
      const map = mapRef.current;
      if (!map) {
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

      const leaflet = (await import("leaflet")).default;

      if (!isMountedRef.current) return;

      // Clear existing markers
      if (markersLayerRef.current) {
        currentMap.removeLayer(markersLayerRef.current);
        markersLayerRef.current = null;
      }

      // Create new feature group
      const markersLayer = leaflet.featureGroup();

      const currentMs = currentTime.getTime();
      const windowStart = currentMs - windowSize;

      // Add features within time window
      sortedFeatures.forEach(({ feature, timestamp }) => {
        // Feature is visible if timestamp is within window and before current time
        if (timestamp > windowStart && timestamp <= currentMs) {
          if (
            !feature.geometry ||
            (feature.geometry.type !== "Point" &&
              feature.geometry.type !== "MultiPoint")
          ) {
            return;
          }

          const geometry = feature.geometry as GeoJSON.Point;
          const [lng, lat] = geometry.coordinates;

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

          // Calculate opacity based on age (newer = more opaque)
          const age = currentMs - timestamp;
          const opacity = Math.max(0.3, 1 - age / windowSize);

          const marker = leaflet.circleMarker([lat, lng], {
            radius: 8,
            fillColor: safeColor,
            fillOpacity: opacity,
            color: "#ffffff",
            weight: 2,
            opacity: opacity,
          });

          const popupContent = createPopupContent(feature.properties, timeField);
          marker.bindPopup(popupContent);

          marker.on("click", () => {
            if (onFeatureClickRef.current) {
              onFeatureClickRef.current(feature);
            }
          });

          markersLayer.addLayer(marker);
        }
      });

      if (!isMountedRef.current) return;

      currentMap.addLayer(markersLayer);
      markersLayerRef.current = markersLayer;
    };

    updateFeatures().catch(console.error);

    return () => {
      if (markersLayerRef.current && mapRef.current) {
        try {
          mapRef.current.removeLayer(markersLayerRef.current);
        } catch {
          // Map may already be destroyed
        }
        markersLayerRef.current = null;
      }
    };
  }, [sortedFeatures, currentTime, windowSize, safeColor, timeField]);

  // Cleanup on unmount
  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
      }
    };
  }, []);

  // Handler functions for controls
  const handlePlayPause = useCallback(() => {
    setIsPlaying((prev) => !prev);
  }, []);

  const handleTimeChange = useCallback((time: Date) => {
    setCurrentTime(time);
    setIsPlaying(false);
  }, []);

  const handleSpeedChange = useCallback((newSpeed: number) => {
    setSpeed(newSpeed);
  }, []);

  const handleReset = useCallback(() => {
    setCurrentTime(minTime);
    setIsPlaying(false);
  }, [minTime]);

  // Don't render controls if no temporal data
  if (sortedFeatures.length === 0) {
    return <MapConsumer onMapReady={handleMapReady} />;
  }

  return (
    <>
      <MapConsumer onMapReady={handleMapReady} />
      <PlaybackControls
        isPlaying={isPlaying}
        currentTime={currentTime}
        minTime={minTime}
        maxTime={maxTime}
        speed={speed}
        onPlayPause={handlePlayPause}
        onTimeChange={handleTimeChange}
        onSpeedChange={handleSpeedChange}
        onReset={handleReset}
      />
    </>
  );
}

export default TemporalLayer;
