"""
Template database models for pre-built analysis templates.
"""
import uuid
from datetime import UTC, datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.user import User


class TemplateCategory(str, Enum):
    """Template categories."""
    RETAIL_REAL_ESTATE = "retail_real_estate"
    LOGISTICS_OPERATIONS = "logistics_operations"
    MARKETING_SALES = "marketing_sales"
    PUBLIC_SECTOR = "public_sector"
    CUSTOM = "custom"


class Template(Base):
    """
    Pre-built analysis template.

    Templates define multi-step wizards that guide users through
    common GIS analysis workflows.
    """

    __tablename__ = "templates"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    # Basic info
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    short_description: Mapped[str] = mapped_column(String(500), nullable=True)

    # Categorization
    category: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default=TemplateCategory.CUSTOM.value,
    )
    tags: Mapped[list[str]] = mapped_column(
        ARRAY(String(50)),
        default=list,
        nullable=False,
    )

    # Template definition (JSON structure)
    # {
    #   "steps": [
    #     {
    #       "id": "step_1",
    #       "type": "input" | "map_select" | "layer_select" | "confirmation",
    #       "title": "...",
    #       "description": "...",
    #       "field": "field_name",
    #       "required": true,
    #       "options": [...] (for select fields),
    #       "validation": {...}
    #     }
    #   ],
    #   "workflow": {
    #     "goal_template": "Find {business_type} locations in {search_area}",
    #     "required_layers": ["geo_parks", ...],
    #     "operations": [...]
    #   },
    #   "outputs": {
    #     "primary": "map",
    #     "include_table": true,
    #     "include_export": true
    #   }
    # }
    definition: Mapped[dict] = mapped_column(JSONB, nullable=False)

    # Visual
    icon: Mapped[str | None] = mapped_column(String(100), nullable=True)  # Icon name or URL
    thumbnail_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    color: Mapped[str | None] = mapped_column(String(20), nullable=True)  # Hex color for UI

    # Ownership and visibility
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Stats
    use_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    featured_order: Mapped[int | None] = mapped_column(Integer, nullable=True)  # For ordering featured templates

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Timestamps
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
    creator: Mapped["User | None"] = relationship(
        "User",
        back_populates="templates",
        foreign_keys=[created_by],
    )
    executions: Mapped[list["TemplateExecution"]] = relationship(
        "TemplateExecution",
        back_populates="template",
        cascade="all, delete-orphan",
    )


class TemplateExecution(Base):
    """
    Record of a template being executed by a user.

    Tracks user inputs and workflow results for analytics and history.
    """

    __tablename__ = "template_executions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    template_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("templates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Execution data
    inputs: Mapped[dict] = mapped_column(JSONB, nullable=False)  # User's inputs for each step
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workflows.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",  # pending, running, completed, failed
        nullable=False,
    )
    result_summary: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Timestamps
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    template: Mapped["Template"] = relationship("Template", back_populates="executions")
    user: Mapped["User"] = relationship("User", back_populates="template_executions")
