"use client";

/**
 * ViewToggle Component
 * Toggle button to switch between 2D and 3D map views.
 */

import { useCallback, useEffect, useState } from "react";
import { useAppStore } from "@/stores/appStore";
import { detectWebGLCapabilities } from "@/types/visualization3d";

interface ViewToggleProps {
  className?: string;
  position?: "topleft" | "topright" | "bottomleft" | "bottomright";
}

export function ViewToggle({
  className = "",
  position = "topright",
}: ViewToggleProps) {
  const { is3DEnabled, toggle3DView, sync2DTo3D } = useAppStore();
  const [webglSupported, setWebglSupported] = useState(true);
  const [isAnimating, setIsAnimating] = useState(false);

  // Check WebGL support on mount
  useEffect(() => {
    const capabilities = detectWebGLCapabilities();
    setWebglSupported(capabilities.supported);
  }, []);

  // Handle toggle with animation
  const handleToggle = useCallback(() => {
    if (!webglSupported) return;

    setIsAnimating(true);

    // Sync view state before switching
    if (!is3DEnabled) {
      sync2DTo3D();
    }

    toggle3DView();

    // Remove animation class after transition
    setTimeout(() => {
      setIsAnimating(false);
    }, 300);
  }, [webglSupported, is3DEnabled, sync2DTo3D, toggle3DView]);

  // Position classes
  const positionClasses = {
    topleft: "top-4 left-4",
    topright: "top-4 right-4",
    bottomleft: "bottom-4 left-4",
    bottomright: "bottom-4 right-4",
  };

  // Don't render if WebGL not supported
  if (!webglSupported) {
    return null;
  }

  return (
    <div
      className={`absolute z-[1000] ${positionClasses[position]} ${className}`}
    >
      <button
        onClick={handleToggle}
        disabled={!webglSupported}
        className={`
          flex items-center gap-2 rounded-lg bg-white px-3 py-2
          shadow-md transition-all duration-200
          hover:bg-gray-50 hover:shadow-lg
          focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2
          disabled:cursor-not-allowed disabled:opacity-50
          ${isAnimating ? "scale-95" : "scale-100"}
        `}
        title={is3DEnabled ? "Switch to 2D view" : "Switch to 3D view"}
        aria-label={is3DEnabled ? "Switch to 2D view" : "Switch to 3D view"}
        aria-pressed={is3DEnabled}
      >
        {/* Icon */}
        <span className="relative h-5 w-5">
          {is3DEnabled ? (
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-5 w-5 text-blue-600"
            >
              {/* 2D icon - flat square */}
              <rect x="3" y="3" width="18" height="18" rx="2" />
              <line x1="3" y1="12" x2="21" y2="12" />
              <line x1="12" y1="3" x2="12" y2="21" />
            </svg>
          ) : (
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-5 w-5 text-gray-600"
            >
              {/* 3D icon - cube */}
              <path d="M12 2L2 7l10 5 10-5-10-5z" />
              <path d="M2 17l10 5 10-5" />
              <path d="M2 12l10 5 10-5" />
            </svg>
          )}
        </span>

        {/* Label */}
        <span className="text-sm font-medium text-gray-700">
          {is3DEnabled ? "2D" : "3D"}
        </span>

        {/* Active indicator */}
        {is3DEnabled && (
          <span className="absolute -right-1 -top-1 h-2 w-2 rounded-full bg-blue-500" />
        )}
      </button>
    </div>
  );
}

/**
 * Compact version of ViewToggle (icon only)
 */
export function ViewToggleCompact({
  className = "",
  position = "topright",
}: ViewToggleProps) {
  const { is3DEnabled, toggle3DView, sync2DTo3D } = useAppStore();
  const [webglSupported, setWebglSupported] = useState(true);

  useEffect(() => {
    const capabilities = detectWebGLCapabilities();
    setWebglSupported(capabilities.supported);
  }, []);

  const handleToggle = useCallback(() => {
    if (!webglSupported) return;
    if (!is3DEnabled) {
      sync2DTo3D();
    }
    toggle3DView();
  }, [webglSupported, is3DEnabled, sync2DTo3D, toggle3DView]);

  const positionClasses = {
    topleft: "top-4 left-4",
    topright: "top-4 right-4",
    bottomleft: "bottom-4 left-4",
    bottomright: "bottom-4 right-4",
  };

  if (!webglSupported) return null;

  return (
    <div
      className={`absolute z-[1000] ${positionClasses[position]} ${className}`}
    >
      <button
        onClick={handleToggle}
        className={`
          flex h-10 w-10 items-center justify-center rounded-lg
          bg-white shadow-md transition-all duration-200
          hover:bg-gray-50 hover:shadow-lg
          focus:outline-none focus:ring-2 focus:ring-blue-500
          ${is3DEnabled ? "ring-2 ring-blue-500" : ""}
        `}
        title={is3DEnabled ? "Switch to 2D" : "Switch to 3D"}
        aria-label={is3DEnabled ? "Switch to 2D view" : "Switch to 3D view"}
        aria-pressed={is3DEnabled}
      >
        <span
          className={`text-sm font-bold ${is3DEnabled ? "text-blue-600" : "text-gray-600"}`}
        >
          {is3DEnabled ? "2D" : "3D"}
        </span>
      </button>
    </div>
  );
}

export default ViewToggle;
