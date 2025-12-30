"""
Workflow database models for agentic GIS multi-step spatial reasoning.
"""
import uuid
from datetime import UTC, datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, SmallInteger, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

# Current schema version for workflows
WORKFLOW_SCHEMA_VERSION = 1

if TYPE_CHECKING:
    from app.models.user import User


class WorkflowStatus(str, Enum):
    """Workflow execution status."""
    PLANNING = "planning"
    AWAITING_APPROVAL = "awaiting_approval"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class StepStatus(str, Enum):
    """Individual step execution status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class Workflow(Base):
    """
    Workflow model for tracking multi-step spatial analysis.

    A workflow represents a complex spatial analysis goal that is broken down
    into multiple executable steps by the AI planner.
    """
    __tablename__ = "workflows"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    goal: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default=WorkflowStatus.PLANNING.value,
        nullable=False,
    )
    plan: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )
    current_step: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    results: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )
    final_summary: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    schema_version: Mapped[int] = mapped_column(
        SmallInteger,
        default=WORKFLOW_SCHEMA_VERSION,
        nullable=False,
        doc="Schema version for forward compatibility",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="workflows",
    )
    steps: Mapped[list["WorkflowStep"]] = relationship(
        "WorkflowStep",
        back_populates="workflow",
        cascade="all, delete-orphan",
        order_by="WorkflowStep.step_number",
    )

    def to_dict(self) -> dict:
        """Convert workflow to dictionary representation."""
        return {
            "id": str(self.id),
            "user_id": str(self.user_id),
            "goal": self.goal,
            "status": self.status,
            "plan": self.plan,
            "current_step": self.current_step,
            "results": self.results,
            "final_summary": self.final_summary,
            "error_message": self.error_message,
            "schema_version": self.schema_version,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "steps": [step.to_dict() for step in self.steps] if self.steps else [],
        }


class WorkflowStep(Base):
    """
    Individual step within a workflow.

    Each step represents a single operation (query, buffer, intersection, etc.)
    that contributes to the overall analysis goal.
    """
    __tablename__ = "workflow_steps"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    workflow_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workflows.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    step_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    operation_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    parameters: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )
    depends_on: Mapped[list | None] = mapped_column(
        JSONB,
        nullable=True,
        default=list,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default=StepStatus.PENDING.value,
        nullable=False,
    )
    result: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )
    result_count: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    workflow: Mapped["Workflow"] = relationship(
        "Workflow",
        back_populates="steps",
    )

    def to_dict(self) -> dict:
        """Convert step to dictionary representation."""
        return {
            "id": str(self.id),
            "workflow_id": str(self.workflow_id),
            "step_number": self.step_number,
            "operation_type": self.operation_type,
            "description": self.description,
            "parameters": self.parameters,
            "depends_on": self.depends_on,
            "status": self.status,
            "result": self.result,
            "result_count": self.result_count,
            "error_message": self.error_message,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }
