/**
 * TypeScript types for Collaborative Workspaces feature.
 */

// =============================================================================
// Enums
// =============================================================================

export type WorkspaceRole = "owner" | "admin" | "editor" | "viewer";

export type ShareVisibility = "private" | "workspace" | "link" | "public";

export type ContentType = "query" | "workflow" | "layer" | "map";

// =============================================================================
// Workspace Types
// =============================================================================

export interface WorkspaceSettings {
  default_visibility: ShareVisibility;
  allow_public_sharing: boolean;
  allow_comments: boolean;
  max_members?: number;
}

export interface WorkspaceSummary {
  id: string;
  name: string;
  description?: string;
  owner_id: string;
  member_count: number;
  created_at: string;
  updated_at: string;
}

export interface WorkspaceDetail extends WorkspaceSummary {
  settings: WorkspaceSettings;
  current_user_role?: WorkspaceRole;
}

export interface CreateWorkspaceRequest {
  name: string;
  description?: string;
  settings?: Partial<WorkspaceSettings>;
}

export interface UpdateWorkspaceRequest {
  name?: string;
  description?: string;
  settings?: Partial<WorkspaceSettings>;
}

export interface WorkspaceListResponse {
  workspaces: WorkspaceSummary[];
  total: number;
}

export interface WorkspaceResponse {
  success: boolean;
  workspace: WorkspaceDetail;
}

// =============================================================================
// Member Types
// =============================================================================

export interface MemberInfo {
  id: string;
  user_id: string;
  username: string;
  email: string;
  role: WorkspaceRole;
  invited_at: string;
  accepted_at?: string;
  invited_by_username?: string;
}

export interface InviteMemberRequest {
  email: string;
  role: WorkspaceRole;
}

export interface UpdateMemberRoleRequest {
  role: WorkspaceRole;
}

export interface MemberListResponse {
  members: MemberInfo[];
  total: number;
}

export interface InviteMemberResponse {
  success: boolean;
  message: string;
  member?: MemberInfo;
}

// =============================================================================
// Sharing Types
// =============================================================================

export interface ShareLinkInfo {
  id: string;
  share_token: string;
  content_type: ContentType;
  content_id: string;
  visibility: ShareVisibility;
  has_password: boolean;
  expires_at?: string;
  view_count: number;
  created_at: string;
  created_by_username: string;
}

export interface CreateShareLinkRequest {
  content_type: ContentType;
  content_id: string;
  workspace_id?: string;
  visibility: ShareVisibility;
  password?: string;
  expires_in_days?: number;
}

export interface CreateShareLinkResponse {
  success: boolean;
  share_link: ShareLinkInfo;
  full_url: string;
}

export interface SharedContentResponse {
  content_type: ContentType;
  content_id: string;
  content_data: Record<string, unknown>;
  visibility: ShareVisibility;
  created_by: string;
  created_at: string;
}

export interface ShareListResponse {
  shares: ShareLinkInfo[];
  total: number;
}

// =============================================================================
// Comment Types
// =============================================================================

export interface CommentLocation {
  lng: number;
  lat: number;
}

export interface CommentInfo {
  id: string;
  workspace_id: string;
  content_type: ContentType;
  content_id: string;
  user_id: string;
  username: string;
  parent_id?: string;
  body: string;
  location?: CommentLocation;
  created_at: string;
  updated_at: string;
  reply_count: number;
}

export interface CreateCommentRequest {
  content_type: ContentType;
  content_id: string;
  body: string;
  parent_id?: string;
  location?: CommentLocation;
}

export interface CommentListResponse {
  comments: CommentInfo[];
  total: number;
}

export interface CommentResponse {
  success: boolean;
  comment: CommentInfo;
}

// =============================================================================
// Publishing Types
// =============================================================================

export interface MapConfig {
  center: [number, number];
  zoom: number;
  layers: Array<Record<string, unknown>>;
  style: Record<string, unknown>;
  bounds?: [number, number, number, number];
}

export interface PublishedMapInfo {
  id: string;
  workspace_id?: string;
  title: string;
  description?: string;
  slug: string;
  is_public: boolean;
  view_count: number;
  created_by: string;
  created_by_username: string;
  created_at: string;
  updated_at: string;
}

export interface PublishedMapDetail extends PublishedMapInfo {
  config: MapConfig;
  embed_code: string;
}

export interface PublishMapRequest {
  title: string;
  description?: string;
  workspace_id?: string;
  config: MapConfig;
  is_public: boolean;
  custom_slug?: string;
}

export interface UpdatePublishedMapRequest {
  title?: string;
  description?: string;
  config?: MapConfig;
  is_public?: boolean;
}

export interface PublishMapResponse {
  success: boolean;
  map: PublishedMapDetail;
  public_url: string;
}

export interface PublishedMapListResponse {
  maps: PublishedMapInfo[];
  total: number;
}

// =============================================================================
// WebSocket Collaboration Types
// =============================================================================

export interface PresenceInfo {
  user_id: string;
  username: string;
  workspace_id: string;
  active_content_id?: string;
  cursor_position?: { x: number; y: number };
  color: string;
  last_seen: string;
  is_typing?: boolean;
}

export interface CollaborationEvent {
  type:
    | "user_joined"
    | "user_left"
    | "cursor_moved"
    | "content_updated"
    | "comment_added"
    | "typing_started"
    | "typing_stopped";
  workspace_id: string;
  user_id: string;
  username: string;
  timestamp: string;
  data?: Record<string, unknown>;
}

export interface CollaborationState {
  connected: boolean;
  workspace_id?: string;
  active_users: PresenceInfo[];
  typing_users: string[];
}
