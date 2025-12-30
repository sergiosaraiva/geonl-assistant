"""
User database model.
"""
import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.api_key import APIKey
    from app.models.collaboration import Workspace, WorkspaceMember
    from app.models.layers import UserEnabledDataset, UserLayer, UserStorage
    from app.models.observatory import UserObservatoryAccess
    from app.models.report import Report
    from app.models.saved_query import SavedQuery
    from app.models.template import Template, TemplateExecution
    from app.models.vision import VisionAnalysis
    from app.models.workflow import Workflow


class User(Base):
    """User model for authentication."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )
    username: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        index=True,
        nullable=False,
    )
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    is_superuser: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    tier: Mapped[str] = mapped_column(
        String(20),
        default="free",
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

    # SSO fields (for users authenticated via SSO)
    sso_provider: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        index=True,
    )
    sso_user_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    sso_metadata: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    # Relationships for layer management
    layers: Mapped[list["UserLayer"]] = relationship(
        "UserLayer",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    storage: Mapped["UserStorage | None"] = relationship(
        "UserStorage",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    enabled_datasets: Mapped[list["UserEnabledDataset"]] = relationship(
        "UserEnabledDataset",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    saved_queries: Mapped[list["SavedQuery"]] = relationship(
        "SavedQuery",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    api_keys: Mapped[list["APIKey"]] = relationship(
        "APIKey",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    workflows: Mapped[list["Workflow"]] = relationship(
        "Workflow",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    observatory_datasets: Mapped[list["UserObservatoryAccess"]] = relationship(
        "UserObservatoryAccess",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    workspace_memberships: Mapped[list["WorkspaceMember"]] = relationship(
        "WorkspaceMember",
        foreign_keys="WorkspaceMember.user_id",
        cascade="all, delete-orphan",
    )
    owned_workspaces: Mapped[list["Workspace"]] = relationship(
        "Workspace",
        foreign_keys="Workspace.owner_id",
        cascade="all, delete-orphan",
    )
    templates: Mapped[list["Template"]] = relationship(
        "Template",
        back_populates="creator",
        foreign_keys="Template.created_by",
    )
    template_executions: Mapped[list["TemplateExecution"]] = relationship(
        "TemplateExecution",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    vision_analyses: Mapped[list["VisionAnalysis"]] = relationship(
        "VisionAnalysis",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    reports: Mapped[list["Report"]] = relationship(
        "Report",
        back_populates="user",
        cascade="all, delete-orphan",
    )
