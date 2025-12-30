"use client";

import { Card } from "@/components/ui";
import {
  CheckCircle,
  XCircle,
  Loader2,
  Circle,
  Database,
  Merge,
  Scissors,
  Calculator,
  Star,
  Filter,
} from "lucide-react";
import type { WorkflowStep, StepExecutionResult, StepStatus } from "@/types";

interface StepProgressProps {
  steps: WorkflowStep[];
  currentStep: number;
  stepResults: StepExecutionResult[];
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

export function StepProgress({
  steps,
  currentStep,
  stepResults,
}: StepProgressProps) {
  const getStepStatus = (step: WorkflowStep): StepStatus => {
    const result = stepResults.find((r) => r.step_number === step.step_number);
    if (result) return result.status;
    return step.status as StepStatus;
  };

  const getStatusIcon = (status: StepStatus, isCurrentStep: boolean) => {
    if (status === "completed") {
      return <CheckCircle className="h-5 w-5 text-green-500" />;
    }
    if (status === "failed") {
      return <XCircle className="h-5 w-5 text-red-500" />;
    }
    if (status === "in_progress" || isCurrentStep) {
      return <Loader2 className="h-5 w-5 text-blue-500 animate-spin" />;
    }
    return <Circle className="h-5 w-5 text-muted-foreground" />;
  };

  return (
    <div className="p-4 space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold">Execution Progress</h3>
        <span className="text-sm text-muted-foreground">
          Step {currentStep} of {steps.length}
        </span>
      </div>

      {/* Progress bar */}
      <div className="h-2 bg-muted rounded-full overflow-hidden">
        <div
          className="h-full bg-primary transition-all duration-300"
          style={{
            width: `${(currentStep / steps.length) * 100}%`,
          }}
        />
      </div>

      {/* Steps list */}
      <div className="space-y-2">
        {steps.map((step) => {
          const status = getStepStatus(step);
          const isCurrentStep = step.step_number === currentStep;
          const result = stepResults.find(
            (r) => r.step_number === step.step_number
          );
          const icon =
            operationIcons[step.operation_type] || <Database className="h-4 w-4" />;

          return (
            <Card
              key={step.id}
              className={`p-3 transition-colors ${
                isCurrentStep ? "border-primary bg-primary/5" : ""
              }`}
            >
              <div className="flex items-start gap-3">
                <div className="shrink-0 mt-0.5">
                  {getStatusIcon(status, isCurrentStep)}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono text-muted-foreground">
                      #{step.step_number}
                    </span>
                    <span className="text-xs px-1.5 py-0.5 rounded bg-muted font-medium">
                      {step.operation_type}
                    </span>
                  </div>
                  <p className="text-sm mt-1">{step.description}</p>

                  {/* Result info */}
                  {result && (
                    <div className="mt-2 text-xs">
                      {result.status === "completed" && (
                        <span className="text-green-600">
                          {result.result_count !== null
                            ? `${result.result_count} features`
                            : "Completed"}
                          {result.execution_time_ms > 0 &&
                            ` (${result.execution_time_ms}ms)`}
                        </span>
                      )}
                      {result.status === "failed" && (
                        <span className="text-red-600">
                          Error: {result.error_message || "Unknown error"}
                        </span>
                      )}
                    </div>
                  )}
                </div>
              </div>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
