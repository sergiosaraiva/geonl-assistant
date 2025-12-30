"""
Report schemas for request/response validation.

Supports:
- Report generation requests with various configurations
- Report listing and filtering
- Share link generation and management
- Public report viewing
"""
import html
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ReportType(str, Enum):
    """Types of reports."""

    EXECUTIVE_SUMMARY = "executive_summary"
    DETAILED_ANALYSIS = "detailed_analysis"
    PRESENTATION = "presentation"
    WEB_REPORT = "web_report"


class ReportFormat(str, Enum):
    """Output formats."""

    PDF = "pdf"
    PPTX = "pptx"
    HTML = "html"


class ReportStatus(str, Enum):
    """Generation status."""

    PENDING = "pending"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"


# =============================================================================
# Report Section Schemas
# =============================================================================


class ReportSection(BaseModel):
    """A section within a report."""

    id: str = Field(..., min_length=1, max_length=50)
    title: str = Field(..., min_length=1, max_length=200)
    type: str = Field(
        ...,
        pattern=r"^(summary|methodology|findings|visualization|recommendations|data_table|custom)$",
    )
    content: str | None = None
    data: dict[str, Any] | None = None
    visualization_config: dict[str, Any] | None = None
    order: int = 0


# =============================================================================
# Request Schemas
# =============================================================================


class GenerateReportRequest(BaseModel):
    """Request to generate a new report."""

    title: str = Field(..., min_length=1, max_length=255)
    report_type: ReportType = ReportType.EXECUTIVE_SUMMARY
    format: ReportFormat = ReportFormat.PDF
    workflow_id: UUID | None = None
    query_id: UUID | None = None
    geojson: dict[str, Any] | None = None
    query_context: dict[str, Any] | None = None
    template: str | None = Field(None, max_length=100)
    custom_sections: list[ReportSection] | None = None
    include_map: bool = True
    include_data_table: bool = True
    natural_language_prompt: str | None = Field(None, max_length=2000)

    @field_validator("title")
    @classmethod
    def sanitize_title(cls, v: str) -> str:
        """Sanitize title to prevent XSS."""
        return html.escape(v.strip())

    @field_validator("natural_language_prompt")
    @classmethod
    def sanitize_prompt(cls, v: str | None) -> str | None:
        """Sanitize natural language prompt."""
        if v is None:
            return None
        return v.strip()


class ShareReportRequest(BaseModel):
    """Request to generate a share link."""

    is_public: bool = True
    expires_in_days: int | None = Field(None, ge=1, le=365)


# =============================================================================
# Response Schemas
# =============================================================================


class ReportResponse(BaseModel):
    """Full report details."""

    id: UUID
    user_id: UUID
    workflow_id: UUID | None
    query_id: UUID | None
    title: str
    report_type: str
    format: str
    template: str | None
    sections: dict[str, Any]
    status: ReportStatus
    error_message: str | None
    file_size_bytes: int | None
    created_at: datetime
    completed_at: datetime | None
    share_token: str | None
    is_public: bool
    expires_at: datetime | None
    view_count: int
    download_url: str | None = None
    share_url: str | None = None

    model_config = ConfigDict(from_attributes=True)


class ReportSummary(BaseModel):
    """Summary for report listings."""

    id: UUID
    title: str
    report_type: str
    format: str
    status: ReportStatus
    created_at: datetime
    completed_at: datetime | None
    file_size_bytes: int | None
    is_public: bool
    view_count: int

    model_config = ConfigDict(from_attributes=True)


class ReportListResponse(BaseModel):
    """Paginated list of reports."""

    reports: list[ReportSummary]
    total: int


class ShareLinkResponse(BaseModel):
    """Response for share link generation."""

    share_url: str
    share_token: str
    expires_at: datetime | None
    is_public: bool


class PublicReportResponse(BaseModel):
    """Public view of a report."""

    id: UUID
    title: str
    report_type: str
    format: str
    created_at: datetime
    content_html: str | None = None
    download_available: bool = False


# =============================================================================
# Report Templates
# =============================================================================


class ReportTemplateInfo(BaseModel):
    """Information about a report template."""

    id: str
    name: str
    description: str
    report_type: ReportType
    preview_url: str | None = None


# Predefined report templates
REPORT_TEMPLATES: dict[str, ReportTemplateInfo] = {
    "default_executive": ReportTemplateInfo(
        id="default_executive",
        name="Executive Summary",
        description="1-2 page high-level summary with key findings and recommendations",
        report_type=ReportType.EXECUTIVE_SUMMARY,
    ),
    "default_detailed": ReportTemplateInfo(
        id="default_detailed",
        name="Detailed Analysis",
        description="Comprehensive 5-15 page analysis with full methodology and data",
        report_type=ReportType.DETAILED_ANALYSIS,
    ),
    "site_selection": ReportTemplateInfo(
        id="site_selection",
        name="Site Selection Report",
        description="Score-ranked location analysis with comparison tables",
        report_type=ReportType.DETAILED_ANALYSIS,
    ),
    "market_analysis": ReportTemplateInfo(
        id="market_analysis",
        name="Market Analysis",
        description="Market overview, competitor analysis, and opportunity areas",
        report_type=ReportType.DETAILED_ANALYSIS,
    ),
    "default_presentation": ReportTemplateInfo(
        id="default_presentation",
        name="Presentation Deck",
        description="10-20 slide PowerPoint presentation for stakeholders",
        report_type=ReportType.PRESENTATION,
    ),
    "default_web": ReportTemplateInfo(
        id="default_web",
        name="Interactive Web Report",
        description="Shareable HTML report with embedded interactive map",
        report_type=ReportType.WEB_REPORT,
    ),
}
