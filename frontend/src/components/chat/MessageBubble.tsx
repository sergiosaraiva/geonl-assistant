"use client";

import { cn } from "@/lib/utils";
import { Badge, Skeleton } from "@/components/ui";
import type { Message } from "@/types";
import { MapPin, Clock, AlertCircle, Lightbulb } from "lucide-react";

interface MessageBubbleProps {
  message: Message;
  onSuggestionClick?: (suggestion: string) => void;
}

export function MessageBubble({ message, onSuggestionClick }: MessageBubbleProps) {
  const isUser = message.role === "user";

  return (
    <div
      className={cn(
        "flex w-full",
        isUser ? "justify-end" : "justify-start"
      )}
    >
      <div
        className={cn(
          "max-w-[85%] rounded-lg px-4 py-3",
          isUser
            ? "bg-primary text-primary-foreground"
            : "bg-muted text-foreground"
        )}
      >
        {message.isLoading ? (
          <div className="space-y-2">
            <Skeleton className="h-4 w-48" />
            <Skeleton className="h-4 w-36" />
          </div>
        ) : (
          <>
            <p className="whitespace-pre-wrap text-sm">{message.content}</p>

            {/* Error display */}
            {message.error && (
              <div className="mt-2 flex items-start gap-2 rounded bg-destructive/10 p-2 text-destructive">
                <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" />
                <span className="text-xs">{message.error}</span>
              </div>
            )}

            {/* GeoJSON result indicator */}
            {message.geojson && message.geojson.features?.length > 0 && (
              <div className="mt-2 flex items-center gap-2 text-xs opacity-80">
                <MapPin className="h-3 w-3" />
                <span>{message.geojson.features.length} features on map</span>
              </div>
            )}

            {/* Suggestions */}
            {message.suggestions && message.suggestions.length > 0 && (
              <div className="mt-3 space-y-2">
                <div className="flex items-center gap-1 text-xs opacity-70">
                  <Lightbulb className="h-3 w-3" />
                  <span>Try asking:</span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {message.suggestions.map((suggestion, idx) => (
                    <button
                      key={idx}
                      onClick={() => onSuggestionClick?.(suggestion)}
                      className="rounded-full bg-background/50 px-2.5 py-1 text-xs transition hover:bg-background/80"
                    >
                      {suggestion}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Timestamp */}
            <div className="mt-2 flex items-center gap-1 text-xs opacity-50">
              <Clock className="h-3 w-3" />
              <span>
                {new Date(message.timestamp).toLocaleTimeString([], {
                  hour: "2-digit",
                  minute: "2-digit",
                })}
              </span>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
