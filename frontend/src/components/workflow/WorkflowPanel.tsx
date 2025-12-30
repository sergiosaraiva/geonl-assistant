"use client";

import { useState, useEffect } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import {
  createWorkflow,
  listWorkflows,
  getWorkflow,
  approveWorkflow,
  executeWorkflow,
  cancelWorkflow,
  deleteWorkflow,
} from "@/lib/api";
import { useWorkflowStore } from "@/stores/workflowStore";
import { useAppStore } from "@/stores/appStore";
import { Button, Card, Input, ScrollArea } from "@/components/ui";
import { PlanPreview } from "./PlanPreview";
import { StepProgress } from "./StepProgress";
import { StepResult } from "./StepResult";
import {
  Workflow,
  Play,
  Pause,
  Trash2,
  ChevronRight,
  Loader2,
  CheckCircle,
  XCircle,
  Clock,
  Sparkles,
} from "lucide-react";
import type { WorkflowSummary, Workflow as WorkflowType } from "@/types";

interface WorkflowPanelProps {
  className?: string;
}

export function WorkflowPanel({ className }: WorkflowPanelProps) {
  const { data: session } = useSession();
  const token = session?.accessToken;

  const [goalInput, setGoalInput] = useState("");
  const [showHistory, setShowHistory] = useState(false);

  const {
    activeWorkflow,
    workflows,
    totalWorkflows,
    isCreating,
    isExecuting,
    isPlanningComplete,
    showPlanPreview,
    finalResult,
    stepResults,
    setActiveWorkflow,
    setIsCreating,
    setIsExecuting,
    setWorkflows,
    setIsLoadingList,
    startWorkflow,
    completeWorkflow,
    cancelActiveWorkflow,
    setShowPlanPreview,
    addStepResult,
  } = useWorkflowStore();

  const { setQueryResults } = useAppStore();

  // Fetch workflow list
  const { data: workflowsData, refetch: refetchWorkflows } = useQuery({
    queryKey: ["workflows"],
    queryFn: () => listWorkflows({}, token),
    enabled: !!token && showHistory,
  });

  // Update store when workflows data changes
  useEffect(() => {
    if (workflowsData) {
      setWorkflows(workflowsData.workflows, workflowsData.total, workflowsData.page);
    }
  }, [workflowsData, setWorkflows]);

  // Create workflow mutation
  const createMutation = useMutation({
    mutationFn: (goal: string) => createWorkflow({ goal }, token),
    onMutate: () => {
      setIsCreating(true);
    },
    onSuccess: (workflow) => {
      startWorkflow(workflow);
      setGoalInput("");
      refetchWorkflows();
    },
    onError: (error) => {
      console.error("Failed to create workflow:", error);
    },
    onSettled: () => {
      setIsCreating(false);
    },
  });

  // Approve and execute mutation
  const executeMutation = useMutation({
    mutationFn: async (workflowId: string) => {
      // First approve
      await approveWorkflow(workflowId, { approved: true }, token);
      // Then execute
      return executeWorkflow(workflowId, {}, token);
    },
    onMutate: () => {
      setIsExecuting(true);
      setShowPlanPreview(false);
    },
    onSuccess: (result) => {
      completeWorkflow(result);
      if (result.geojson) {
        setQueryResults(result.geojson);
      }
      refetchWorkflows();
    },
    onError: (error) => {
      console.error("Failed to execute workflow:", error);
      setIsExecuting(false);
    },
  });

  // Cancel mutation
  const cancelMutation = useMutation({
    mutationFn: (workflowId: string) => cancelWorkflow(workflowId, token),
    onSuccess: () => {
      cancelActiveWorkflow();
      refetchWorkflows();
    },
  });

  // Delete mutation
  const deleteMutation = useMutation({
    mutationFn: (workflowId: string) => deleteWorkflow(workflowId, token),
    onSuccess: (_, workflowId) => {
      useWorkflowStore.getState().removeWorkflow(workflowId);
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (goalInput.trim() && !isCreating) {
      createMutation.mutate(goalInput.trim());
    }
  };

  const handleExecute = () => {
    if (activeWorkflow) {
      executeMutation.mutate(activeWorkflow.id);
    }
  };

  const handleCancel = () => {
    if (activeWorkflow) {
      cancelMutation.mutate(activeWorkflow.id);
    }
  };

  const handleSelectWorkflow = async (workflow: WorkflowSummary) => {
    if (token) {
      const fullWorkflow = await getWorkflow(workflow.id, token);
      startWorkflow(fullWorkflow);
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case "completed":
        return <CheckCircle className="h-4 w-4 text-green-500" />;
      case "failed":
        return <XCircle className="h-4 w-4 text-red-500" />;
      case "executing":
        return <Loader2 className="h-4 w-4 text-blue-500 animate-spin" />;
      case "awaiting_approval":
        return <Clock className="h-4 w-4 text-yellow-500" />;
      default:
        return <Clock className="h-4 w-4 text-muted-foreground" />;
    }
  };

  return (
    <div className={`flex h-full flex-col ${className || ""}`}>
      {/* Header */}
      <header className="flex items-center justify-between border-b p-4">
        <div className="flex items-center gap-2">
          <Sparkles className="h-5 w-5 text-primary" />
          <div>
            <h2 className="text-lg font-semibold">Agentic Analysis</h2>
            <p className="text-xs text-muted-foreground">
              Multi-step spatial reasoning
            </p>
          </div>
        </div>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => setShowHistory(!showHistory)}
        >
          {showHistory ? "New" : "History"}
        </Button>
      </header>

      {/* Content */}
      <div className="flex-1 overflow-hidden">
        {showHistory ? (
          // History view
          <ScrollArea className="h-full">
            <div className="space-y-2 p-4">
              {workflows.length === 0 ? (
                <p className="text-center text-sm text-muted-foreground py-8">
                  No workflows yet
                </p>
              ) : (
                workflows.map((workflow) => (
                  <Card
                    key={workflow.id}
                    className="p-3 cursor-pointer hover:bg-muted/50 transition-colors"
                    onClick={() => handleSelectWorkflow(workflow)}
                  >
                    <div className="flex items-start justify-between">
                      <div className="flex-1 min-w-0">
                        <p className="font-medium text-sm truncate">
                          {workflow.goal}
                        </p>
                        <p className="text-xs text-muted-foreground mt-1">
                          {workflow.current_step}/{workflow.total_steps} steps
                        </p>
                      </div>
                      <div className="flex items-center gap-2 ml-2">
                        {getStatusIcon(workflow.status)}
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-6 w-6"
                          onClick={(e) => {
                            e.stopPropagation();
                            deleteMutation.mutate(workflow.id);
                          }}
                        >
                          <Trash2 className="h-3 w-3" />
                        </Button>
                      </div>
                    </div>
                  </Card>
                ))
              )}
            </div>
          </ScrollArea>
        ) : activeWorkflow ? (
          // Active workflow view
          <div className="h-full flex flex-col">
            {/* Workflow info */}
            <div className="p-4 border-b bg-muted/30">
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <p className="font-medium">{activeWorkflow.goal}</p>
                  <p className="text-xs text-muted-foreground mt-1">
                    Status: {activeWorkflow.status}
                  </p>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={cancelActiveWorkflow}
                >
                  Close
                </Button>
              </div>
            </div>

            {/* Plan preview or execution progress */}
            <ScrollArea className="flex-1">
              {showPlanPreview && activeWorkflow.plan ? (
                <PlanPreview
                  plan={activeWorkflow.plan}
                  onExecute={handleExecute}
                  onCancel={handleCancel}
                  isExecuting={isExecuting}
                />
              ) : finalResult ? (
                <StepResult result={finalResult} />
              ) : isExecuting ? (
                <StepProgress
                  steps={activeWorkflow.steps}
                  currentStep={activeWorkflow.current_step}
                  stepResults={stepResults}
                />
              ) : (
                <div className="p-4">
                  <p className="text-sm text-muted-foreground">
                    Workflow ready for review
                  </p>
                  {activeWorkflow.plan && (
                    <Button
                      className="mt-4"
                      onClick={() => setShowPlanPreview(true)}
                    >
                      View Plan
                    </Button>
                  )}
                </div>
              )}
            </ScrollArea>
          </div>
        ) : (
          // New workflow input
          <div className="p-4">
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="text-sm font-medium">
                  What would you like to analyze?
                </label>
                <Input
                  value={goalInput}
                  onChange={(e) => setGoalInput(e.target.value)}
                  placeholder="e.g., Find the best location for a coffee shop in downtown Seattle"
                  className="mt-2"
                  disabled={isCreating}
                />
              </div>
              <Button
                type="submit"
                disabled={!goalInput.trim() || isCreating}
                className="w-full"
              >
                {isCreating ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Planning...
                  </>
                ) : (
                  <>
                    <Sparkles className="mr-2 h-4 w-4" />
                    Start Analysis
                  </>
                )}
              </Button>
            </form>

            {/* Example goals */}
            <div className="mt-6">
              <p className="text-xs font-medium text-muted-foreground mb-2">
                Try these examples:
              </p>
              <div className="space-y-2">
                {[
                  "Find the best location for a coffee shop in downtown Seattle",
                  "Analyze areas underserved by hospitals in Manhattan",
                  "Identify parks at risk of flooding",
                ].map((example) => (
                  <button
                    key={example}
                    type="button"
                    className="w-full text-left text-sm p-2 rounded-md bg-muted/50 hover:bg-muted transition-colors"
                    onClick={() => setGoalInput(example)}
                  >
                    {example}
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
