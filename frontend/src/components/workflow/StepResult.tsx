"use client";

import { Card, Button } from "@/components/ui";
import { useAppStore } from "@/stores/appStore";
import {
  CheckCircle,
  XCircle,
  Trophy,
  Clock,
  Layers,
  Lightbulb,
  Map,
} from "lucide-react";
import type { WorkflowFinalResult, StepExecutionResult } from "@/types";

interface StepResultProps {
  result: WorkflowFinalResult;
}

export function StepResult({ result }: StepResultProps) {
  const { setQueryResults } = useAppStore();

  const isSuccess = result.status === "completed";
  const successRate =
    result.total_steps > 0
      ? Math.round((result.successful_steps / result.total_steps) * 100)
      : 0;

  const handleViewOnMap = () => {
    if (result.geojson) {
      setQueryResults(result.geojson);
    }
  };

  return (
    <div className="p-4 space-y-4">
      {/* Status header */}
      <div className="flex items-center gap-3">
        {isSuccess ? (
          <div className="flex items-center justify-center h-12 w-12 rounded-full bg-green-100 text-green-600">
            <Trophy className="h-6 w-6" />
          </div>
        ) : (
          <div className="flex items-center justify-center h-12 w-12 rounded-full bg-red-100 text-red-600">
            <XCircle className="h-6 w-6" />
          </div>
        )}
        <div>
          <h3 className="font-semibold">
            {isSuccess ? "Analysis Complete" : "Analysis Failed"}
          </h3>
          <p className="text-sm text-muted-foreground">
            {result.successful_steps} of {result.total_steps} steps completed
          </p>
        </div>
      </div>

      {/* Summary */}
      <Card className="p-4 bg-muted/30">
        <p className="text-sm">{result.final_summary}</p>
      </Card>

      {/* Stats */}
      <div className="grid grid-cols-3 gap-2">
        <Card className="p-3 text-center">
          <Layers className="h-4 w-4 mx-auto text-muted-foreground" />
          <p className="text-lg font-semibold mt-1">{result.total_steps}</p>
          <p className="text-xs text-muted-foreground">Steps</p>
        </Card>
        <Card className="p-3 text-center">
          <CheckCircle className="h-4 w-4 mx-auto text-green-500" />
          <p className="text-lg font-semibold mt-1">{successRate}%</p>
          <p className="text-xs text-muted-foreground">Success</p>
        </Card>
        <Card className="p-3 text-center">
          <Clock className="h-4 w-4 mx-auto text-muted-foreground" />
          <p className="text-lg font-semibold mt-1">
            {(result.execution_time_ms / 1000).toFixed(1)}s
          </p>
          <p className="text-xs text-muted-foreground">Time</p>
        </Card>
      </div>

      {/* Recommendations */}
      {result.recommendations.length > 0 && (
        <div>
          <h4 className="text-sm font-medium flex items-center gap-2 mb-2">
            <Lightbulb className="h-4 w-4 text-yellow-500" />
            Recommendations
          </h4>
          <ul className="space-y-2">
            {result.recommendations.map((rec, i) => (
              <li key={i} className="text-sm flex items-start gap-2">
                <span className="text-muted-foreground">{i + 1}.</span>
                {rec}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Step results summary */}
      <div>
        <h4 className="text-sm font-medium mb-2">Step Results</h4>
        <div className="space-y-1">
          {result.step_results.map((stepResult) => (
            <StepResultRow key={stepResult.step_number} result={stepResult} />
          ))}
        </div>
      </div>

      {/* View on map button */}
      {result.geojson && (
        <Button onClick={handleViewOnMap} className="w-full">
          <Map className="mr-2 h-4 w-4" />
          View Results on Map
        </Button>
      )}
    </div>
  );
}

function StepResultRow({ result }: { result: StepExecutionResult }) {
  const isSuccess = result.status === "completed";

  return (
    <div className="flex items-center justify-between py-1 px-2 rounded bg-muted/30 text-sm">
      <div className="flex items-center gap-2">
        {isSuccess ? (
          <CheckCircle className="h-3 w-3 text-green-500" />
        ) : (
          <XCircle className="h-3 w-3 text-red-500" />
        )}
        <span>Step {result.step_number}</span>
      </div>
      <span className="text-muted-foreground text-xs">
        {result.result_count !== null
          ? `${result.result_count} features`
          : result.error_message || (isSuccess ? "Done" : "Failed")}
      </span>
    </div>
  );
}
