"""
Database models for Collaborative Workspaces.

Enables team collaboration with shared workspaces, real-time collaboration,
shareable maps, and publishable analyses.
"""
import secrets
import uuid
from datetime import UTC, datetime
from enum import Enum
from typing import TYPE_CHECKING, Any

from geoalchemy2 import Geometry
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.user import User


class WorkspaceRole(str, Enum):
    """Roles for workspace members."""
    OWNER = "owner"
    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"


class ShareVisibility(str, Enum):
    """Visibility options for shared content."""
    PRIVATE = "private"  # Only workspace members
    WORKSPACE = "workspace"  # All workspace members
    LINK = "link"  # Anyone with the link
    PUBLIC = "public"  # Publicly discoverable


class ContentType(str, Enum):
    """Types of shareable content."""
    QUERY = "query"
    WORKFLOW = "workflow"
    LAYER = "layer"
    MAP = "map"


# Role permissions (used for authorization checks)
ROLE_PERMISSIONS = {
    WorkspaceRole.OWNER: {
        "can_delete_workspace",
        "can_manage_members",
        "can_change_settings",
        "can_edit_content",
        "can_view_content",
        "can_share",
        "can_publish",
        "can_comment",
    },
    WorkspaceRole.ADMIN: {
        "can_manage_members",
        "can_change_settings",
        "can_edit_content",
        "can_view_content",
        "can_share",
        "can_publish",
        "can_comment",
    },
    WorkspaceRole.EDITOR: {
        "can_edit_content",
        "can_view_content",
        "can_share",
        "can_comment",
    },
    WorkspaceRole.VIEWER: {
        "can_view_content",
        "can_comment",
    },
}


def generate_share_token() -> str:
    """Generate a cryptographically secure share token (64 characters)."""
    return secrets.token_urlsafe(48)  # 48 bytes = 64 base64 characters


def generate_slug(title: str) -> str:
    """Generate a URL-safe slug from a title."""
    import re
    # Convert to lowercase and replace spaces with hyphens
    slug = title.lower().strip()
    # Remove special characters except hyphens
    slug = re.sub(r'[^a-z0-9\s-]', '', slug)
    # Replace spaces with hyphens
    slug = re.sub(r'[\s_]+', '-', slug)
    # Remove multiple consecutive hyphens
    slug = re.sub(r'-+', '-', slug)
    # Add random suffix for uniqueness
    slug = f"{slug[:80]}-{secrets.token_hex(4)}"
    return slug


class Workspace(Base):
    """
    Team workspace for collaboration.

    Workspaces contain shared layers, query history, and allow
    team members to collaborate on spatial analyses.
    """

    __tablename__ = "workspaces"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Workspace settings (e.g., default visibility, allowed features)
    settings: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    owner: Mapped["User"] = relationship(
        "User",
        foreign_keys=[owner_id],
    )
    members: Mapped[list["WorkspaceMember"]] = relationship(
        "WorkspaceMember",
        back_populates="workspace",
        cascade="all, delete-orphan",
    )
    shared_content: Mapped[list["SharedContent"]] = relationship(
        "SharedContent",
        back_populates="workspace",
        cascade="all, delete-orphan",
    )
    comments: Mapped[list["Comment"]] = relationship(
        "Comment",
        back_populates="workspace",
        cascade="all, delete-orphan",
    )
    published_maps: Mapped[list["PublishedMap"]] = relationship(
        "PublishedMap",
        back_populates="workspace",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("idx_workspace_owner", "owner_id"),
        Index("idx_workspace_created", "created_at"),
    )


class WorkspaceMember(Base):
    """
    Workspace membership with role-based access control.

    Users can be invited to workspaces with different roles:
    - owner: Full control (only one per workspace)
    - admin: Manage members and settings
    - editor: Create and edit content
    - viewer: View only
    """

    __tablename__ = "workspace_members"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[str] = mapped_column(
        String(20),
        default=WorkspaceRole.VIEWER.value,
        nullable=False,
    )
    invited_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    invited_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    # Invitation acceptance tracking
    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    workspace: Mapped["Workspace"] = relationship(
        "Workspace",
        back_populates="members",
    )
    user: Mapped["User"] = relationship(
        "User",
        foreign_keys=[user_id],
    )
    inviter: Mapped["User | None"] = relationship(
        "User",
        foreign_keys=[invited_by],
    )

    __table_args__ = (
        UniqueConstraint("workspace_id", "user_id", name="uq_workspace_user"),
        Index("idx_member_workspace_user", "workspace_id", "user_id"),
        Index("idx_member_user", "user_id"),
    )

    def has_permission(self, permission: str) -> bool:
        """Check if member has a specific permission."""
        role = WorkspaceRole(self.role)
        return permission in ROLE_PERMISSIONS.get(role, set())


class SharedContent(Base):
    """
    Shareable content with link-based access control.

    Supports:
    - Public/private/link sharing
    - Password protection
    - Expiring links
    - View count tracking
    """

    __tablename__ = "shared_content"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=True,  # Can share without workspace
        index=True,
    )
    content_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    content_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
    )
    # Cryptographically secure token for link sharing
    share_token: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        default=generate_share_token,
        index=True,
    )
    visibility: Mapped[str] = mapped_column(
        String(20),
        default=ShareVisibility.PRIVATE.value,
        nullable=False,
    )
    # Password protection (bcrypt hash)
    password_hash: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    # Link expiration
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    # Analytics
    view_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    workspace: Mapped["Workspace | None"] = relationship(
        "Workspace",
        back_populates="shared_content",
    )
    creator: Mapped["User"] = relationship(
        "User",
        foreign_keys=[created_by],
    )

    __table_args__ = (
        Index("idx_shared_token", "share_token"),
        Index("idx_shared_content", "content_type", "content_id"),
        Index("idx_shared_created_by", "created_by"),
        Index("idx_shared_expires", "expires_at"),
    )

    def is_expired(self) -> bool:
        """Check if the share link has expired."""
        if self.expires_at is None:
            return False
        return datetime.now(UTC) > self.expires_at

    def is_accessible(self, user_id: uuid.UUID | None = None) -> bool:
        """Check if content is accessible to a user (not considering password)."""
        if self.is_expired():
            return False

        visibility = ShareVisibility(self.visibility)

        if visibility == ShareVisibility.PUBLIC:
            return True
        if visibility == ShareVisibility.LINK:
            return True  # Anyone with the link can access
        if visibility == ShareVisibility.WORKSPACE:
            # Would need to check workspace membership
            return user_id is not None
        # PRIVATE requires explicit check
        return False


class Comment(Base):
    """
    Comments on workspace content with optional spatial anchoring.

    Comments can be:
    - Attached to specific content (query, map, etc.)
    - Anchored to a map location (spatial comment)
    - Threaded (replies to other comments)
    """

    __tablename__ = "comments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    content_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    content_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Thread support
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("comments.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    body: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    # Optional spatial anchor (point on map)
    geometry: Mapped[Any | None] = mapped_column(
        Geometry("POINT", srid=4326),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    workspace: Mapped["Workspace"] = relationship(
        "Workspace",
        back_populates="comments",
    )
    user: Mapped["User"] = relationship(
        "User",
        foreign_keys=[user_id],
    )
    parent: Mapped["Comment | None"] = relationship(
        "Comment",
        remote_side=[id],
        backref="replies",
    )

    __table_args__ = (
        Index("idx_comment_workspace", "workspace_id"),
        Index("idx_comment_content", "content_type", "content_id"),
        Index("idx_comment_user", "user_id"),
        Index("idx_comment_parent", "parent_id"),
        Index("idx_comment_created", "created_at"),
    )


class PublishedMap(Base):
    """
    Published map accessible via custom URL slug.

    Enables:
    - Public map sharing via /map/{slug}
    - Embeddable iframe code
    - Custom domain support (Enterprise)
    - Map configuration storage
    """

    __tablename__ = "published_maps"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=True,  # Can publish without workspace
        index=True,
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    # URL-safe unique slug
    slug: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
        index=True,
    )
    # Map configuration (center, zoom, layers, style, etc.)
    config: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )
    is_public: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    # Enterprise feature: custom domain
    custom_domain: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        unique=True,
    )
    # Analytics
    view_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    workspace: Mapped["Workspace | None"] = relationship(
        "Workspace",
        back_populates="published_maps",
    )
    creator: Mapped["User"] = relationship(
        "User",
        foreign_keys=[created_by],
    )

    __table_args__ = (
        Index("idx_published_slug", "slug"),
        Index("idx_published_workspace", "workspace_id"),
        Index("idx_published_creator", "created_by"),
        Index("idx_published_public", "is_public"),
    )

    def get_embed_code(self, base_url: str) -> str:
        """Generate iframe embed code for this map."""
        return f'<iframe src="{base_url}/embed/map/{self.slug}" width="100%" height="400" frameborder="0" allowfullscreen></iframe>'
