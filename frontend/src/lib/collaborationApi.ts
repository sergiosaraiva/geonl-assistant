/**
 * API functions for Collaborative Workspaces feature.
 */
import type {
  WorkspaceListResponse,
  WorkspaceResponse,
  CreateWorkspaceRequest,
  UpdateWorkspaceRequest,
  MemberListResponse,
  InviteMemberRequest,
  InviteMemberResponse,
  UpdateMemberRoleRequest,
  ShareListResponse,
  CreateShareLinkRequest,
  CreateShareLinkResponse,
  SharedContentResponse,
  CommentListResponse,
  CommentResponse,
  CreateCommentRequest,
  PublishedMapListResponse,
  PublishMapRequest,
  PublishMapResponse,
  UpdatePublishedMapRequest,
  PublishedMapDetail,
  ContentType,
} from "@/types/collaboration";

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
    const error = await response.json().catch(() => ({
      error: { code: "UNKNOWN", message: `HTTP ${response.status}` },
    }));

    throw new ApiError(
      error.error?.code || error.detail?.error_code || "UNKNOWN",
      error.error?.message || error.detail?.message || error.detail || "Request failed",
      error.error?.details
    );
  }

  return response.json();
}

function authHeaders(token?: string): HeadersInit {
  return {
    "Content-Type": "application/json",
    ...(token && { Authorization: `Bearer ${token}` }),
  };
}

// =============================================================================
// Workspace API
// =============================================================================

export async function createWorkspace(
  data: CreateWorkspaceRequest,
  token?: string
): Promise<WorkspaceResponse> {
  const response = await fetch(`${API_URL}/api/v1/workspaces`, {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse<WorkspaceResponse>(response);
}

export async function listWorkspaces(
  params: { limit?: number; offset?: number } = {},
  token?: string
): Promise<WorkspaceListResponse> {
  const searchParams = new URLSearchParams();
  if (params.limit) searchParams.append("limit", params.limit.toString());
  if (params.offset) searchParams.append("offset", params.offset.toString());

  const response = await fetch(
    `${API_URL}/api/v1/workspaces?${searchParams.toString()}`,
    { headers: authHeaders(token) }
  );
  return handleResponse<WorkspaceListResponse>(response);
}

export async function getWorkspace(
  workspaceId: string,
  token?: string
): Promise<WorkspaceResponse> {
  const response = await fetch(`${API_URL}/api/v1/workspaces/${workspaceId}`, {
    headers: authHeaders(token),
  });
  return handleResponse<WorkspaceResponse>(response);
}

export async function updateWorkspace(
  workspaceId: string,
  data: UpdateWorkspaceRequest,
  token?: string
): Promise<WorkspaceResponse> {
  const response = await fetch(`${API_URL}/api/v1/workspaces/${workspaceId}`, {
    method: "PUT",
    headers: authHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse<WorkspaceResponse>(response);
}

export async function deleteWorkspace(
  workspaceId: string,
  token?: string
): Promise<void> {
  const response = await fetch(`${API_URL}/api/v1/workspaces/${workspaceId}`, {
    method: "DELETE",
    headers: authHeaders(token),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new ApiError(
      error.error?.code || "UNKNOWN",
      error.error?.message || "Failed to delete workspace"
    );
  }
}

// =============================================================================
// Member API
// =============================================================================

export async function listMembers(
  workspaceId: string,
  token?: string
): Promise<MemberListResponse> {
  const response = await fetch(
    `${API_URL}/api/v1/workspaces/${workspaceId}/members`,
    { headers: authHeaders(token) }
  );
  return handleResponse<MemberListResponse>(response);
}

export async function inviteMember(
  workspaceId: string,
  data: InviteMemberRequest,
  token?: string
): Promise<InviteMemberResponse> {
  const response = await fetch(
    `${API_URL}/api/v1/workspaces/${workspaceId}/members`,
    {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify(data),
    }
  );
  return handleResponse<InviteMemberResponse>(response);
}

export async function updateMemberRole(
  workspaceId: string,
  userId: string,
  data: UpdateMemberRoleRequest,
  token?: string
): Promise<InviteMemberResponse> {
  const response = await fetch(
    `${API_URL}/api/v1/workspaces/${workspaceId}/members/${userId}`,
    {
      method: "PUT",
      headers: authHeaders(token),
      body: JSON.stringify(data),
    }
  );
  return handleResponse<InviteMemberResponse>(response);
}

export async function removeMember(
  workspaceId: string,
  userId: string,
  token?: string
): Promise<{ success: boolean; message: string }> {
  const response = await fetch(
    `${API_URL}/api/v1/workspaces/${workspaceId}/members/${userId}`,
    {
      method: "DELETE",
      headers: authHeaders(token),
    }
  );
  return handleResponse(response);
}

// =============================================================================
// Sharing API
// =============================================================================

export async function createShareLink(
  data: CreateShareLinkRequest,
  token?: string
): Promise<CreateShareLinkResponse> {
  const response = await fetch(`${API_URL}/api/v1/share`, {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse<CreateShareLinkResponse>(response);
}

export async function getSharedContent(
  shareToken: string,
  password?: string
): Promise<SharedContentResponse> {
  const url = new URL(`${API_URL}/api/v1/share/${shareToken}`);
  if (password) url.searchParams.append("password", password);

  const response = await fetch(url.toString());
  return handleResponse<SharedContentResponse>(response);
}

export async function verifySharePassword(
  shareToken: string,
  password: string
): Promise<{ valid: boolean; content_type?: string; message?: string }> {
  const response = await fetch(`${API_URL}/api/v1/share/${shareToken}/verify`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ password }),
  });
  return handleResponse(response);
}

export async function revokeShareLink(
  shareToken: string,
  token?: string
): Promise<{ success: boolean; message: string }> {
  const response = await fetch(`${API_URL}/api/v1/share/${shareToken}`, {
    method: "DELETE",
    headers: authHeaders(token),
  });
  return handleResponse(response);
}

export async function listUserShares(
  params: { content_type?: ContentType; limit?: number; offset?: number } = {},
  token?: string
): Promise<ShareListResponse> {
  const searchParams = new URLSearchParams();
  if (params.content_type) searchParams.append("content_type", params.content_type);
  if (params.limit) searchParams.append("limit", params.limit.toString());
  if (params.offset) searchParams.append("offset", params.offset.toString());

  const response = await fetch(
    `${API_URL}/api/v1/share/user/list?${searchParams.toString()}`,
    { headers: authHeaders(token) }
  );
  return handleResponse<ShareListResponse>(response);
}

// =============================================================================
// Comment API
// =============================================================================

export async function createComment(
  workspaceId: string,
  data: CreateCommentRequest,
  token?: string
): Promise<CommentResponse> {
  const response = await fetch(
    `${API_URL}/api/v1/workspaces/${workspaceId}/comments`,
    {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify(data),
    }
  );
  return handleResponse<CommentResponse>(response);
}

export async function listComments(
  workspaceId: string,
  params: {
    content_type?: ContentType;
    content_id?: string;
    parent_id?: string;
    limit?: number;
    offset?: number;
  } = {},
  token?: string
): Promise<CommentListResponse> {
  const searchParams = new URLSearchParams();
  if (params.content_type) searchParams.append("content_type", params.content_type);
  if (params.content_id) searchParams.append("content_id", params.content_id);
  if (params.parent_id) searchParams.append("parent_id", params.parent_id);
  if (params.limit) searchParams.append("limit", params.limit.toString());
  if (params.offset) searchParams.append("offset", params.offset.toString());

  const response = await fetch(
    `${API_URL}/api/v1/workspaces/${workspaceId}/comments?${searchParams.toString()}`,
    { headers: authHeaders(token) }
  );
  return handleResponse<CommentListResponse>(response);
}

export async function deleteComment(
  commentId: string,
  token?: string
): Promise<{ success: boolean; message: string }> {
  const response = await fetch(`${API_URL}/api/v1/comments/${commentId}`, {
    method: "DELETE",
    headers: authHeaders(token),
  });
  return handleResponse(response);
}

// =============================================================================
// Publishing API
// =============================================================================

export async function publishMap(
  data: PublishMapRequest,
  token?: string
): Promise<PublishMapResponse> {
  const response = await fetch(`${API_URL}/api/v1/publish`, {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse<PublishMapResponse>(response);
}

export async function getPublishedMap(slug: string): Promise<PublishedMapDetail> {
  const response = await fetch(`${API_URL}/api/v1/publish/${slug}`);
  return handleResponse<PublishedMapDetail>(response);
}

export async function updatePublishedMap(
  slug: string,
  data: UpdatePublishedMapRequest,
  token?: string
): Promise<PublishMapResponse> {
  const response = await fetch(`${API_URL}/api/v1/publish/${slug}`, {
    method: "PUT",
    headers: authHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse<PublishMapResponse>(response);
}

export async function unpublishMap(
  slug: string,
  token?: string
): Promise<{ success: boolean; message: string }> {
  const response = await fetch(`${API_URL}/api/v1/publish/${slug}`, {
    method: "DELETE",
    headers: authHeaders(token),
  });
  return handleResponse(response);
}

export async function listPublicMaps(
  params: { search?: string; limit?: number; offset?: number } = {}
): Promise<PublishedMapListResponse> {
  const searchParams = new URLSearchParams();
  if (params.search) searchParams.append("search", params.search);
  if (params.limit) searchParams.append("limit", params.limit.toString());
  if (params.offset) searchParams.append("offset", params.offset.toString());

  const response = await fetch(
    `${API_URL}/api/v1/publish?${searchParams.toString()}`
  );
  return handleResponse<PublishedMapListResponse>(response);
}

export async function listUserMaps(
  params: { limit?: number; offset?: number } = {},
  token?: string
): Promise<PublishedMapListResponse> {
  const searchParams = new URLSearchParams();
  if (params.limit) searchParams.append("limit", params.limit.toString());
  if (params.offset) searchParams.append("offset", params.offset.toString());

  const response = await fetch(
    `${API_URL}/api/v1/publish/user/list?${searchParams.toString()}`,
    { headers: authHeaders(token) }
  );
  return handleResponse<PublishedMapListResponse>(response);
}

export async function getMapEmbed(
  slug: string
): Promise<{ title: string; config: Record<string, unknown>; embed: boolean }> {
  const response = await fetch(`${API_URL}/api/v1/embed/map/${slug}`);
  return handleResponse(response);
}

export { ApiError };
