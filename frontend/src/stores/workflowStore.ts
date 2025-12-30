import { create } from "zustand";
import type { FeatureCollection } from "geojson";
import type {
  Workflow,
  WorkflowSummary,
  WorkflowFinalResult,
  WorkflowProgress,
  StepExecutionResult,
} from "@/types";

interface WorkflowState {
  // Current active workflow
  activeWorkflow: Workflow | null;
  isCreating: boolean;
  isExecuting: boolean;
  isPlanningComplete: boolean;

  // Workflow list
  workflows: WorkflowSummary[];
  totalWorkflows: number;
  currentPage: number;
  isLoadingList: boolean;

  // Execution state
  executionProgress: WorkflowProgress | null;
  stepResults: StepExecutionResult[];
  finalResult: WorkflowFinalResult | null;

  // UI state
  showWorkflowPanel: boolean;
  showPlanPreview: boolean;
  selectedStepIndex: number | null;

  // Actions
  setActiveWorkflow: (workflow: Workflow | null) => void;
  setIsCreating: (isCreating: boolean) => void;
  setIsExecuting: (isExecuting: boolean) => void;
  setIsPlanningComplete: (isPlanningComplete: boolean) => void;

  setWorkflows: (workflows: WorkflowSummary[], total: number, page: number) => void;
  addWorkflow: (workflow: WorkflowSummary) => void;
  removeWorkflow: (workflowId: string) => void;
  updateWorkflowInList: (workflow: WorkflowSummary) => void;
  setIsLoadingList: (isLoading: boolean) => void;

  setExecutionProgress: (progress: WorkflowProgress | null) => void;
  addStepResult: (result: StepExecutionResult) => void;
  setFinalResult: (result: WorkflowFinalResult | null) => void;
  clearStepResults: () => void;

  setShowWorkflowPanel: (show: boolean) => void;
  setShowPlanPreview: (show: boolean) => void;
  setSelectedStepIndex: (index: number | null) => void;

  // Complex actions
  startWorkflow: (workflow: Workflow) => void;
  completeWorkflow: (result: WorkflowFinalResult) => void;
  cancelActiveWorkflow: () => void;
  resetWorkflowState: () => void;
}

export const useWorkflowStore = create<WorkflowState>((set, get) => ({
  // Initial state
  activeWorkflow: null,
  isCreating: false,
  isExecuting: false,
  isPlanningComplete: false,

  workflows: [],
  totalWorkflows: 0,
  currentPage: 1,
  isLoadingList: false,

  executionProgress: null,
  stepResults: [],
  finalResult: null,

  showWorkflowPanel: false,
  showPlanPreview: false,
  selectedStepIndex: null,

  // Actions
  setActiveWorkflow: (workflow) => set({ activeWorkflow: workflow }),

  setIsCreating: (isCreating) => set({ isCreating }),

  setIsExecuting: (isExecuting) => set({ isExecuting }),

  setIsPlanningComplete: (isPlanningComplete) => set({ isPlanningComplete }),

  setWorkflows: (workflows, total, page) =>
    set({ workflows, totalWorkflows: total, currentPage: page }),

  addWorkflow: (workflow) =>
    set((state) => ({
      workflows: [workflow, ...state.workflows],
      totalWorkflows: state.totalWorkflows + 1,
    })),

  removeWorkflow: (workflowId) =>
    set((state) => ({
      workflows: state.workflows.filter((w) => w.id !== workflowId),
      totalWorkflows: Math.max(0, state.totalWorkflows - 1),
    })),

  updateWorkflowInList: (workflow) =>
    set((state) => ({
      workflows: state.workflows.map((w) =>
        w.id === workflow.id ? workflow : w
      ),
    })),

  setIsLoadingList: (isLoadingList) => set({ isLoadingList }),

  setExecutionProgress: (progress) => set({ executionProgress: progress }),

  addStepResult: (result) =>
    set((state) => ({
      stepResults: [...state.stepResults, result],
    })),

  setFinalResult: (result) => set({ finalResult: result }),

  clearStepResults: () => set({ stepResults: [], finalResult: null }),

  setShowWorkflowPanel: (show) => set({ showWorkflowPanel: show }),

  setShowPlanPreview: (show) => set({ showPlanPreview: show }),

  setSelectedStepIndex: (index) => set({ selectedStepIndex: index }),

  // Complex actions
  startWorkflow: (workflow) =>
    set({
      activeWorkflow: workflow,
      isCreating: false,
      isPlanningComplete: workflow.status === "awaiting_approval",
      showPlanPreview: workflow.status === "awaiting_approval",
      stepResults: [],
      finalResult: null,
      executionProgress: null,
    }),

  completeWorkflow: (result) =>
    set((state) => {
      // Update the workflow in the list
      const updatedWorkflows = state.workflows.map((w) =>
        w.id === result.workflow_id
          ? { ...w, status: result.status as WorkflowSummary["status"], completed_at: new Date().toISOString() }
          : w
      );

      return {
        finalResult: result,
        isExecuting: false,
        executionProgress: null,
        workflows: updatedWorkflows,
        activeWorkflow: state.activeWorkflow
          ? { ...state.activeWorkflow, status: result.status, final_summary: result.final_summary }
          : null,
      };
    }),

  cancelActiveWorkflow: () =>
    set({
      activeWorkflow: null,
      isExecuting: false,
      isPlanningComplete: false,
      showPlanPreview: false,
      executionProgress: null,
      stepResults: [],
      finalResult: null,
      selectedStepIndex: null,
    }),

  resetWorkflowState: () =>
    set({
      activeWorkflow: null,
      isCreating: false,
      isExecuting: false,
      isPlanningComplete: false,
      executionProgress: null,
      stepResults: [],
      finalResult: null,
      showWorkflowPanel: false,
      showPlanPreview: false,
      selectedStepIndex: null,
    }),
}));

// Selectors
export const selectActiveWorkflowPlan = (state: WorkflowState) =>
  state.activeWorkflow?.plan;

export const selectCurrentStep = (state: WorkflowState) =>
  state.executionProgress?.current_step ?? state.activeWorkflow?.current_step ?? 0;

export const selectTotalSteps = (state: WorkflowState) =>
  state.activeWorkflow?.total_steps ?? state.activeWorkflow?.plan?.estimated_steps ?? 0;

export const selectIsWorkflowActive = (state: WorkflowState) =>
  state.activeWorkflow !== null &&
  !["completed", "failed", "cancelled"].includes(state.activeWorkflow.status);

export const selectCanExecute = (state: WorkflowState) =>
  state.activeWorkflow?.status === "awaiting_approval" && !state.isExecuting;

export const selectWorkflowSteps = (state: WorkflowState) =>
  state.activeWorkflow?.steps ?? [];
