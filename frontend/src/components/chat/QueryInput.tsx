"use client";

import { useState, useRef, useEffect, useMemo } from "react";
import { Button, Textarea } from "@/components/ui";
import { Send, Loader2, MapPin, X, Pentagon, Circle as CircleIcon } from "lucide-react";
import { useMapInteractionStore } from "@/stores/mapInteractionStore";

interface QueryInputProps {
  onSubmit: (query: string) => void;
  isLoading?: boolean;
  disabled?: boolean;
  placeholder?: string;
}

export function QueryInput({
  onSubmit,
  isLoading = false,
  disabled = false,
  placeholder = 'Ask a question like "Show all parks in Manhattan"',
}: QueryInputProps) {
  const [query, setQuery] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Get spatial context state
  const { drawnGeometry, selectedFeatures, hasSpatialContext, clearAll } =
    useMapInteractionStore();

  // Determine context description
  const contextDescription = useMemo(() => {
    if (drawnGeometry) {
      switch (drawnGeometry.type) {
        case "Polygon":
          return "Drawn area";
        case "Circle":
          const radius = drawnGeometry.radiusMeters;
          if (radius && radius >= 1000) {
            return `${(radius / 1000).toFixed(1)}km radius`;
          }
          return `${radius?.toFixed(0) || 0}m radius`;
        default:
          return "Drawn shape";
      }
    }
    if (selectedFeatures.length > 0) {
      return `${selectedFeatures.length} feature${selectedFeatures.length > 1 ? "s" : ""} selected`;
    }
    return null;
  }, [drawnGeometry, selectedFeatures]);

  const hasContext = hasSpatialContext();

  // Dynamic placeholder based on context
  const dynamicPlaceholder = hasContext
    ? 'Try "Find restaurants in this area" or "Show nearby parks"'
    : placeholder;

  // Auto-resize textarea
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 120)}px`;
    }
  }, [query]);

  const handleSubmit = () => {
    const trimmedQuery = query.trim();
    if (trimmedQuery && !isLoading && !disabled) {
      onSubmit(trimmedQuery);
      setQuery("");
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  // Get icon for context type
  const ContextIcon = drawnGeometry?.type === "Circle" ? CircleIcon : Pentagon;

  return (
    <div className="flex flex-col gap-2">
      {/* Spatial context indicator */}
      {hasContext && contextDescription && (
        <div className="flex items-center gap-2 rounded-md bg-blue-50 px-3 py-2 text-sm text-blue-700 dark:bg-blue-950 dark:text-blue-300">
          {drawnGeometry ? (
            <ContextIcon className="h-4 w-4 shrink-0" />
          ) : (
            <MapPin className="h-4 w-4 shrink-0" />
          )}
          <span className="flex-1">{contextDescription}</span>
          <Button
            variant="ghost"
            size="icon"
            className="h-6 w-6 shrink-0 text-blue-600 hover:bg-blue-100 hover:text-blue-800 dark:text-blue-400 dark:hover:bg-blue-900"
            onClick={clearAll}
            title="Clear selection"
          >
            <X className="h-4 w-4" />
          </Button>
        </div>
      )}

      {/* Input row */}
      <div className="flex gap-2">
        <Textarea
          ref={textareaRef}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={dynamicPlaceholder}
          disabled={isLoading || disabled}
          className="min-h-[44px] max-h-[120px] resize-none"
          rows={1}
        />
        <Button
          onClick={handleSubmit}
          disabled={!query.trim() || isLoading || disabled}
          size="icon"
          className="h-[44px] w-[44px] shrink-0"
        >
          {isLoading ? (
            <Loader2 className="h-5 w-5 animate-spin" />
          ) : (
            <Send className="h-5 w-5" />
          )}
        </Button>
      </div>
    </div>
  );
}
