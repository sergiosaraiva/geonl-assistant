"use client";

import { useEffect } from "react";
import { Button } from "@/components/ui/button";
import { useAppStore } from "@/stores/appStore";
import { useOperation } from "@/hooks/useOperation";
import type { TemporaryLayer } from "@/types";

interface LayerPanelProps {
  onExportLayer?: (layer: TemporaryLayer) => void;
}

export function LayerPanel({ onExportLayer }: LayerPanelProps) {
  const {
    temporaryLayers,
    visibleTempLayers,
    toggleTempLayerVisibility,
  } = useAppStore();
  const { deleteLayer, refreshLayers } = useOperation();

  // Refresh layers on mount
  useEffect(() => {
    refreshLayers();
  }, [refreshLayers]);

  if (temporaryLayers.length === 0) {
    return (
      <div className="p-4 text-sm text-muted-foreground">
        <p>No result layers yet.</p>
        <p className="mt-1">
          Run a geometric operation like &quot;Create 500m buffers around
          hospitals&quot; to create one.
        </p>
      </div>
    );
  }

  return (
    <div className="p-2 space-y-2">
      <h3 className="text-sm font-semibold px-2">Result Layers</h3>

      {temporaryLayers.map((layer) => (
        <div
          key={layer.layer_id}
          className="flex items-center justify-between p-2 rounded-lg hover:bg-muted transition-colors"
        >
          <div className="flex items-center gap-2 min-w-0 flex-1">
            {/* Visibility toggle */}
            <Button
              variant="ghost"
              size="icon"
              className="h-6 w-6 flex-shrink-0"
              onClick={() => toggleTempLayerVisibility(layer.layer_id)}
              title={
                visibleTempLayers.includes(layer.layer_id)
                  ? "Hide layer"
                  : "Show layer"
              }
            >
              {visibleTempLayers.includes(layer.layer_id) ? (
                <svg
                  className="h-4 w-4"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"
                  />
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"
                  />
                </svg>
              ) : (
                <svg
                  className="h-4 w-4 text-muted-foreground"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.88 9.88l-3.29-3.29m7.532 7.532l3.29 3.29M3 3l3.59 3.59m0 0A9.953 9.953 0 0112 5c4.478 0 8.268 2.943 9.543 7a10.025 10.025 0 01-4.132 5.411m0 0L21 21"
                  />
                </svg>
              )}
            </Button>

            {/* Layer info */}
            <div className="min-w-0">
              <p className="text-sm font-medium truncate" title={layer.name}>
                ${layer.name}
              </p>
              <p className="text-xs text-muted-foreground">
                {layer.feature_count} features &bull; {layer.geometry_type}
              </p>
            </div>
          </div>

          {/* Actions */}
          <div className="flex items-center gap-1 flex-shrink-0">
            {/* Export button */}
            {onExportLayer && (
              <Button
                variant="ghost"
                size="icon"
                className="h-6 w-6"
                onClick={() => onExportLayer(layer)}
                title="Export layer"
              >
                <svg
                  className="h-3 w-3"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"
                  />
                </svg>
              </Button>
            )}

            {/* Delete button */}
            <Button
              variant="ghost"
              size="icon"
              className="h-6 w-6 text-destructive hover:text-destructive"
              onClick={() => deleteLayer(layer.layer_id)}
              title="Delete layer"
            >
              <svg
                className="h-3 w-3"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"
                />
              </svg>
            </Button>
          </div>
        </div>
      ))}

      <p className="text-xs text-muted-foreground px-2 pt-2">
        Layers expire after 2 hours. Reference in queries with{" "}
        <code className="bg-muted px-1 rounded">$name</code>.
      </p>
    </div>
  );
}
