"use client";

import { Button, Card } from "@/components/ui";
import {
  Play,
  XCircle,
  Database,
  Circle,
  Merge,
  Scissors,
  Calculator,
  Star,
  Filter,
  Loader2,
  ChevronRight,
} from "lucide-react";
import type { WorkflowPlan, PlannedStep } from "@/types";

interface PlanPreviewProps {
  plan: WorkflowPlan;
  onExecute: () => void;
  onCancel: () => void;
  isExecuting: boolean;
}

const operationIcons: Record<string, React.ReactNode> = {
  spatial_query: <Database className="h-4 w-4" />,
  buffer: <Circle className="h-4 w-4" />,
  intersection: <Merge className="h-4 w-4" />,
  union: <Merge className="h-4 w-4" />,
  difference: <Scissors className="h-4 w-4" />,
  aggregate: <Calculator className="h-4 w-4" />,
  score: <Star className="h-4 w-4" />,
  filter: <Filter className="h-4 w-4" />,
};

const operationColors: Record<string, string> = {
  spatial_query: "bg-blue-500",
  buffer: "bg-green-500",
  intersection: "bg-purple-500",
  union: "bg-purple-500",
  difference: "bg-orange-500",
  aggregate: "bg-cyan-500",
  score: "bg-yellow-500",
  filter: "bg-pink-500",
};

export function PlanPreview({
  plan,
  onExecute,
  onCancel,
  isExecuting,
}: PlanPreviewProps) {
  return (
    <div className="p-4 space-y-4">
      {/* Plan summary */}
      <div>
        <h3 className="font-semibold">Analysis Plan</h3>
        <p className="text-sm text-muted-foreground mt-1">{plan.reasoning}</p>
      </div>

      {/* Steps */}
      <div className="space-y-2">
        <h4 className="text-sm font-medium text-muted-foreground">
          {plan.steps.length} steps planned:
        </h4>
        {plan.steps.map((step, index) => (
          <StepCard key={step.step_number} step={step} index={index} />
        ))}
      </div>

      {/* Actions */}
      <div className="flex gap-2 pt-4 border-t">
        <Button
          onClick={onExecute}
          disabled={isExecuting}
          className="flex-1"
        >
          {isExecuting ? (
            <>
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              Executing...
            </>
          ) : (
            <>
              <Play className="mr-2 h-4 w-4" />
              Execute Plan
            </>
          )}
        </Button>
        <Button variant="outline" onClick={onCancel} disabled={isExecuting}>
          <XCircle className="mr-2 h-4 w-4" />
          Cancel
        </Button>
      </div>
    </div>
  );
}

function StepCard({ step, index }: { step: PlannedStep; index: number }) {
  const icon = operationIcons[step.operation] || <Database className="h-4 w-4" />;
  const colorClass = operationColors[step.operation] || "bg-gray-500";

  return (
    <Card className="p-3">
      <div className="flex items-start gap-3">
        <div
          className={`flex items-center justify-center h-8 w-8 rounded-full ${colorClass} text-white shrink-0`}
        >
          {icon}
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <span className="text-xs font-mono text-muted-foreground">
              #{step.step_number}
            </span>
            <span className="text-xs px-1.5 py-0.5 rounded bg-muted font-medium">
              {step.operation}
            </span>
          </div>
          <p className="text-sm mt-1">{step.description}</p>
          {step.depends_on.length > 0 && (
            <p className="text-xs text-muted-foreground mt-1">
              Depends on: Step{step.depends_on.length > 1 ? "s" : ""}{" "}
              {step.depends_on.join(", ")}
            </p>
          )}
        </div>
        <ChevronRight className="h-4 w-4 text-muted-foreground shrink-0" />
      </div>
    </Card>
  );
}
