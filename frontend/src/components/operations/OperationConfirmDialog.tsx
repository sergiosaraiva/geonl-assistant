"use client";

import { useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { OperationPreview } from "@/types";

interface OperationConfirmDialogProps {
  preview: OperationPreview | null;
  isOpen: boolean;
  onConfirm: (outputName?: string) => void;
  onCancel: () => void;
  isExecuting: boolean;
}

export function OperationConfirmDialog({
  preview,
  isOpen,
  onConfirm,
  onCancel,
  isExecuting,
}: OperationConfirmDialogProps) {
  const [outputName, setOutputName] = useState("");

  if (!preview) return null;

  // Generate default output name from description
  const defaultName = preview.description
    .split(" ")
    .slice(0, 3)
    .join("_")
    .toLowerCase()
    .replace(/[^a-z0-9_]/g, "");

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && onCancel()}>
      <DialogContent className="sm:max-w-[500px]">
        <DialogHeader>
          <DialogTitle>Confirm Operation</DialogTitle>
        </DialogHeader>

        <div className="space-y-4 py-4">
          {/* Operation Description */}
          <div className="bg-muted p-4 rounded-lg">
            <p className="text-sm font-medium">{preview.description}</p>
            <p className="text-xs text-muted-foreground mt-1">
              Type: {preview.operation_type.replace("_", " ")}
            </p>
          </div>

          {/* Stats */}
          <div className="grid grid-cols-2 gap-4">
            <div className="flex items-center gap-2">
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
                  d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10"
                />
              </svg>
              <span className="text-sm">
                ~{preview.estimated_features.toLocaleString()} features
              </span>
            </div>
            <div className="flex items-center gap-2">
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
                  d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"
                />
              </svg>
              <span className="text-sm">
                ~{(preview.estimated_execution_time_ms / 1000).toFixed(1)}s
              </span>
            </div>
          </div>

          {/* Source info */}
          <p className="text-xs text-muted-foreground">
            Processing {preview.source_feature_count.toLocaleString()} source
            features
          </p>

          {/* Warnings */}
          {preview.warnings.length > 0 && (
            <div className="bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-800 rounded-lg p-3">
              <div className="flex items-start gap-2">
                <svg
                  className="h-4 w-4 text-yellow-600 dark:text-yellow-500 mt-0.5 flex-shrink-0"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"
                  />
                </svg>
                <div className="text-sm text-yellow-800 dark:text-yellow-200">
                  {preview.warnings.map((warning, i) => (
                    <p key={i}>{warning}</p>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Output Name */}
          <div className="space-y-2">
            <Label htmlFor="output-name">Result layer name (optional)</Label>
            <Input
              id="output-name"
              value={outputName}
              onChange={(e) => setOutputName(e.target.value)}
              placeholder={defaultName}
            />
            <p className="text-xs text-muted-foreground">
              Reference this layer in follow-up queries using{" "}
              <code className="bg-muted px-1 rounded">
                ${outputName || defaultName}
              </code>
            </p>
          </div>
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={onCancel} disabled={isExecuting}>
            Cancel
          </Button>
          <Button
            onClick={() => onConfirm(outputName || undefined)}
            disabled={isExecuting}
          >
            {isExecuting ? (
              <>
                <svg
                  className="animate-spin -ml-1 mr-2 h-4 w-4"
                  fill="none"
                  viewBox="0 0 24 24"
                >
                  <circle
                    className="opacity-25"
                    cx="12"
                    cy="12"
                    r="10"
                    stroke="currentColor"
                    strokeWidth="4"
                  />
                  <path
                    className="opacity-75"
                    fill="currentColor"
                    d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                  />
                </svg>
                Executing...
              </>
            ) : (
              "Confirm & Execute"
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
