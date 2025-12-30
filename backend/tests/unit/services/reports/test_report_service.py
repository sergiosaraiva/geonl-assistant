"""
Unit tests for app/services/reports/report_service.py - Report service.
"""
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

# Import all models to ensure SQLAlchemy relationships are properly resolved
import app.models  # noqa: F401
from app.models.report import Report, ReportFormat, ReportStatus, ReportType
from app.schemas.report import (
    GenerateReportRequest,
    ReportFormat as SchemaReportFormat,
    ReportStatus as SchemaReportStatus,
    ReportType as SchemaReportType,
    ShareReportRequest,
)
from app.services.reports.report_service import (
    MAX_REPORTS_PER_USER,
    ReportNotFoundError,
    ReportPermissionError,
    ReportQuotaError,
    ReportService,
    get_report_service,
)


@pytest.fixture
def report_service():
    """Create a ReportService instance."""
    return ReportService()


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    db = AsyncMock()
    db.execute = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.delete = AsyncMock()
    db.get = AsyncMock()
    return db


@pytest.fixture
def valid_report_request():
    """Create a valid report generation request."""
    return GenerateReportRequest(
        title="Test Report",
        report_type=SchemaReportType.EXECUTIVE_SUMMARY,
        format=SchemaReportFormat.PDF,
        geojson={
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"name": "Test Park", "area": 100},
                    "geometry": {"type": "Point", "coordinates": [0, 0]},
                }
            ],
        },
    )


@pytest.fixture
def mock_report():
    """Create a mock report."""
    report = MagicMock(spec=Report)
    report.id = uuid4()
    report.user_id = uuid4()
    report.workflow_id = None
    report.query_id = None
    report.title = "Test Report"
    report.report_type = ReportType.EXECUTIVE_SUMMARY.value
    report.format = ReportFormat.PDF.value
    report.template = None
    report.sections = {"metadata": {}}
    report.generated_content = None
    report.status = ReportStatus.PENDING.value
    report.error_message = None
    report.file_path = None
    report.file_size_bytes = None
    report.created_at = datetime.now(UTC)
    report.completed_at = None
    report.share_token = None
    report.is_public = False
    report.expires_at = None
    report.view_count = 0
    return report


class TestReportServiceEscapeLikePattern:
    """Tests for LIKE pattern escaping."""

    def test_escape_backslash(self, report_service):
        """Backslash should be escaped."""
        result = report_service._escape_like_pattern("test\\pattern")
        assert result == "test\\\\pattern"

    def test_escape_percent(self, report_service):
        """Percent should be escaped."""
        result = report_service._escape_like_pattern("100% match")
        assert result == "100\\% match"

    def test_escape_underscore(self, report_service):
        """Underscore should be escaped."""
        result = report_service._escape_like_pattern("snake_case")
        assert result == "snake\\_case"

    def test_escape_multiple_characters(self, report_service):
        """Multiple special characters should all be escaped."""
        result = report_service._escape_like_pattern("test_100%\\value")
        assert result == "test\\_100\\%\\\\value"

    def test_escape_empty_string(self, report_service):
        """Empty string should return empty string."""
        result = report_service._escape_like_pattern("")
        assert result == ""


class TestReportServiceCreateReport:
    """Tests for creating reports."""

    @pytest.mark.asyncio
    async def test_create_report_success(
        self, report_service, mock_db, valid_report_request
    ):
        """Successful report creation should return a report."""
        user_id = uuid4()

        # Mock quota check
        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 0
        mock_db.execute.return_value = mock_count_result

        report = await report_service.create_report(mock_db, user_id, valid_report_request)

        assert mock_db.add.called
        assert mock_db.flush.called
        assert report.title == valid_report_request.title
        assert report.report_type == valid_report_request.report_type.value
        assert report.format == valid_report_request.format.value
        assert report.status == ReportStatus.PENDING.value

    @pytest.mark.asyncio
    async def test_create_report_quota_exceeded(
        self, report_service, mock_db, valid_report_request
    ):
        """Creating report when quota exceeded should raise ReportQuotaError."""
        user_id = uuid4()

        # Mock quota check - at max
        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = MAX_REPORTS_PER_USER
        mock_db.execute.return_value = mock_count_result

        with pytest.raises(ReportQuotaError, match="Maximum"):
            await report_service.create_report(mock_db, user_id, valid_report_request)

    @pytest.mark.asyncio
    async def test_create_report_with_workflow_not_owned(
        self, report_service, mock_db, valid_report_request
    ):
        """Creating report with workflow not owned should raise ReportPermissionError."""
        user_id = uuid4()
        valid_report_request.workflow_id = uuid4()

        # Mock quota check
        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 0
        mock_db.execute.return_value = mock_count_result

        # Mock workflow lookup - not found
        mock_db.get.return_value = None

        with pytest.raises(ReportPermissionError, match="Workflow not found"):
            await report_service.create_report(mock_db, user_id, valid_report_request)

    @pytest.mark.asyncio
    async def test_create_report_with_workflow_wrong_user(
        self, report_service, mock_db, valid_report_request
    ):
        """Creating report with another user's workflow should raise ReportPermissionError."""
        user_id = uuid4()
        valid_report_request.workflow_id = uuid4()

        # Mock quota check
        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 0
        mock_db.execute.return_value = mock_count_result

        # Mock workflow lookup - wrong user
        mock_workflow = MagicMock()
        mock_workflow.user_id = uuid4()  # Different user
        mock_db.get.return_value = mock_workflow

        with pytest.raises(ReportPermissionError, match="access denied"):
            await report_service.create_report(mock_db, user_id, valid_report_request)

    @pytest.mark.asyncio
    async def test_create_report_with_custom_sections(
        self, report_service, mock_db, valid_report_request
    ):
        """Creating report with custom sections should include them."""
        from app.schemas.report import ReportSection

        user_id = uuid4()
        valid_report_request.custom_sections = [
            ReportSection(
                id="custom-1",
                title="Custom Analysis",
                type="custom",
                content="Custom content here"
            )
        ]

        # Mock quota check
        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 0
        mock_db.execute.return_value = mock_count_result

        report = await report_service.create_report(mock_db, user_id, valid_report_request)

        assert "custom_sections" in report.sections
        assert len(report.sections["custom_sections"]) == 1


class TestReportServiceGetReport:
    """Tests for getting a single report."""

    @pytest.mark.asyncio
    async def test_get_report_success(self, report_service, mock_db, mock_report):
        """Get report by ID should return report."""
        mock_db.get.return_value = mock_report

        report = await report_service.get_report(
            mock_db, mock_report.id, mock_report.user_id
        )

        assert report == mock_report
        mock_db.get.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_report_not_found(self, report_service, mock_db):
        """Get non-existent report should raise ReportNotFoundError."""
        mock_db.get.return_value = None

        with pytest.raises(ReportNotFoundError, match="Report not found"):
            await report_service.get_report(mock_db, uuid4(), uuid4())

    @pytest.mark.asyncio
    async def test_get_report_wrong_user(self, report_service, mock_db, mock_report):
        """Get report by wrong user should raise ReportNotFoundError."""
        mock_db.get.return_value = mock_report
        wrong_user_id = uuid4()

        with pytest.raises(ReportNotFoundError, match="Report not found"):
            await report_service.get_report(mock_db, mock_report.id, wrong_user_id)


class TestReportServiceListReports:
    """Tests for listing reports."""

    @pytest.mark.asyncio
    async def test_list_reports_basic(self, report_service, mock_db, mock_report):
        """List reports should return reports and count."""
        mock_reports_result = MagicMock()
        mock_reports_result.scalars.return_value.all.return_value = [mock_report]

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 1

        mock_db.execute.side_effect = [mock_count_result, mock_reports_result]

        reports, total = await report_service.list_reports(mock_db, mock_report.user_id)

        assert len(reports) == 1
        assert total == 1

    @pytest.mark.asyncio
    async def test_list_reports_with_type_filter(
        self, report_service, mock_db, mock_report
    ):
        """List reports with type filter should filter results."""
        mock_reports_result = MagicMock()
        mock_reports_result.scalars.return_value.all.return_value = [mock_report]

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 1

        mock_db.execute.side_effect = [mock_count_result, mock_reports_result]

        reports, total = await report_service.list_reports(
            mock_db, mock_report.user_id, report_type=SchemaReportType.EXECUTIVE_SUMMARY
        )

        assert len(reports) == 1

    @pytest.mark.asyncio
    async def test_list_reports_with_status_filter(
        self, report_service, mock_db, mock_report
    ):
        """List reports with status filter should filter results."""
        mock_reports_result = MagicMock()
        mock_reports_result.scalars.return_value.all.return_value = [mock_report]

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 1

        mock_db.execute.side_effect = [mock_count_result, mock_reports_result]

        reports, total = await report_service.list_reports(
            mock_db, mock_report.user_id, status=SchemaReportStatus.PENDING
        )

        assert len(reports) == 1

    @pytest.mark.asyncio
    async def test_list_reports_with_search(self, report_service, mock_db, mock_report):
        """List reports with search should filter by title."""
        mock_reports_result = MagicMock()
        mock_reports_result.scalars.return_value.all.return_value = [mock_report]

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 1

        mock_db.execute.side_effect = [mock_count_result, mock_reports_result]

        reports, total = await report_service.list_reports(
            mock_db, mock_report.user_id, search="Test"
        )

        assert len(reports) == 1

    @pytest.mark.asyncio
    async def test_list_reports_with_pagination(
        self, report_service, mock_db, mock_report
    ):
        """List reports with pagination should apply offset and limit."""
        mock_reports_result = MagicMock()
        mock_reports_result.scalars.return_value.all.return_value = [mock_report]

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 10

        mock_db.execute.side_effect = [mock_count_result, mock_reports_result]

        reports, total = await report_service.list_reports(
            mock_db, mock_report.user_id, limit=10, offset=5
        )

        assert total == 10
        assert len(reports) == 1  # Only one in our mock


class TestReportServiceDeleteReport:
    """Tests for deleting reports."""

    @pytest.mark.asyncio
    async def test_delete_report_success(self, report_service, mock_db, mock_report):
        """Deleting report should delete it."""
        mock_db.get.return_value = mock_report

        await report_service.delete_report(mock_db, mock_report.id, mock_report.user_id)

        mock_db.delete.assert_called_once_with(mock_report)
        mock_db.flush.assert_called()

    @pytest.mark.asyncio
    async def test_delete_report_with_file(self, report_service, mock_db, mock_report):
        """Deleting report with file should attempt to delete the file."""
        mock_report.file_path = "/tmp/test_report.pdf"
        mock_db.get.return_value = mock_report

        with patch("pathlib.Path.unlink") as mock_unlink:
            await report_service.delete_report(
                mock_db, mock_report.id, mock_report.user_id
            )

            mock_unlink.assert_called_once()

    @pytest.mark.asyncio
    async def test_delete_report_not_found(self, report_service, mock_db):
        """Deleting non-existent report should raise ReportNotFoundError."""
        mock_db.get.return_value = None

        with pytest.raises(ReportNotFoundError):
            await report_service.delete_report(mock_db, uuid4(), uuid4())


class TestReportServiceUpdateStatus:
    """Tests for updating report status."""

    @pytest.mark.asyncio
    async def test_update_status_generating(self, report_service, mock_db, mock_report):
        """Update to generating status should work."""
        mock_db.get.return_value = mock_report

        result = await report_service.update_status(
            mock_db, mock_report.id, ReportStatus.GENERATING
        )

        assert result.status == ReportStatus.GENERATING.value
        mock_db.flush.assert_called()

    @pytest.mark.asyncio
    async def test_update_status_completed(self, report_service, mock_db, mock_report):
        """Update to completed status should set completed_at."""
        mock_db.get.return_value = mock_report

        result = await report_service.update_status(
            mock_db,
            mock_report.id,
            ReportStatus.COMPLETED,
            file_path="/tmp/report.pdf",
            file_size_bytes=12345,
        )

        assert result.status == ReportStatus.COMPLETED.value
        assert result.file_path == "/tmp/report.pdf"
        assert result.file_size_bytes == 12345
        assert result.completed_at is not None

    @pytest.mark.asyncio
    async def test_update_status_failed(self, report_service, mock_db, mock_report):
        """Update to failed status should set error message."""
        mock_db.get.return_value = mock_report

        result = await report_service.update_status(
            mock_db,
            mock_report.id,
            ReportStatus.FAILED,
            error_message="Generation failed",
        )

        assert result.status == ReportStatus.FAILED.value
        assert result.error_message == "Generation failed"
        assert result.completed_at is not None

    @pytest.mark.asyncio
    async def test_update_status_with_html_content(
        self, report_service, mock_db, mock_report
    ):
        """Update status with generated HTML content should save it."""
        mock_db.get.return_value = mock_report

        result = await report_service.update_status(
            mock_db,
            mock_report.id,
            ReportStatus.COMPLETED,
            generated_content="<html>...</html>",
        )

        assert result.generated_content == "<html>...</html>"

    @pytest.mark.asyncio
    async def test_update_status_not_found(self, report_service, mock_db):
        """Update status on non-existent report should raise ReportNotFoundError."""
        mock_db.get.return_value = None

        with pytest.raises(ReportNotFoundError):
            await report_service.update_status(
                mock_db, uuid4(), ReportStatus.GENERATING
            )


class TestReportServiceCreateShareLink:
    """Tests for creating share links."""

    @pytest.mark.asyncio
    async def test_create_share_link_success(
        self, report_service, mock_db, mock_report
    ):
        """Creating share link should return URL and token."""
        mock_db.get.return_value = mock_report

        request = ShareReportRequest(is_public=True)
        share_url, share_token, expires_at = await report_service.create_share_link(
            mock_db, mock_report.id, mock_report.user_id, request
        )

        assert share_token is not None
        assert "/reports/share/" in share_url
        assert mock_report.is_public is True
        mock_db.flush.assert_called()

    @pytest.mark.asyncio
    async def test_create_share_link_with_expiry(
        self, report_service, mock_db, mock_report
    ):
        """Creating share link with expiry should set expires_at."""
        mock_db.get.return_value = mock_report

        request = ShareReportRequest(is_public=True, expires_in_days=7)
        _, _, expires_at = await report_service.create_share_link(
            mock_db, mock_report.id, mock_report.user_id, request
        )

        assert expires_at is not None
        # Should be about 7 days from now
        expected = datetime.now(UTC) + timedelta(days=7)
        assert abs((expires_at - expected).total_seconds()) < 5

    @pytest.mark.asyncio
    async def test_create_share_link_reuse_token(
        self, report_service, mock_db, mock_report
    ):
        """Creating share link should reuse existing token."""
        existing_token = "existing_token_12345"
        mock_report.share_token = existing_token
        mock_db.get.return_value = mock_report

        request = ShareReportRequest(is_public=True)
        _, share_token, _ = await report_service.create_share_link(
            mock_db, mock_report.id, mock_report.user_id, request
        )

        assert share_token == existing_token


class TestReportServiceGetPublicReport:
    """Tests for getting public reports."""

    @pytest.mark.asyncio
    async def test_get_public_report_success(
        self, report_service, mock_db, mock_report
    ):
        """Get public report should return report and increment view count."""
        mock_report.is_public = True
        mock_report.share_token = "valid_token"
        mock_report.expires_at = None

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_report
        mock_db.execute.return_value = mock_result

        result = await report_service.get_public_report(mock_db, "valid_token")

        assert result == mock_report
        assert mock_report.view_count == 1

    @pytest.mark.asyncio
    async def test_get_public_report_not_found(self, report_service, mock_db):
        """Get non-existent public report should raise ReportNotFoundError."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        with pytest.raises(ReportNotFoundError, match="not found"):
            await report_service.get_public_report(mock_db, "invalid_token")

    @pytest.mark.asyncio
    async def test_get_public_report_expired(self, report_service, mock_db, mock_report):
        """Get expired public report should raise ReportNotFoundError."""
        mock_report.is_public = True
        mock_report.share_token = "valid_token"
        mock_report.expires_at = datetime.now(UTC) - timedelta(days=1)  # Expired

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_report
        mock_db.execute.return_value = mock_result

        with pytest.raises(ReportNotFoundError, match="expired"):
            await report_service.get_public_report(mock_db, "valid_token")


class TestReportServiceRevokeShareLink:
    """Tests for revoking share links."""

    @pytest.mark.asyncio
    async def test_revoke_share_link_success(
        self, report_service, mock_db, mock_report
    ):
        """Revoking share link should clear token and public status."""
        mock_report.share_token = "some_token"
        mock_report.is_public = True
        mock_report.expires_at = datetime.now(UTC)
        mock_db.get.return_value = mock_report

        await report_service.revoke_share_link(
            mock_db, mock_report.id, mock_report.user_id
        )

        assert mock_report.share_token is None
        assert mock_report.is_public is False
        assert mock_report.expires_at is None
        mock_db.flush.assert_called()


class TestReportServiceGetUserReportCount:
    """Tests for getting user report count."""

    @pytest.mark.asyncio
    async def test_get_user_report_count(self, report_service, mock_db):
        """Get user report count should return count."""
        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 5
        mock_db.execute.return_value = mock_count_result

        count = await report_service.get_user_report_count(mock_db, uuid4())

        assert count == 5

    @pytest.mark.asyncio
    async def test_get_user_report_count_none(self, report_service, mock_db):
        """Get user report count with no reports should return 0."""
        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = None
        mock_db.execute.return_value = mock_count_result

        count = await report_service.get_user_report_count(mock_db, uuid4())

        assert count == 0


class TestReportServiceSingleton:
    """Tests for service singleton pattern."""

    def test_get_report_service_returns_same_instance(self):
        """get_report_service should return the same instance."""
        # Clear the cache first
        get_report_service.cache_clear()

        service1 = get_report_service()
        service2 = get_report_service()

        assert service1 is service2

    def test_get_report_service_returns_report_service_instance(self):
        """get_report_service should return ReportService instance."""
        service = get_report_service()

        assert isinstance(service, ReportService)
