/**
 * GeoNL SDK Types
 */

import type { FeatureCollection, Feature, Geometry } from "geojson";

// Re-export GeoJSON types for convenience
export type { FeatureCollection, Feature, Geometry };

export type ExportFormat = "geojson" | "shapefile" | "csv" | "kml";

export type GeometryType =
  | "Point"
  | "LineString"
  | "Polygon"
  | "MultiPoint"
  | "MultiLineString"
  | "MultiPolygon";

export interface Column {
  name: string;
  type: string;
  nullable: boolean;
  sample_values?: unknown[];
}

export interface Layer {
  id: string;
  name: string;
  table_name: string;
  geometry_type: GeometryType;
  columns: Column[];
  record_count: number;
}

export interface QueryResult {
  success: boolean;
  query: string;
  generated_sql?: string;
  result_count: number;
  geojson: FeatureCollection;
  explanation: string;
  suggestions: string[];
  execution_time_ms: number;
}

export interface TemplateSummary {
  id: string;
  name: string;
  slug: string;
  short_description?: string;
  category: string;
  tags: string[];
  icon?: string;
  color?: string;
  is_system: boolean;
  is_public: boolean;
  use_count: number;
  featured_order?: number;
  created_at: string;
}

export interface Template extends TemplateSummary {
  description?: string;
  definition: Record<string, unknown>;
  created_by?: string;
  is_active: boolean;
  updated_at: string;
}

export type ExecutionStatus = "pending" | "running" | "completed" | "failed";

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

export interface UsageSummary {
  total_requests: number;
  total_errors: number;
  total_tokens: number;
  requests_by_endpoint: Record<string, number>;
  requests_by_day: Array<{ date: string; count: number }>;
}

export interface GeoNLClientOptions {
  apiKey: string;
  baseUrl?: string;
  timeout?: number;
}

export interface QueryOptions {
  sessionId?: string;
}

export interface ListTemplatesOptions {
  category?: string;
  search?: string;
  limit?: number;
  offset?: number;
}

export interface ErrorResponse {
  error: {
    code: string;
    message: string;
    details?: string;
  };
}
