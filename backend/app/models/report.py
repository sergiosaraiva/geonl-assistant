"""
Report database models for natural language report generation.

Supports:
- Multiple report types (executive summary, detailed analysis, presentation, web report)
- Multiple output formats (PDF, PowerPoint, HTML)
- Public sharing via secure tokens
- Integration with workflows and queries
"""
import secrets
import uuid
from datetime import UTC, datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.workflow import Workflow


class ReportType(str, Enum):
    """Types of reports that can be generated."""

    EXECUTIVE_SUMMARY = "executive_summary"
    DETAILED_ANALYSIS = "detailed_analysis"
    PRESENTATION = "presentation"
    WEB_REPORT = "web_report"


class ReportFormat(str, Enum):
    """Output formats for reports."""

    PDF = "pdf"
    PPTX = "pptx"
    HTML = "html"


class ReportStatus(str, Enum):
    """Report generation status."""

    PENDING = "pending"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"


def generate_share_token() -> str:
    """Generate a cryptographically secure share token (64 characters)."""
    return secrets.token_urlsafe(48)


class Report(Base):
    """
    Report model for storing generated reports.

    Reports can be generated from workflows or individual queries,
    and can be shared via public links with optional expiration.
    """

    __tablename__ = "reports"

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
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workflows.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    query_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
    )

    # Report metadata
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    report_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default=ReportType.EXECUTIVE_SUMMARY.value,
    )
    format: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=ReportFormat.PDF.value,
    )
    template: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Report content
    sections: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    generated_content: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Generation status
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=ReportStatus.PENDING.value,
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # File storage
    file_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Sharing
    share_token: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        unique=True,
    )
    is_public: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    view_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="reports")
    workflow: Mapped["Workflow | None"] = relationship("Workflow")

    def to_dict(self) -> dict:
        """Convert report to dictionary representation."""
        return {
            "id": str(self.id),
            "user_id": str(self.user_id),
            "workflow_id": str(self.workflow_id) if self.workflow_id else None,
            "query_id": str(self.query_id) if self.query_id else None,
            "title": self.title,
            "report_type": self.report_type,
            "format": self.format,
            "template": self.template,
            "sections": self.sections,
            "status": self.status,
            "error_message": self.error_message,
            "file_path": self.file_path,
            "file_size_bytes": self.file_size_bytes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "share_token": self.share_token,
            "is_public": self.is_public,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "view_count": self.view_count,
        }

    def __repr__(self) -> str:
        """String representation of report."""
        return f"<Report(id={self.id}, title='{self.title}', status={self.status})>"
