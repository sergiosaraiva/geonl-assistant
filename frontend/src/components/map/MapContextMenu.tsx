"use client";

import { useEffect, useRef } from "react";
import { BarChart3, Crosshair } from "lucide-react";

interface MapContextMenuProps {
  position: { x: number; y: number } | null;
  latLng: { lat: number; lng: number } | null;
  onAnalyze: (latLng: { lat: number; lng: number }) => void;
  onCenterMap: (latLng: { lat: number; lng: number }) => void;
  onClose: () => void;
}

export default function MapContextMenu({
  position,
  latLng,
  onAnalyze,
  onCenterMap,
  onClose,
}: MapContextMenuProps) {
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        onClose();
      }
    };

    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };

    if (position) {
      document.addEventListener("mousedown", handleClickOutside);
      document.addEventListener("keydown", handleEscape);
    }

    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [position, onClose]);

  if (!position || !latLng) {
    return null;
  }

  const handleAnalyze = () => {
    onAnalyze(latLng);
    onClose();
  };

  const handleCenterMap = () => {
    onCenterMap(latLng);
    onClose();
  };

  return (
    <div
      ref={menuRef}
      className="fixed z-[1000] min-w-[200px] rounded-lg border border-gray-200 bg-white shadow-lg"
      style={{
        left: `${position.x}px`,
        top: `${position.y}px`,
      }}
    >
      <div className="py-1">
        <button
          onClick={handleAnalyze}
          className="flex w-full items-center gap-3 px-4 py-2 text-sm text-gray-700 transition-colors hover:bg-gray-100"
        >
          <BarChart3 className="h-4 w-4" />
          <span>Analyze this location</span>
        </button>
        <button
          onClick={handleCenterMap}
          className="flex w-full items-center gap-3 px-4 py-2 text-sm text-gray-700 transition-colors hover:bg-gray-100"
        >
          <Crosshair className="h-4 w-4" />
          <span>Center map here</span>
        </button>
      </div>
    </div>
  );
}
