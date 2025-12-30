import type {
  QueryRequest,
  QueryResponse,
  LayerInfo,
  ErrorResponse,
  OperationRequest,
  OperationPreview,
  OperationConfirmRequest,
  OperationResult,
  TemporaryLayer,
  SessionState,
  Workflow,
  WorkflowCreateRequest,
  WorkflowApprovalRequest,
  WorkflowExecuteRequest,
  WorkflowFinalResult,
  WorkflowProgress,
  WorkflowListResponse,
  DatasetCatalogResponse,
  DatasetDetail,
  EnabledDatasetsResponse,
  EnabledDataset,
  DatasetPreviewResponse,
} from "@/types";
import type { FeatureCollection } from "geojson";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

class ApiError extends Error {
  code: string;
  details?: string;

  constructor(code: string, message: string, details?: string) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.details = details;
  }
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const error = (await response.json().catch(() => ({
      error: { code: "UNKNOWN", message: `HTTP ${response.status}` },
    }))) as ErrorResponse;

    throw new ApiError(
      error.error?.code || "UNKNOWN",
      error.error?.message || "Request failed",
      error.error?.details
    );
  }

  return response.json();
}

export async function executeNLQuery(
  request: QueryRequest,
  token?: string
): Promise<QueryResponse> {
  const response = await fetch(`${API_URL}/api/v1/query`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: JSON.stringify(request),
  });

  return handleResponse<QueryResponse>(response);
}

export async function getLayers(token?: string): Promise<LayerInfo[]> {
  const response = await fetch(`${API_URL}/api/v1/layers`, {
    headers: {
      ...(token && { Authorization: `Bearer ${token}` }),
    },
  });

  return handleResponse<LayerInfo[]>(response);
}

export async function getLayerById(
  id: string,
  token?: string
): Promise<LayerInfo> {
  const response = await fetch(`${API_URL}/api/v1/layers/${id}`, {
    headers: {
      ...(token && { Authorization: `Bearer ${token}` }),
    },
  });

  return handleResponse<LayerInfo>(response);
}

export async function loginUser(
  email: string,
  password: string
): Promise<{ access_token: string; token_type: string }> {
  const response = await fetch(`${API_URL}/api/v1/auth/login`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ email, password }),
  });

  return handleResponse(response);
}

export async function registerUser(
  email: string,
  username: string,
  password: string
): Promise<{ id: string; email: string; username: string }> {
  const response = await fetch(`${API_URL}/api/v1/auth/register`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ email, username, password }),
  });

  return handleResponse(response);
}

// Operation API functions
export async function parseOperation(
  request: OperationRequest,
  token?: string
): Promise<OperationPreview> {
  const response = await fetch(`${API_URL}/api/v1/operations`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: JSON.stringify(request),
  });

  return handleResponse<OperationPreview>(response);
}

export async function confirmOperation(
  request: OperationConfirmRequest,
  token?: string
): Promise<OperationResult> {
  const response = await fetch(`${API_URL}/api/v1/operations/confirm`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: JSON.stringify(request),
  });

  return handleResponse<OperationResult>(response);
}

export async function getSessionState(
  sessionId: string,
  token?: string
): Promise<SessionState> {
  const response = await fetch(
    `${API_URL}/api/v1/operations/session?session_id=${sessionId}`,
    {
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
      },
    }
  );

  return handleResponse<SessionState>(response);
}

export async function getSessionLayers(
  sessionId: string,
  token?: string
): Promise<TemporaryLayer[]> {
  const response = await fetch(
    `${API_URL}/api/v1/operations/layers?session_id=${sessionId}`,
    {
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
      },
    }
  );

  return handleResponse<TemporaryLayer[]>(response);
}

export async function getLayerGeoJSON(
  sessionId: string,
  layerId: string,
  token?: string
): Promise<FeatureCollection> {
  const response = await fetch(
    `${API_URL}/api/v1/operations/layers/${layerId}?session_id=${sessionId}`,
    {
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
      },
    }
  );

  return handleResponse<FeatureCollection>(response);
}

export async function deleteLayer(
  sessionId: string,
  layerId: string,
  token?: string
): Promise<void> {
  const response = await fetch(
    `${API_URL}/api/v1/operations/layers/${layerId}?session_id=${sessionId}`,
    {
      method: "DELETE",
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
      },
    }
  );

  if (!response.ok) {
    const error = (await response.json().catch(() => ({
      error: { code: "UNKNOWN", message: `HTTP ${response.status}` },
    }))) as ErrorResponse;

    throw new ApiError(
      error.error?.code || "UNKNOWN",
      error.error?.message || "Request failed",
      error.error?.details
    );
  }
}

export async function clearSession(
  sessionId: string,
  token?: string
): Promise<void> {
  const response = await fetch(
    `${API_URL}/api/v1/operations/session?session_id=${sessionId}`,
    {
      method: "DELETE",
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
      },
    }
  );

  if (!response.ok) {
    const error = (await response.json().catch(() => ({
      error: { code: "UNKNOWN", message: `HTTP ${response.status}` },
    }))) as ErrorResponse;

    throw new ApiError(
      error.error?.code || "UNKNOWN",
      error.error?.message || "Request failed",
      error.error?.details
    );
  }
}

// Workflow API functions
export async function createWorkflow(
  request: WorkflowCreateRequest,
  token?: string
): Promise<Workflow> {
  const response = await fetch(`${API_URL}/api/v1/workflow`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: JSON.stringify(request),
  });

  return handleResponse<Workflow>(response);
}

export async function listWorkflows(
  params: { page?: number; page_size?: number; status?: string } = {},
  token?: string
): Promise<WorkflowListResponse> {
  const searchParams = new URLSearchParams();
  if (params.page) searchParams.append("page", params.page.toString());
  if (params.page_size) searchParams.append("page_size", params.page_size.toString());
  if (params.status) searchParams.append("status_filter", params.status);

  const response = await fetch(
    `${API_URL}/api/v1/workflow?${searchParams.toString()}`,
    {
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
      },
    }
  );

  return handleResponse<WorkflowListResponse>(response);
}

export async function getWorkflow(
  workflowId: string,
  token?: string
): Promise<Workflow> {
  const response = await fetch(`${API_URL}/api/v1/workflow/${workflowId}`, {
    headers: {
      ...(token && { Authorization: `Bearer ${token}` }),
    },
  });

  return handleResponse<Workflow>(response);
}

export async function approveWorkflow(
  workflowId: string,
  request: WorkflowApprovalRequest,
  token?: string
): Promise<Workflow> {
  const response = await fetch(`${API_URL}/api/v1/workflow/${workflowId}/approve`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: JSON.stringify(request),
  });

  return handleResponse<Workflow>(response);
}

export async function executeWorkflow(
  workflowId: string,
  request: WorkflowExecuteRequest = {},
  token?: string
): Promise<WorkflowFinalResult> {
  const response = await fetch(`${API_URL}/api/v1/workflow/${workflowId}/execute`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: JSON.stringify(request),
  });

  return handleResponse<WorkflowFinalResult>(response);
}

export async function getWorkflowProgress(
  workflowId: string,
  token?: string
): Promise<WorkflowProgress> {
  const response = await fetch(`${API_URL}/api/v1/workflow/${workflowId}/progress`, {
    headers: {
      ...(token && { Authorization: `Bearer ${token}` }),
    },
  });

  return handleResponse<WorkflowProgress>(response);
}

export async function cancelWorkflow(
  workflowId: string,
  token?: string
): Promise<Workflow> {
  const response = await fetch(`${API_URL}/api/v1/workflow/${workflowId}/cancel`, {
    method: "POST",
    headers: {
      ...(token && { Authorization: `Bearer ${token}` }),
    },
  });

  return handleResponse<Workflow>(response);
}

export async function deleteWorkflow(
  workflowId: string,
  token?: string
): Promise<void> {
  const response = await fetch(`${API_URL}/api/v1/workflow/${workflowId}`, {
    method: "DELETE",
    headers: {
      ...(token && { Authorization: `Bearer ${token}` }),
    },
  });

  if (!response.ok) {
    const error = (await response.json().catch(() => ({
      error: { code: "UNKNOWN", message: `HTTP ${response.status}` },
    }))) as ErrorResponse;

    throw new ApiError(
      error.error?.code || "UNKNOWN",
      error.error?.message || "Request failed",
      error.error?.details
    );
  }
}

// Observatory API functions
export interface DatasetSearchParams {
  category?: string;
  tier?: string;
  geometry_type?: string;
  tags?: string[];
  search?: string;
  limit?: number;
  offset?: number;
}

export async function getObservatoryDatasets(
  params: DatasetSearchParams = {},
  token?: string
): Promise<DatasetCatalogResponse> {
  const searchParams = new URLSearchParams();
  if (params.category) searchParams.append("category", params.category);
  if (params.tier) searchParams.append("tier", params.tier);
  if (params.geometry_type) searchParams.append("geometry_type", params.geometry_type);
  if (params.search) searchParams.append("search", params.search);
  if (params.limit) searchParams.append("limit", params.limit.toString());
  if (params.offset) searchParams.append("offset", params.offset.toString());
  if (params.tags) {
    params.tags.forEach(tag => searchParams.append("tags", tag));
  }

  const response = await fetch(
    `${API_URL}/api/v1/observatory/datasets?${searchParams.toString()}`,
    {
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
      },
    }
  );

  return handleResponse<DatasetCatalogResponse>(response);
}

export async function getDatasetDetail(
  slug: string,
  token?: string
): Promise<DatasetDetail> {
  const response = await fetch(`${API_URL}/api/v1/observatory/datasets/${slug}`, {
    headers: {
      ...(token && { Authorization: `Bearer ${token}` }),
    },
  });

  return handleResponse<DatasetDetail>(response);
}

export async function enableDataset(
  slug: string,
  token?: string
): Promise<{ success: boolean; dataset: EnabledDataset; message: string }> {
  const response = await fetch(
    `${API_URL}/api/v1/observatory/datasets/${slug}/enable`,
    {
      method: "POST",
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
      },
    }
  );

  return handleResponse(response);
}

export async function disableDataset(
  slug: string,
  token?: string
): Promise<{ success: boolean; message: string }> {
  const response = await fetch(
    `${API_URL}/api/v1/observatory/datasets/${slug}/disable`,
    {
      method: "DELETE",
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
      },
    }
  );

  return handleResponse(response);
}

export async function getEnabledDatasets(
  token?: string
): Promise<EnabledDatasetsResponse> {
  const response = await fetch(`${API_URL}/api/v1/observatory/enabled`, {
    headers: {
      ...(token && { Authorization: `Bearer ${token}` }),
    },
  });

  return handleResponse<EnabledDatasetsResponse>(response);
}

export async function getDatasetPreview(
  slug: string,
  params: { bbox?: string; limit?: number } = {},
  token?: string
): Promise<DatasetPreviewResponse> {
  const searchParams = new URLSearchParams();
  if (params.bbox) searchParams.append("bbox", params.bbox);
  if (params.limit) searchParams.append("limit", params.limit.toString());

  const response = await fetch(
    `${API_URL}/api/v1/observatory/datasets/${slug}/preview?${searchParams.toString()}`,
    {
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
      },
    }
  );

  return handleResponse<DatasetPreviewResponse>(response);
}

export async function getObservatoryCategories(): Promise<{ categories: string[] }> {
  const response = await fetch(`${API_URL}/api/v1/observatory/categories`);
  return handleResponse(response);
}

// Template API functions
import type {
  TemplateListResponse,
  TemplateDetail,
  TemplateSummary,
  TemplateExecution,
  TemplateExecutionListResponse,
  ExecuteTemplateRequest,
  TemplateCategoryInfo,
} from "@/types";

export interface TemplateSearchParams {
  category?: string;
  tags?: string[];
  search?: string;
  featured?: boolean;
  include_private?: boolean;
  limit?: number;
  offset?: number;
}

export async function getTemplates(
  params: TemplateSearchParams = {},
  token?: string
): Promise<TemplateListResponse> {
  const searchParams = new URLSearchParams();
  if (params.category) searchParams.append("category", params.category);
  if (params.search) searchParams.append("search", params.search);
  if (params.featured) searchParams.append("featured", "true");
  if (params.include_private) searchParams.append("include_private", "true");
  if (params.limit) searchParams.append("limit", params.limit.toString());
  if (params.offset) searchParams.append("offset", params.offset.toString());
  if (params.tags) {
    params.tags.forEach(tag => searchParams.append("tags", tag));
  }

  const response = await fetch(
    `${API_URL}/api/v1/templates?${searchParams.toString()}`,
    {
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
      },
    }
  );

  return handleResponse<TemplateListResponse>(response);
}

export async function getFeaturedTemplates(
  limit: number = 6,
  token?: string
): Promise<TemplateSummary[]> {
  const response = await fetch(
    `${API_URL}/api/v1/templates/featured?limit=${limit}`,
    {
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
      },
    }
  );

  return handleResponse<TemplateSummary[]>(response);
}

export async function getTemplateCategories(): Promise<Record<string, TemplateCategoryInfo>> {
  const response = await fetch(`${API_URL}/api/v1/templates/categories`);
  return handleResponse(response);
}

export async function getTemplateDetail(
  slug: string,
  token?: string
): Promise<TemplateDetail> {
  const response = await fetch(`${API_URL}/api/v1/templates/${slug}`, {
    headers: {
      ...(token && { Authorization: `Bearer ${token}` }),
    },
  });

  return handleResponse<TemplateDetail>(response);
}

export async function executeTemplate(
  request: ExecuteTemplateRequest,
  token?: string
): Promise<TemplateExecution> {
  const response = await fetch(`${API_URL}/api/v1/templates/execute`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: JSON.stringify(request),
  });

  return handleResponse<TemplateExecution>(response);
}

export async function getTemplateExecutions(
  params: { template_id?: string; status?: string; limit?: number; offset?: number } = {},
  token?: string
): Promise<TemplateExecutionListResponse> {
  const searchParams = new URLSearchParams();
  if (params.template_id) searchParams.append("template_id", params.template_id);
  if (params.status) searchParams.append("status", params.status);
  if (params.limit) searchParams.append("limit", params.limit.toString());
  if (params.offset) searchParams.append("offset", params.offset.toString());

  const response = await fetch(
    `${API_URL}/api/v1/templates/executions?${searchParams.toString()}`,
    {
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
      },
    }
  );

  return handleResponse<TemplateExecutionListResponse>(response);
}

export async function getTemplateExecution(
  executionId: string,
  token?: string
): Promise<TemplateExecution> {
  const response = await fetch(`${API_URL}/api/v1/templates/executions/${executionId}`, {
    headers: {
      ...(token && { Authorization: `Bearer ${token}` }),
    },
  });

  return handleResponse<TemplateExecution>(response);
}

export async function duplicateTemplate(
  templateId: string,
  newName?: string,
  newSlug?: string,
  token?: string
): Promise<TemplateDetail> {
  const searchParams = new URLSearchParams();
  if (newName) searchParams.append("new_name", newName);
  if (newSlug) searchParams.append("new_slug", newSlug);

  const response = await fetch(
    `${API_URL}/api/v1/templates/${templateId}/duplicate?${searchParams.toString()}`,
    {
      method: "POST",
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
      },
    }
  );

  return handleResponse<TemplateDetail>(response);
}

// Developer API Key functions
import type {
  APIKey,
  APIKeyCreated,
  APIKeyListResponse,
  CreateAPIKeyRequest,
  UpdateAPIKeyRequest,
  APIKeyUsageResponse,
} from "@/types";

export async function getApiKeys(token?: string): Promise<APIKeyListResponse> {
  const response = await fetch(`${API_URL}/api/v1/developer/keys`, {
    headers: {
      ...(token && { Authorization: `Bearer ${token}` }),
    },
  });

  return handleResponse<APIKeyListResponse>(response);
}

export async function getApiKey(keyId: string, token?: string): Promise<APIKey> {
  const response = await fetch(`${API_URL}/api/v1/developer/keys/${keyId}`, {
    headers: {
      ...(token && { Authorization: `Bearer ${token}` }),
    },
  });

  return handleResponse<APIKey>(response);
}

export async function createApiKey(
  request: CreateAPIKeyRequest,
  token?: string
): Promise<APIKeyCreated> {
  const response = await fetch(`${API_URL}/api/v1/developer/keys`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: JSON.stringify(request),
  });

  return handleResponse<APIKeyCreated>(response);
}

export async function updateApiKey(
  keyId: string,
  request: UpdateAPIKeyRequest,
  token?: string
): Promise<APIKey> {
  const response = await fetch(`${API_URL}/api/v1/developer/keys/${keyId}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: JSON.stringify(request),
  });

  return handleResponse<APIKey>(response);
}

export async function deleteApiKey(keyId: string, token?: string): Promise<void> {
  const response = await fetch(`${API_URL}/api/v1/developer/keys/${keyId}`, {
    method: "DELETE",
    headers: {
      ...(token && { Authorization: `Bearer ${token}` }),
    },
  });

  if (!response.ok) {
    throw new ApiError("UNKNOWN", "Failed to delete API key");
  }
}

export async function getApiKeyUsage(
  keyId: string,
  days: number = 30,
  token?: string
): Promise<APIKeyUsageResponse> {
  const response = await fetch(
    `${API_URL}/api/v1/developer/keys/${keyId}/usage?days=${days}`,
    {
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
      },
    }
  );

  return handleResponse<APIKeyUsageResponse>(response);
}

export async function getTotalUsage(
  days: number = 30,
  token?: string
): Promise<APIKeyUsageResponse> {
  const response = await fetch(`${API_URL}/api/v1/developer/usage?days=${days}`, {
    headers: {
      ...(token && { Authorization: `Bearer ${token}` }),
    },
  });

  return handleResponse<APIKeyUsageResponse>(response);
}

export async function getAvailableScopes(
  token?: string
): Promise<Record<string, string>> {
  const response = await fetch(`${API_URL}/api/v1/developer/scopes`, {
    headers: {
      ...(token && { Authorization: `Bearer ${token}` }),
    },
  });

  return handleResponse<Record<string, string>>(response);
}

export { ApiError };
