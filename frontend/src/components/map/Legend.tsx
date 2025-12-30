"use client";

/**
 * Legend Component
 * Displays a dynamic legend for the current visualization.
 * Shows color/size scales with labels for data-driven visualizations.
 */

import { useMemo } from "react";
import type { LegendItem } from "@/types/visualization";

export interface LegendProps {
  /** Legend title (usually the attribute name) */
  title: string;
  /** Legend items to display */
  items: LegendItem[];
  /** Position on map */
  position?: "bottomright" | "bottomleft" | "topright" | "topleft";
  /** Whether to show the legend */
  visible?: boolean;
  /** Optional class name for styling */
  className?: string;
}

/** Position classes for map overlay */
const POSITION_CLASSES: Record<NonNullable<LegendProps["position"]>, string> = {
  bottomright: "bottom-4 right-4",
  bottomleft: "bottom-4 left-4",
  topright: "top-16 right-4",
  topleft: "top-16 left-4",
};

export function Legend({
  title,
  items,
  position = "bottomright",
  visible = true,
  className = "",
}: LegendProps) {
  // Escape HTML for security
  const safeTitle = useMemo(() => {
    if (!title) return "";
    return title
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;")
      .replace(/_/g, " ")
      .replace(/\b\w/g, (l) => l.toUpperCase());
  }, [title]);

  // Don't render if not visible or no items
  if (!visible || !items || items.length === 0) {
    return null;
  }

  const positionClass = POSITION_CLASSES[position] || POSITION_CLASSES.bottomright;

  return (
    <div
      className={`absolute ${positionClass} z-[1000] bg-white rounded-lg shadow-lg p-2 sm:p-3 max-w-[160px] sm:max-w-[200px] ${className}`}
      role="region"
      aria-label={`Legend for ${safeTitle}`}
    >
      <h4 className="font-semibold text-sm mb-2 text-gray-800 border-b border-gray-200 pb-1">
        {safeTitle}
      </h4>
      <ul className="space-y-1" role="list" aria-label="Legend items">
        {items.map((item, idx) => (
          <li
            key={`${item.color}-${idx}`}
            className="flex items-center gap-2"
            role="listitem"
          >
            <span
              className="w-5 h-5 rounded border border-gray-300 flex-shrink-0"
              style={{ backgroundColor: item.color }}
              aria-hidden="true"
            />
            <span className="text-xs text-gray-600 truncate" title={item.label}>
              {item.label}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default Legend;
