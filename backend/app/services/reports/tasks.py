"""
Background tasks for report generation.

Handles asynchronous report generation with:
- Content generation via LLM
- PDF/PPTX/HTML rendering
- Status updates and error handling
- Metrics tracking
"""
import logging
import os
import time
from pathlib import Path
from typing import Callable
from uuid import UUID

from app.core.database import async_session_maker
from app.models.report import Report, ReportFormat, ReportStatus, ReportType
from app.services.reports.content_generator import ContentGenerator, get_content_generator
from app.services.reports.pdf_generator import get_pdf_generator
from app.services.reports.pptx_generator import get_pptx_generator
from app.services.reports.report_service import get_report_service

logger = logging.getLogger(__name__)

# Storage configuration
REPORT_STORAGE_DIR = os.getenv("REPORT_STORAGE_DIR", "/tmp/geonl_reports")

# Ensure storage directory exists
Path(REPORT_STORAGE_DIR).mkdir(parents=True, exist_ok=True)


async def run_report_generation(report_id: UUID, user_id: UUID) -> None:
    """
    Generate a report in the background.

    This function is designed to be run as a FastAPI background task.
    It creates its own database session and handles all errors internally,
    updating the report status accordingly.

    Args:
        report_id: Report to generate
        user_id: User ID for context
    """
    logger.info(f"Starting report generation for {report_id}")
    start_time = time.time()

    async with async_session_maker() as db:
        try:
            service = get_report_service()
            content_generator = get_content_generator()
            pdf_generator = get_pdf_generator()
            pptx_generator = get_pptx_generator()

            # Get report
            report = await db.get(Report, report_id)
            if not report:
                logger.error(f"Report {report_id} not found")
                return

            # Update status to generating
            await service.update_status(db, report_id, ReportStatus.GENERATING)
            await db.commit()

            # Extract data from sections
            sections = report.sections
            geojson = sections.get("geojson")
            query_context = sections.get("query_context", {})
            natural_language_prompt = sections.get("natural_language_prompt")
            workflow_steps = sections.get("workflow_steps")

            # Generate content based on report type
            logger.info(f"Generating content for report type: {report.report_type}")
            content = await _generate_content(
                content_generator=content_generator,
                report_type=report.report_type,
                title=report.title,
                query_context=query_context,
                geojson=geojson,
                natural_language_prompt=natural_language_prompt,
                workflow_steps=workflow_steps,
            )

            # Generate file based on format
            file_path = None
            file_size = None
            html_content = None

            if report.format == ReportFormat.PDF.value:
                logger.info(f"Generating PDF for report {report_id}")
                file_path, file_size = await pdf_generator.generate(
                    report_id=report_id,
                    title=report.title,
                    report_type=report.report_type,
                    content=content,
                    geojson=geojson,
                    output_dir=REPORT_STORAGE_DIR,
                )

            elif report.format == ReportFormat.PPTX.value:
                logger.info(f"Generating PPTX for report {report_id}")
                # For presentations, content should be a list of slides
                slides = content if isinstance(content, list) else []
                if not slides:
                    # Generate presentation content if not already in slide format
                    slides = await content_generator.generate_presentation_content(
                        title=report.title,
                        query_context=query_context,
                        geojson=geojson,
                    )

                file_path, file_size = await pptx_generator.generate(
                    report_id=report_id,
                    title=report.title,
                    slides=slides,
                    output_dir=REPORT_STORAGE_DIR,
                )

            elif report.format == ReportFormat.HTML.value:
                logger.info(f"Generating HTML for report {report_id}")
                # For HTML, render and store the content directly
                html_content = pdf_generator.render_html(
                    title=report.title,
                    report_type=report.report_type,
                    content=content,
                    geojson=geojson,
                )

            # Update report with results
            await service.update_status(
                db,
                report_id,
                ReportStatus.COMPLETED,
                generated_content=html_content,
                file_path=file_path,
                file_size_bytes=file_size,
            )
            await db.commit()

            elapsed = time.time() - start_time
            logger.info(f"Report {report_id} generated successfully in {elapsed:.2f}s")

        except Exception as e:
            logger.exception(f"Report generation failed for {report_id}: {e}")
            try:
                await service.update_status(
                    db,
                    report_id,
                    ReportStatus.FAILED,
                    error_message=str(e)[:500],  # Limit error message length
                )
                await db.commit()
            except Exception as update_error:
                logger.error(f"Failed to update report status: {update_error}")


async def _generate_content(
    content_generator: ContentGenerator,
    report_type: str,
    title: str,
    query_context: dict,
    geojson: dict | None,
    natural_language_prompt: str | None = None,
    workflow_steps: list | None = None,
) -> dict | list:
    """
    Generate report content based on type.

    Args:
        content_generator: ContentGenerator instance
        report_type: Type of report
        title: Report title
        query_context: Query/workflow context
        geojson: GeoJSON data
        natural_language_prompt: Optional user prompt
        workflow_steps: Workflow steps if from workflow

    Returns:
        Generated content (dict for most types, list for presentations)
    """
    if report_type == ReportType.EXECUTIVE_SUMMARY.value:
        return await content_generator.generate_executive_summary(
            title=title,
            query_context=query_context,
            geojson=geojson,
            natural_language_prompt=natural_language_prompt,
        )

    elif report_type == ReportType.DETAILED_ANALYSIS.value:
        return await content_generator.generate_detailed_analysis(
            title=title,
            query_context=query_context,
            geojson=geojson,
            workflow_steps=workflow_steps,
        )

    elif report_type == ReportType.PRESENTATION.value:
        return await content_generator.generate_presentation_content(
            title=title,
            query_context=query_context,
            geojson=geojson,
        )

    elif report_type == ReportType.WEB_REPORT.value:
        return await content_generator.generate_web_report_content(
            title=title,
            query_context=query_context,
            geojson=geojson,
        )

    else:
        # Default to executive summary for unknown types
        return await content_generator.generate_executive_summary(
            title=title,
            query_context=query_context,
            geojson=geojson,
            natural_language_prompt=natural_language_prompt,
        )


def create_report_generation_task(report_id: UUID, user_id: UUID) -> Callable:
    """
    Create a background task for report generation.

    Returns a callable that can be added to FastAPI's BackgroundTasks.

    Args:
        report_id: Report to generate
        user_id: User ID for context

    Returns:
        Callable that executes the report generation in the background
    """

    async def task():
        await run_report_generation(report_id, user_id)

    return task
