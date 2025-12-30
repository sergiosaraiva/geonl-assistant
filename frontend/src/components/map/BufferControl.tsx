"use client";

/**
 * Buffer Control Component
 *
 * Slider for adjusting buffer distance around selected features.
 * Positioned at the bottom of the map, only visible when features are selected.
 */

import { useCallback } from "react";
import { Button } from "@/components/ui/button";
import { useMapInteractionStore } from "@/stores/mapInteractionStore";
import { cn } from "@/lib/utils";

interface BufferControlProps {
  position?: "bottomleft" | "bottomcenter" | "bottomright";
  className?: string;
}

const BUFFER_PRESETS = [
  { label: "100m", value: 100 },
  { label: "500m", value: 500 },
  { label: "1km", value: 1000 },
  { label: "5km", value: 5000 },
];

const positionClasses = {
  bottomleft: "bottom-4 left-4",
  bottomcenter: "bottom-4 left-1/2 -translate-x-1/2",
  bottomright: "bottom-4 right-4",
};

export function BufferControl({
  position = "bottomcenter",
  className,
}: BufferControlProps) {
  const { selectedFeatures, bufferMeters, setBufferMeters } =
    useMapInteractionStore();

  const handlePresetClick = useCallback(
    (value: number) => {
      setBufferMeters(bufferMeters === value ? null : value);
    },
    [bufferMeters, setBufferMeters]
  );

  const handleSliderChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const value = parseInt(e.target.value, 10);
      setBufferMeters(value === 0 ? null : value);
    },
    [setBufferMeters]
  );

  const formatDistance = (meters: number): string => {
    if (meters >= 1000) {
      return `${(meters / 1000).toFixed(1)}km`;
    }
    return `${meters}m`;
  };

  // Only show when features are selected
  if (selectedFeatures.length === 0) {
    return null;
  }

  return (
    <div
      className={cn(
        "absolute z-[1000] flex flex-col gap-2 rounded-lg bg-background/95 p-3 shadow-lg backdrop-blur",
        positionClasses[position],
        className
      )}
    >
      <div className="text-xs font-medium text-muted-foreground">
        Buffer Distance
      </div>

      {/* Preset buttons */}
      <div className="flex gap-1">
        {BUFFER_PRESETS.map(({ label, value }) => (
          <Button
            key={value}
            variant={bufferMeters === value ? "default" : "outline"}
            size="sm"
            className="h-7 px-2 text-xs"
            onClick={() => handlePresetClick(value)}
          >
            {label}
          </Button>
        ))}
      </div>

      {/* Custom slider */}
      <div className="flex items-center gap-2">
        <input
          type="range"
          min="0"
          max="10000"
          step="100"
          value={bufferMeters || 0}
          onChange={handleSliderChange}
          className="h-2 w-32 cursor-pointer appearance-none rounded-lg bg-muted accent-primary"
        />
        <span className="min-w-[4rem] text-xs font-medium">
          {bufferMeters ? formatDistance(bufferMeters) : "None"}
        </span>
      </div>
    </div>
  );
}

export default BufferControl;
