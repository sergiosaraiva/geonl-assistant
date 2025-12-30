"""
Report generation services.

Provides:
- ReportService: Main CRUD and generation orchestration
- ContentGenerator: LLM-powered content generation
- PDFGenerator: PDF generation using WeasyPrint
- PPTXGenerator: PowerPoint generation using python-pptx
"""
from app.services.reports.report_service import (
    ReportService,
    ReportServiceError,
    ReportNotFoundError,
    ReportPermissionError,
    ReportGenerationError,
    ReportQuotaError,
    get_report_service,
)

__all__ = [
    "ReportService",
    "ReportServiceError",
    "ReportNotFoundError",
    "ReportPermissionError",
    "ReportGenerationError",
    "ReportQuotaError",
    "get_report_service",
]
