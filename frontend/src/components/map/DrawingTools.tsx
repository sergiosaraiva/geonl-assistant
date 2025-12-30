"use client";

/**
 * Drawing Tools Component
 *
 * Toolbar for controlling map drawing and selection modes.
 * Positioned absolutely over the map.
 */

import { useCallback } from "react";
import { Button } from "@/components/ui/button";
import {
  Pentagon,
  Circle,
  Square,
  MousePointer,
  Hand,
  Trash2,
} from "lucide-react";
import {
  useMapInteractionStore,
  type DrawingMode,
} from "@/stores/mapInteractionStore";
import { cn } from "@/lib/utils";

interface DrawingToolsProps {
  position?: "topleft" | "topright";
  className?: string;
}

const TOOL_CONFIG: Array<{
  id: DrawingMode | "select" | "pan";
  icon: typeof Pentagon;
  label: string;
}> = [
  { id: "pan", icon: Hand, label: "Pan" },
  { id: "select", icon: MousePointer, label: "Select" },
  { id: "polygon", icon: Pentagon, label: "Draw Polygon" },
  { id: "circle", icon: Circle, label: "Draw Circle" },
  { id: "rectangle", icon: Square, label: "Draw Rectangle" },
];

export function DrawingTools({
  position = "topleft",
  className,
}: DrawingToolsProps) {
  const {
    interactionMode,
    drawingMode,
    setInteractionMode,
    startDrawing,
    clearAll,
    hasSpatialContext,
  } = useMapInteractionStore();

  const positionClasses = {
    topleft: "left-2 top-16",
    topright: "right-2 top-16",
  };

  const handleToolClick = useCallback(
    (toolId: DrawingMode | "select" | "pan") => {
      if (toolId === "pan") {
        setInteractionMode("pan");
      } else if (toolId === "select") {
        setInteractionMode("select");
      } else {
        startDrawing(toolId as DrawingMode);
      }
    },
    [setInteractionMode, startDrawing]
  );

  const isActive = (toolId: string) => {
    if (toolId === "pan" && interactionMode === "pan") return true;
    if (toolId === "select" && interactionMode === "select") return true;
    if (toolId === drawingMode && interactionMode === "draw") return true;
    return false;
  };

  const hasContext = hasSpatialContext();

  return (
    <div
      className={cn(
        "absolute z-[1000] flex flex-col gap-1 rounded-lg bg-background/95 p-1 shadow-lg backdrop-blur",
        positionClasses[position],
        className
      )}
    >
      {TOOL_CONFIG.map(({ id, icon: Icon, label }) => (
        <Button
          key={id}
          variant={isActive(id) ? "default" : "ghost"}
          size="icon"
          className="h-9 w-9"
          onClick={() => handleToolClick(id)}
          title={label}
        >
          <Icon className="h-4 w-4" />
        </Button>
      ))}

      {hasContext && (
        <>
          <div className="my-1 h-px bg-border" />
          <Button
            variant="ghost"
            size="icon"
            className="h-9 w-9 text-destructive hover:text-destructive"
            onClick={clearAll}
            title="Clear Selection"
          >
            <Trash2 className="h-4 w-4" />
          </Button>
        </>
      )}
    </div>
  );
}
