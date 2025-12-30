import type { FeatureCollection, Feature, Geometry } from "geojson";

// Extend next-auth types
declare module "next-auth" {
  interface Session {
    user: {
      id: string;
      email?: string | null;
      name?: string | null;
      image?: string | null;
    };
    accessToken?: string;
  }

  interface User {
    id: string;
    email?: string | null;
    name?: string | null;
    accessToken?: string;
  }
}

declare module "next-auth/jwt" {
  interface JWT {
    id: string;
    accessToken?: string;
  }
}

// API Types
import type { SpatialContext } from "@/stores/mapInteractionStore";

export interface QueryRequest {
  query: string;
  session_id?: string;
  spatial_context?: SpatialContext;
}

export interface QueryResponse {
  success: boolean;
  query: string;
  generated_sql?: string;
  result_count: number;
  geojson: FeatureCollection;
  explanation: string;
  suggestions: string[];
  execution_time_ms: number;
}

export interface ErrorResponse {
  success: false;
  error: {
    code: string;
    message: string;
    details?: string;
  };
}

// Layer Types
export interface LayerInfo {
  id: string;
  name: string;
  table_name: string;
  geometry_type: "Point" | "LineString" | "Polygon" | "MultiPolygon";
  columns: ColumnInfo[];
  record_count: number;
}

export interface ColumnInfo {
  name: string;
  type: string;
  nullable: boolean;
  sample_values?: string[];
}

// Map Types
export interface MapState {
  center: [number, number];
  zoom: number;
  selectedFeature: Feature<Geometry> | null;
}

// Chat Types
export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: Date;
  geojson?: FeatureCollection;
  suggestions?: string[];
  isLoading?: boolean;
  error?: string;
  operationResult?: OperationResult;
}

// Operation Types
export type OperationType =
  | "buffer"
  | "union"
  | "intersection"
  | "centroid"
  | "area"
  | "length"
  | "dissolve"
  | "clip"
  | "difference"
  | "convex_hull";

export interface OperationRequest {
  query: string;
  session_id?: string;
}

export interface OperationPreview {
  operation_id: string;
  operation_type: OperationType;
  description: string;
  estimated_features: number;
  estimated_execution_time_ms: number;
  source_feature_count: number;
  warnings: string[];
  requires_confirmation: boolean;
}

export interface OperationConfirmRequest {
  operation_id: string;
  output_name?: string;
}

export interface OperationResult {
  success: boolean;
  operation_id: string;
  operation_type: OperationType;
  query: string;
  generated_sql?: string;
  result_count: number;
  geojson: FeatureCollection;
  explanation: string;
  output_layer_id: string;
  execution_time_ms: number;
  warnings: string[];
  suggestions: string[];
}

export interface TemporaryLayer {
  layer_id: string;
  session_id: string;
  name: string;
  created_at: string;
  expires_at: string;
  operation_type: OperationType;
  source_query: string;
  feature_count: number;
  geometry_type: string;
  bbox: [number, number, number, number];
  properties: string[];
}

export interface SessionState {
  session_id: string;
  temporary_layers: TemporaryLayer[];
  max_temp_layers: number;
}

// Workflow Types
export type WorkflowStatus =
  | "planning"
  | "awaiting_approval"
  | "executing"
  | "completed"
  | "failed"
  | "cancelled";

export type StepStatus =
  | "pending"
  | "in_progress"
  | "completed"
  | "failed"
  | "skipped";

export type WorkflowOperationType =
  | "spatial_query"
  | "buffer"
  | "intersection"
  | "union"
  | "difference"
  | "aggregate"
  | "score"
  | "filter";

export interface PlannedStep {
  step_number: number;
  operation: WorkflowOperationType;
  description: string;
  parameters: Record<string, unknown>;
  depends_on: number[];
}

export interface WorkflowPlan {
  goal: string;
  steps: PlannedStep[];
  estimated_steps: number;
  reasoning: string;
}

export interface WorkflowStep {
  id: string;
  workflow_id: string;
  step_number: number;
  operation_type: string;
  description: string;
  parameters: Record<string, unknown> | null;
  depends_on: number[] | null;
  status: StepStatus;
  result: Record<string, unknown> | null;
  result_count: number | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
}

export interface Workflow {
  id: string;
  user_id: string;
  goal: string;
  status: WorkflowStatus;
  plan: WorkflowPlan | null;
  current_step: number;
  total_steps: number;
  steps: WorkflowStep[];
  results: Record<string, unknown> | null;
  final_summary: string | null;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface WorkflowSummary {
  id: string;
  goal: string;
  status: WorkflowStatus;
  current_step: number;
  total_steps: number;
  created_at: string;
  completed_at: string | null;
}

export interface WorkflowCreateRequest {
  goal: string;
  auto_execute?: boolean;
}

export interface WorkflowApprovalRequest {
  approved: boolean;
  modified_steps?: PlannedStep[];
}

export interface WorkflowExecuteRequest {
  continue_on_error?: boolean;
}

export interface StepExecutionResult {
  step_number: number;
  status: StepStatus;
  result_count: number | null;
  geojson: FeatureCollection | null;
  summary: string | null;
  error_message: string | null;
  execution_time_ms: number;
}

export interface WorkflowFinalResult {
  workflow_id: string;
  goal: string;
  status: WorkflowStatus;
  total_steps: number;
  successful_steps: number;
  final_summary: string;
  recommendations: string[];
  geojson: FeatureCollection | null;
  step_results: StepExecutionResult[];
  execution_time_ms: number;
}

export interface WorkflowProgress {
  workflow_id: string;
  status: WorkflowStatus;
  current_step: number;
  total_steps: number;
  current_step_description: string | null;
  latest_result: StepExecutionResult | null;
  is_complete: boolean;
}

export interface WorkflowListResponse {
  workflows: WorkflowSummary[];
  total: number;
  page: number;
  page_size: number;
  has_more: boolean;
}

// Observatory Types
export type DatasetTier = "free" | "pro" | "enterprise";

export type DatasetCategory =
  | "demographics"
  | "administrative"
  | "infrastructure"
  | "environment"
  | "points_of_interest"
  | "foot_traffic"
  | "business"
  | "real_estate"
  | "consumer"
  | "mobility";

export interface ColumnDefinition {
  name: string;
  type: string;
  description?: string;
  sample_values?: unknown[];
}

export interface DatasetSummary {
  id: string;
  name: string;
  slug: string;
  description?: string;
  category: DatasetCategory | string;
  tier: DatasetTier | string;
  geometry_type: string;
  row_count?: number;
  source?: string;
  tags?: string[];
  last_updated?: string;
}

export interface DatasetDetail extends DatasetSummary {
  source_url?: string;
  license?: string;
  update_frequency?: string;
  column_schema: ColumnDefinition[];
  bounds?: {
    minx: number;
    miny: number;
    maxx: number;
    maxy: number;
  };
  sample_data?: FeatureCollection;
  table_name: string;
  is_enabled: boolean;
  created_at: string;
}

export interface EnabledDataset {
  id: string;
  name: string;
  slug: string;
  category: string;
  tier: string;
  geometry_type: string;
  row_count?: number;
  table_name: string;
  enabled_at: string;
}

export interface DatasetCatalogResponse {
  datasets: DatasetSummary[];
  total: number;
  categories: string[];
  tiers: string[];
}

export interface EnabledDatasetsResponse {
  datasets: EnabledDataset[];
  total: number;
}

export interface DatasetPreviewResponse {
  dataset_id: string;
  dataset_name: string;
  features: FeatureCollection;
  total_in_bbox: number;
  returned: number;
}

// Template Types
export type TemplateCategory =
  | "retail_real_estate"
  | "logistics_operations"
  | "marketing_sales"
  | "public_sector"
  | "custom";

export type StepType =
  | "input"
  | "select"
  | "multi_select"
  | "map_select"
  | "layer_select"
  | "location_select"
  | "number"
  | "confirmation";

export type ExecutionStatus = "pending" | "running" | "completed" | "failed";

export interface StepOption {
  value: string;
  label: string;
  description?: string;
  icon?: string;
}

export interface StepValidation {
  required: boolean;
  min_length?: number;
  max_length?: number;
  min_value?: number;
  max_value?: number;
  pattern?: string;
  custom_message?: string;
}

export interface TemplateStep {
  id: string;
  type: StepType;
  title: string;
  description?: string;
  field: string;
  placeholder?: string;
  default_value?: unknown;
  options?: StepOption[];
  validation?: StepValidation;
  show_if?: Record<string, unknown>;
  geometry_type?: "polygon" | "circle" | "rectangle" | "point";
  buffer_enabled?: boolean;
}

export interface WorkflowConfig {
  goal_template: string;
  required_layers: string[];
  operations: Record<string, unknown>[];
}

export interface OutputConfig {
  primary: "map" | "table" | "report";
  include_table: boolean;
  include_export: boolean;
  include_report?: boolean;
  visualization_type?: string;
}

export interface TemplateDefinition {
  steps: TemplateStep[];
  workflow: WorkflowConfig;
  outputs: OutputConfig;
}

export interface TemplateSummary {
  id: string;
  name: string;
  slug: string;
  short_description?: string;
  category: TemplateCategory | string;
  tags: string[];
  icon?: string;
  thumbnail_url?: string;
  color?: string;
  is_system: boolean;
  is_public: boolean;
  use_count: number;
  featured_order?: number;
  created_at: string;
}

export interface TemplateDetail extends TemplateSummary {
  description?: string;
  definition: TemplateDefinition;
  created_by?: string;
  is_active: boolean;
  updated_at: string;
}

export interface TemplateListResponse {
  templates: TemplateSummary[];
  total: number;
  categories: string[];
}

export interface TemplateExecution {
  id: string;
  template_id: string;
  template_name: string;
  status: ExecutionStatus;
  workflow_id?: string;
  result_summary?: Record<string, unknown>;
  error_message?: string;
  started_at: string;
  completed_at?: string;
}

export interface TemplateExecutionListResponse {
  executions: TemplateExecution[];
  total: number;
}

export interface CreateTemplateRequest {
  name: string;
  slug: string;
  description?: string;
  short_description?: string;
  category: TemplateCategory;
  tags: string[];
  definition: TemplateDefinition;
  icon?: string;
  thumbnail_url?: string;
  color?: string;
  is_public: boolean;
}

export interface ExecuteTemplateRequest {
  template_id?: string;
  template_slug?: string;
  inputs: Record<string, unknown>;
}

export interface TemplateCategoryInfo {
  name: string;
  description: string;
  icon: string;
}

// API Key Types
export interface APIKey {
  id: string;
  name: string;
  key_prefix: string;
  scopes: string[];
  rate_limit_per_minute: number;
  is_active: boolean;
  last_used_at?: string;
  expires_at?: string;
  created_at: string;
}

export interface APIKeyCreated extends APIKey {
  key: string; // Full key - only shown once
  warning: string;
}

export interface APIKeyListResponse {
  keys: APIKey[];
  total: number;
}

export interface CreateAPIKeyRequest {
  name: string;
  scopes: string[];
  expires_in_days?: number;
}

export interface UpdateAPIKeyRequest {
  name?: string;
  is_active?: boolean;
}

export interface UsageDayStat {
  date: string;
  count: number;
}

export interface UsageSummary {
  total_requests: number;
  total_errors: number;
  total_tokens: number;
  requests_by_endpoint: Record<string, number>;
  requests_by_day: UsageDayStat[];
}

export interface APIKeyUsageResponse {
  api_key_id: string;
  api_key_name: string;
  period_start: string;
  period_end: string;
  summary: UsageSummary;
}

export interface APIScope {
  key: string;
  description: string;
}
