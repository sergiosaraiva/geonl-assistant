"""
Pydantic schemas for Collaborative Workspaces API.

These schemas define request/response models for workspaces, sharing,
comments, and publishing features.
"""
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# =============================================================================
# Enums
# =============================================================================


class WorkspaceRole(str, Enum):
    """Roles for workspace members."""
    OWNER = "owner"
    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"


class ShareVisibility(str, Enum):
    """Visibility options for shared content."""
    PRIVATE = "private"
    WORKSPACE = "workspace"
    LINK = "link"
    PUBLIC = "public"


class ContentType(str, Enum):
    """Types of shareable content."""
    QUERY = "query"
    WORKFLOW = "workflow"
    LAYER = "layer"
    MAP = "map"


# =============================================================================
# Workspace Schemas
# =============================================================================


class WorkspaceSettings(BaseModel):
    """Workspace configuration settings."""
    default_visibility: ShareVisibility = ShareVisibility.PRIVATE
    allow_public_sharing: bool = True
    allow_comments: bool = True
    max_members: int | None = None


class WorkspaceBase(BaseModel):
    """Base workspace fields."""
    name: str = Field(..., min_length=1, max_length=255, description="Workspace name")
    description: str | None = Field(default=None, max_length=2000, description="Workspace description")


class WorkspaceCreate(WorkspaceBase):
    """Request to create a workspace."""
    settings: WorkspaceSettings | None = Field(default=None, description="Workspace settings")


class WorkspaceUpdate(BaseModel):
    """Request to update a workspace."""
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    settings: WorkspaceSettings | None = None


class WorkspaceSummary(WorkspaceBase):
    """Summary workspace info for listings."""
    id: UUID
    owner_id: UUID
    member_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WorkspaceDetail(WorkspaceBase):
    """Full workspace details."""
    id: UUID
    owner_id: UUID
    settings: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime
    member_count: int = 0
    current_user_role: WorkspaceRole | None = None

    model_config = ConfigDict(from_attributes=True)


class WorkspaceListResponse(BaseModel):
    """Response listing user's workspaces."""
    workspaces: list[WorkspaceSummary]
    total: int


class WorkspaceResponse(BaseModel):
    """Single workspace response."""
    success: bool = True
    workspace: WorkspaceDetail


# =============================================================================
# Member Schemas
# =============================================================================


class MemberBase(BaseModel):
    """Base member fields."""
    user_id: UUID | None = None
    email: EmailStr | None = None
    role: WorkspaceRole = WorkspaceRole.VIEWER


class InviteMemberRequest(BaseModel):
    """Request to invite a member to workspace."""
    email: EmailStr = Field(..., description="Email of user to invite")
    role: WorkspaceRole = Field(default=WorkspaceRole.VIEWER, description="Role to assign")


class UpdateMemberRoleRequest(BaseModel):
    """Request to update a member's role."""
    role: WorkspaceRole = Field(..., description="New role for the member")


class MemberInfo(BaseModel):
    """Workspace member information."""
    id: UUID
    user_id: UUID
    username: str
    email: str
    role: WorkspaceRole
    invited_at: datetime
    accepted_at: datetime | None = None
    invited_by_username: str | None = None

    model_config = ConfigDict(from_attributes=True)


class MemberListResponse(BaseModel):
    """Response listing workspace members."""
    members: list[MemberInfo]
    total: int


class InviteMemberResponse(BaseModel):
    """Response after inviting a member."""
    success: bool = True
    message: str
    member: MemberInfo | None = None


class RemoveMemberResponse(BaseModel):
    """Response after removing a member."""
    success: bool = True
    message: str


# =============================================================================
# Sharing Schemas
# =============================================================================


class CreateShareLinkRequest(BaseModel):
    """Request to create a share link."""
    content_type: ContentType = Field(..., description="Type of content to share")
    content_id: UUID = Field(..., description="ID of content to share")
    workspace_id: UUID | None = Field(default=None, description="Optional workspace context")
    visibility: ShareVisibility = Field(default=ShareVisibility.LINK, description="Share visibility")
    password: str | None = Field(default=None, min_length=6, max_length=100, description="Optional password protection")
    expires_in_days: int | None = Field(default=None, ge=1, le=365, description="Link expiration in days")


class ShareLinkInfo(BaseModel):
    """Share link information."""
    id: UUID
    share_token: str
    content_type: ContentType
    content_id: UUID
    visibility: ShareVisibility
    has_password: bool = False
    expires_at: datetime | None = None
    view_count: int = 0
    created_at: datetime
    created_by_username: str

    model_config = ConfigDict(from_attributes=True)


class CreateShareLinkResponse(BaseModel):
    """Response after creating a share link."""
    success: bool = True
    share_link: ShareLinkInfo
    full_url: str = Field(..., description="Full shareable URL")


class VerifySharePasswordRequest(BaseModel):
    """Request to verify share link password."""
    password: str = Field(..., min_length=1)


class SharedContentResponse(BaseModel):
    """Response with shared content data."""
    content_type: ContentType
    content_id: UUID
    content_data: dict[str, Any] = Field(..., description="The actual shared content")
    visibility: ShareVisibility
    created_by: str
    created_at: datetime


class RevokeShareLinkResponse(BaseModel):
    """Response after revoking a share link."""
    success: bool = True
    message: str


# =============================================================================
# Comment Schemas
# =============================================================================


class CommentBase(BaseModel):
    """Base comment fields."""
    body: str = Field(..., min_length=1, max_length=10000, description="Comment text")


class CreateCommentRequest(CommentBase):
    """Request to create a comment."""
    content_type: ContentType = Field(..., description="Type of content being commented on")
    content_id: UUID = Field(..., description="ID of content being commented on")
    parent_id: UUID | None = Field(default=None, description="Parent comment ID for replies")
    location: dict[str, float] | None = Field(
        default=None,
        description="Optional map location {'lng': float, 'lat': float}"
    )

    @field_validator('location')
    @classmethod
    def validate_location(cls, v):
        if v is not None:
            if 'lng' not in v or 'lat' not in v:
                raise ValueError("Location must have 'lng' and 'lat' keys")
            if not -180 <= v['lng'] <= 180:
                raise ValueError("Longitude must be between -180 and 180")
            if not -90 <= v['lat'] <= 90:
                raise ValueError("Latitude must be between -90 and 90")
        return v


class UpdateCommentRequest(BaseModel):
    """Request to update a comment."""
    body: str = Field(..., min_length=1, max_length=10000)


class CommentInfo(BaseModel):
    """Comment information."""
    id: UUID
    workspace_id: UUID
    content_type: ContentType
    content_id: UUID
    user_id: UUID
    username: str
    parent_id: UUID | None = None
    body: str
    location: dict[str, float] | None = None
    created_at: datetime
    updated_at: datetime
    reply_count: int = 0

    model_config = ConfigDict(from_attributes=True)


class CommentListResponse(BaseModel):
    """Response listing comments."""
    comments: list[CommentInfo]
    total: int


class CommentResponse(BaseModel):
    """Single comment response."""
    success: bool = True
    comment: CommentInfo


class DeleteCommentResponse(BaseModel):
    """Response after deleting a comment."""
    success: bool = True
    message: str


# =============================================================================
# Publishing Schemas
# =============================================================================


class MapConfig(BaseModel):
    """Map configuration for published maps."""
    center: list[float] = Field(..., min_length=2, max_length=2, description="[lng, lat] center point")
    zoom: float = Field(..., ge=0, le=22, description="Zoom level")
    layers: list[dict[str, Any]] = Field(default_factory=list, description="Layer configurations")
    style: dict[str, Any] = Field(default_factory=dict, description="Map style options")
    bounds: list[float] | None = Field(default=None, description="Optional bounds [minLng, minLat, maxLng, maxLat]")

    @field_validator('center')
    @classmethod
    def validate_center(cls, v):
        if len(v) != 2:
            raise ValueError("Center must be [lng, lat]")
        lng, lat = v
        if not -180 <= lng <= 180:
            raise ValueError("Longitude must be between -180 and 180")
        if not -90 <= lat <= 90:
            raise ValueError("Latitude must be between -90 and 90")
        return v


class PublishMapRequest(BaseModel):
    """Request to publish a map."""
    title: str = Field(..., min_length=1, max_length=255, description="Map title")
    description: str | None = Field(default=None, max_length=2000)
    workspace_id: UUID | None = Field(default=None, description="Optional workspace context")
    config: MapConfig = Field(..., description="Map configuration")
    is_public: bool = Field(default=False, description="Whether map is publicly listed")
    custom_slug: str | None = Field(
        default=None,
        min_length=3,
        max_length=80,
        pattern=r'^[a-z0-9][a-z0-9-]*[a-z0-9]$',
        description="Custom URL slug (optional)"
    )


class UpdatePublishedMapRequest(BaseModel):
    """Request to update a published map."""
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    config: MapConfig | None = None
    is_public: bool | None = None


class PublishedMapInfo(BaseModel):
    """Published map information."""
    id: UUID
    workspace_id: UUID | None
    title: str
    description: str | None
    slug: str
    is_public: bool
    view_count: int
    created_by: UUID
    created_by_username: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PublishedMapDetail(PublishedMapInfo):
    """Full published map details including config."""
    config: dict[str, Any]
    embed_code: str


class PublishMapResponse(BaseModel):
    """Response after publishing a map."""
    success: bool = True
    map: PublishedMapDetail
    public_url: str


class PublishedMapListResponse(BaseModel):
    """Response listing published maps."""
    maps: list[PublishedMapInfo]
    total: int


class UnpublishMapResponse(BaseModel):
    """Response after unpublishing a map."""
    success: bool = True
    message: str


# =============================================================================
# Error Schemas
# =============================================================================


class CollaborationErrorCode(str, Enum):
    """Error codes for collaboration operations."""
    WORKSPACE_NOT_FOUND = "WORKSPACE_NOT_FOUND"
    WORKSPACE_ACCESS_DENIED = "WORKSPACE_ACCESS_DENIED"
    MEMBER_NOT_FOUND = "MEMBER_NOT_FOUND"
    MEMBER_ALREADY_EXISTS = "MEMBER_ALREADY_EXISTS"
    CANNOT_REMOVE_OWNER = "CANNOT_REMOVE_OWNER"
    SHARE_NOT_FOUND = "SHARE_NOT_FOUND"
    SHARE_EXPIRED = "SHARE_EXPIRED"
    SHARE_PASSWORD_REQUIRED = "SHARE_PASSWORD_REQUIRED"
    SHARE_PASSWORD_INVALID = "SHARE_PASSWORD_INVALID"
    COMMENT_NOT_FOUND = "COMMENT_NOT_FOUND"
    PUBLISHED_MAP_NOT_FOUND = "PUBLISHED_MAP_NOT_FOUND"
    SLUG_ALREADY_EXISTS = "SLUG_ALREADY_EXISTS"
    PERMISSION_DENIED = "PERMISSION_DENIED"


class CollaborationError(BaseModel):
    """Collaboration operation error response."""
    success: bool = False
    error_code: CollaborationErrorCode
    message: str
    details: str | None = None
