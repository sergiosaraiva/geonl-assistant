"use client";

import { useAnalyticsStore } from "@/stores/analyticsStore";
import AnalyticsDashboard from "./AnalyticsDashboard";

export default function AnalyticsSlidePanel() {
  const { isPanelOpen, selectedLocation, closePanel, setCatchmentPolygon } =
    useAnalyticsStore();

  return (
    <>
      {/* Backdrop */}
      {isPanelOpen && (
        <div
          className="fixed inset-0 bg-black/30 z-40 transition-opacity duration-300"
          onClick={closePanel}
        />
      )}

      {/* Slide-in Panel */}
      <div
        className={`
          fixed top-0 right-0 h-full z-50
          w-full md:w-[400px]
          bg-white shadow-2xl
          transition-transform duration-300 ease-in-out
          ${isPanelOpen ? "translate-x-0" : "translate-x-full"}
        `}
      >
        {selectedLocation && (
          <AnalyticsDashboard
            location={selectedLocation}
            onClose={closePanel}
            onCatchmentGenerated={setCatchmentPolygon}
          />
        )}
      </div>
    </>
  );
}
