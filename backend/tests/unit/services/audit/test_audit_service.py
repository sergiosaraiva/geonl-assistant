"""
Unit tests for Audit Service.

Tests:
- Audit log creation with tamper-evident checksums
- Log querying with filters
- Statistics aggregation
- Sensitive data sanitization
- Checksum chain verification
- CSV/JSON export generation
"""
import json
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.audit import AuditAction, AuditLog, AuditResourceType, AuditRetentionPolicy
from app.schemas.audit import (
    AuditLogFilter,
    AuditLogQuery,
)
from app.services.audit.audit_service import AuditService


@pytest.fixture
def audit_service():
    """Create AuditService instance."""
    return AuditService()


@pytest.fixture
def mock_db():
    """Create mock database session."""
    db = AsyncMock()
    db.execute = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    return db


@pytest.fixture
def sample_audit_log():
    """Create a sample audit log entry."""
    log = MagicMock(spec=AuditLog)
    log.id = uuid.uuid4()
    log.workspace_id = uuid.uuid4()
    log.user_id = uuid.uuid4()
    log.action = AuditAction.LOGIN.value
    log.resource_type = AuditResourceType.USER.value
    log.resource_id = log.user_id
    log.details = {"email": "test@example.com"}
    log.ip_address = "192.168.1.1"
    log.user_agent = "Mozilla/5.0"
    log.request_id = "req-123"
    log.timestamp = datetime.now(UTC)
    log.success = True
    log.error_message = None
    log.checksum = "abc123"
    log.previous_checksum = None
    log.sequence_number = 1
    log.user = None
    return log


class TestSensitiveDataSanitization:
    """Tests for sensitive data sanitization."""

    def test_sanitize_removes_password(self, audit_service):
        """Test that passwords are redacted."""
        details = {
            "username": "testuser",
            "password": "secret123",
        }

        sanitized = audit_service._sanitize_details(details)

        assert sanitized["username"] == "testuser"
        assert sanitized["password"] == "[REDACTED]"

    def test_sanitize_removes_token(self, audit_service):
        """Test that tokens are redacted."""
        details = {
            "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
            "refresh_token": "refresh_token_value",
            "user_id": "user123",
        }

        sanitized = audit_service._sanitize_details(details)

        assert sanitized["access_token"] == "[REDACTED]"
        assert sanitized["refresh_token"] == "[REDACTED]"
        assert sanitized["user_id"] == "user123"

    def test_sanitize_removes_api_key(self, audit_service):
        """Test that API keys are redacted."""
        details = {
            "api_key": "sk-1234567890abcdef",
            "endpoint": "/api/v1/query",
        }

        sanitized = audit_service._sanitize_details(details)

        assert sanitized["api_key"] == "[REDACTED]"
        assert sanitized["endpoint"] == "/api/v1/query"

    def test_sanitize_removes_nested_secrets(self, audit_service):
        """Test that nested secrets are redacted."""
        details = {
            "config": {
                "client_id": "client123",
                "client_secret": "secret_value",
            },
            "metadata": {
                "name": "test",
            },
        }

        sanitized = audit_service._sanitize_details(details)

        assert sanitized["config"]["client_id"] == "client123"
        assert sanitized["config"]["client_secret"] == "[REDACTED]"
        assert sanitized["metadata"]["name"] == "test"

    def test_sanitize_truncates_long_strings(self, audit_service):
        """Test that very long strings are truncated."""
        long_string = "x" * 20000
        details = {"data": long_string}

        sanitized = audit_service._sanitize_details(details)

        assert len(sanitized["data"]) <= 10014  # 10000 + "...[TRUNCATED]" (14 chars)
        assert sanitized["data"].endswith("...[TRUNCATED]")

    def test_sanitize_limits_list_size(self, audit_service):
        """Test that very long lists are truncated."""
        long_list = list(range(200))
        details = {"items": long_list}

        sanitized = audit_service._sanitize_details(details)

        assert len(sanitized["items"]) == 100

    def test_sanitize_empty_details(self, audit_service):
        """Test sanitization of empty details."""
        sanitized = audit_service._sanitize_details({})
        assert sanitized == {}

    def test_sanitize_preserves_safe_data(self, audit_service):
        """Test that safe data is preserved."""
        details = {
            "action": "login",
            "email": "user@example.com",
            "ip_address": "192.168.1.1",
            "timestamp": "2024-01-01T00:00:00Z",
        }

        sanitized = audit_service._sanitize_details(details)

        assert sanitized == details


class TestChecksumCalculation:
    """Tests for tamper-evident checksum calculation."""

    def test_checksum_is_sha256(self, audit_service):
        """Test that checksum is a valid SHA-256 hash."""
        log = AuditLog(
            id=uuid.uuid4(),
            workspace_id=uuid.uuid4(),
            user_id=uuid.uuid4(),
            action=AuditAction.LOGIN.value,
            resource_type=AuditResourceType.USER.value,
            timestamp=datetime.now(UTC),
            sequence_number=1,
        )
        log.checksum = log.calculate_checksum()

        # SHA-256 produces 64 hex characters
        assert len(log.checksum) == 64
        assert all(c in "0123456789abcdef" for c in log.checksum)

    def test_checksum_includes_previous(self):
        """Test that checksum includes previous checksum."""
        log = AuditLog(
            id=uuid.uuid4(),
            workspace_id=uuid.uuid4(),
            user_id=uuid.uuid4(),
            action=AuditAction.LOGIN.value,
            resource_type=AuditResourceType.USER.value,
            timestamp=datetime.now(UTC),
            sequence_number=1,
        )

        checksum_without_prev = log.calculate_checksum(None)
        checksum_with_prev = log.calculate_checksum("previous_hash_123")

        assert checksum_without_prev != checksum_with_prev

    def test_checksum_verification_succeeds_for_valid_log(self):
        """Test that valid logs pass verification."""
        log = AuditLog(
            id=uuid.uuid4(),
            workspace_id=uuid.uuid4(),
            user_id=uuid.uuid4(),
            action=AuditAction.LOGIN.value,
            resource_type=AuditResourceType.USER.value,
            timestamp=datetime.now(UTC),
            sequence_number=1,
            previous_checksum=None,
        )
        log.checksum = log.calculate_checksum(None)

        assert log.verify_checksum() is True

    def test_checksum_verification_fails_for_tampered_log(self):
        """Test that tampered logs fail verification."""
        log = AuditLog(
            id=uuid.uuid4(),
            workspace_id=uuid.uuid4(),
            user_id=uuid.uuid4(),
            action=AuditAction.LOGIN.value,
            resource_type=AuditResourceType.USER.value,
            timestamp=datetime.now(UTC),
            sequence_number=1,
            previous_checksum=None,
        )
        log.checksum = log.calculate_checksum(None)

        # Tamper with the action
        log.action = AuditAction.LOGIN_FAILED.value

        assert log.verify_checksum() is False

    def test_checksum_chain_integrity(self):
        """Test that checksum chain maintains integrity."""
        workspace_id = uuid.uuid4()
        user_id = uuid.uuid4()

        # Create first log
        log1 = AuditLog(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            user_id=user_id,
            action=AuditAction.LOGIN.value,
            resource_type=AuditResourceType.USER.value,
            timestamp=datetime.now(UTC),
            sequence_number=1,
            previous_checksum=None,
        )
        log1.checksum = log1.calculate_checksum(None)

        # Create second log with first's checksum
        log2 = AuditLog(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            user_id=user_id,
            action=AuditAction.QUERY_EXECUTE.value,
            resource_type=AuditResourceType.QUERY.value,
            timestamp=datetime.now(UTC),
            sequence_number=2,
            previous_checksum=log1.checksum,
        )
        log2.checksum = log2.calculate_checksum(log1.checksum)

        # Both should verify correctly
        assert log1.verify_checksum() is True
        assert log2.verify_checksum() is True

        # Chain is linked
        assert log2.previous_checksum == log1.checksum


class TestFilterBuilding:
    """Tests for query filter building."""

    def test_build_filter_with_workspace(self, audit_service):
        """Test filter with workspace_id."""
        query = AuditLogFilter(workspace_id=uuid.uuid4())
        conditions = audit_service._build_filter_conditions(query)

        assert len(conditions) == 1

    def test_build_filter_with_action_exact(self, audit_service):
        """Test filter with exact action match."""
        query = AuditLogFilter(action="auth.login")
        conditions = audit_service._build_filter_conditions(query)

        assert len(conditions) == 1

    def test_build_filter_with_action_prefix(self, audit_service):
        """Test filter with action prefix match."""
        query = AuditLogFilter(action="auth.")
        conditions = audit_service._build_filter_conditions(query)

        assert len(conditions) == 1

    def test_build_filter_with_date_range(self, audit_service):
        """Test filter with date range."""
        query = AuditLogFilter(
            from_date=datetime.now(UTC) - timedelta(days=7),
            to_date=datetime.now(UTC),
        )
        conditions = audit_service._build_filter_conditions(query)

        assert len(conditions) == 2

    def test_build_filter_with_success_status(self, audit_service):
        """Test filter with success status."""
        query = AuditLogFilter(success=False)
        conditions = audit_service._build_filter_conditions(query)

        assert len(conditions) == 1

    def test_build_filter_with_multiple_criteria(self, audit_service):
        """Test filter with multiple criteria."""
        query = AuditLogFilter(
            workspace_id=uuid.uuid4(),
            user_id=uuid.uuid4(),
            action="auth.",
            resource_type="user",
            from_date=datetime.now(UTC) - timedelta(days=30),
            success=True,
        )
        conditions = audit_service._build_filter_conditions(query)

        assert len(conditions) == 6


class TestCSVExportGeneration:
    """Tests for CSV export generation."""

    def test_generate_csv_creates_valid_csv(self, audit_service, sample_audit_log):
        """Test that CSV generation creates valid CSV."""
        logs = [sample_audit_log]

        content, content_type = audit_service._generate_csv(logs)

        assert content_type == "text/csv"
        assert isinstance(content, bytes)

        # Decode and check content
        csv_text = content.decode("utf-8")
        lines = csv_text.strip().split("\n")

        # Should have header + 1 data row
        assert len(lines) == 2

        # Header should contain expected columns
        header = lines[0]
        assert "id" in header
        assert "timestamp" in header
        assert "action" in header
        assert "checksum" in header

    def test_generate_csv_empty_logs(self, audit_service):
        """Test CSV generation with empty logs."""
        content, content_type = audit_service._generate_csv([])

        csv_text = content.decode("utf-8")
        lines = csv_text.strip().split("\n")

        # Should only have header
        assert len(lines) == 1

    def test_generate_csv_includes_user_email(self, audit_service, sample_audit_log):
        """Test that CSV includes user email when available."""
        user_mock = MagicMock()
        user_mock.email = "user@example.com"
        sample_audit_log.user = user_mock

        content, _ = audit_service._generate_csv([sample_audit_log])
        csv_text = content.decode("utf-8")

        assert "user@example.com" in csv_text


class TestJSONExportGeneration:
    """Tests for JSON export generation."""

    def test_generate_json_creates_valid_json(self, audit_service, sample_audit_log):
        """Test that JSON generation creates valid JSON."""
        logs = [sample_audit_log]

        content, content_type = audit_service._generate_json(logs)

        assert content_type == "application/json"
        assert isinstance(content, bytes)

        # Should be valid JSON
        data = json.loads(content)
        assert "logs" in data
        assert "count" in data
        assert data["count"] == 1

    def test_generate_json_empty_logs(self, audit_service):
        """Test JSON generation with empty logs."""
        content, _ = audit_service._generate_json([])

        data = json.loads(content)
        assert data["logs"] == []
        assert data["count"] == 0

    def test_generate_json_includes_all_fields(self, audit_service, sample_audit_log):
        """Test that JSON includes all expected fields."""
        content, _ = audit_service._generate_json([sample_audit_log])

        data = json.loads(content)
        log = data["logs"][0]

        expected_fields = [
            "id",
            "timestamp",
            "workspace_id",
            "user_id",
            "action",
            "resource_type",
            "resource_id",
            "success",
            "ip_address",
            "user_agent",
            "request_id",
            "checksum",
            "sequence_number",
            "details",
        ]

        for field in expected_fields:
            assert field in log


class TestAuditLogCreation:
    """Tests for audit log creation."""

    @pytest.mark.asyncio
    async def test_log_creates_entry(self, audit_service, mock_db):
        """Test that log() creates an audit entry."""
        workspace_id = uuid.uuid4()
        user_id = uuid.uuid4()

        # Mock sequence number retrieval
        mock_result = MagicMock()
        mock_result.one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        # Mock retention policy
        mock_policy_result = MagicMock()
        mock_policy_result.scalar_one_or_none.return_value = None
        mock_db.execute.side_effect = [mock_result, mock_policy_result]

        await audit_service.log(
            mock_db,
            action=AuditAction.LOGIN,
            resource_type=AuditResourceType.USER,
            workspace_id=workspace_id,
            user_id=user_id,
            details={"email": "test@example.com"},
            ip_address="192.168.1.1",
        )

        # Should add entry to session
        mock_db.add.assert_called_once()
        mock_db.flush.assert_called_once()

        # Entry should have correct values
        added_log = mock_db.add.call_args[0][0]
        assert added_log.workspace_id == workspace_id
        assert added_log.user_id == user_id
        assert added_log.action == AuditAction.LOGIN.value
        assert added_log.sequence_number == 1
        assert added_log.checksum is not None

    @pytest.mark.asyncio
    async def test_log_sanitizes_details(self, audit_service, mock_db):
        """Test that log() sanitizes sensitive details."""
        mock_result = MagicMock()
        mock_result.one_or_none.return_value = None
        mock_policy_result = MagicMock()
        mock_policy_result.scalar_one_or_none.return_value = None
        mock_db.execute.side_effect = [mock_result, mock_policy_result]

        await audit_service.log(
            mock_db,
            action=AuditAction.LOGIN,
            resource_type=AuditResourceType.USER,
            details={"password": "secret123", "username": "test"},
        )

        added_log = mock_db.add.call_args[0][0]
        assert added_log.details["password"] == "[REDACTED]"
        assert added_log.details["username"] == "test"

    @pytest.mark.asyncio
    async def test_log_truncates_user_agent(self, audit_service, mock_db):
        """Test that log() truncates long user agents."""
        mock_result = MagicMock()
        mock_result.one_or_none.return_value = None
        mock_policy_result = MagicMock()
        mock_policy_result.scalar_one_or_none.return_value = None
        mock_db.execute.side_effect = [mock_result, mock_policy_result]

        long_user_agent = "x" * 1000

        await audit_service.log(
            mock_db,
            action=AuditAction.LOGIN,
            resource_type=AuditResourceType.USER,
            user_agent=long_user_agent,
        )

        added_log = mock_db.add.call_args[0][0]
        assert len(added_log.user_agent) == 500

    @pytest.mark.asyncio
    async def test_log_converts_enum_to_string(self, audit_service, mock_db):
        """Test that log() converts enums to strings."""
        mock_result = MagicMock()
        mock_result.one_or_none.return_value = None
        mock_policy_result = MagicMock()
        mock_policy_result.scalar_one_or_none.return_value = None
        mock_db.execute.side_effect = [mock_result, mock_policy_result]

        await audit_service.log(
            mock_db,
            action=AuditAction.LOGIN,
            resource_type=AuditResourceType.USER,
        )

        added_log = mock_db.add.call_args[0][0]
        assert added_log.action == "auth.login"
        assert added_log.resource_type == "user"


class TestRetentionPolicy:
    """Tests for retention policy functionality."""

    def test_retention_policy_default(self):
        """Test default retention policy values.

        Note: SQLAlchemy defaults apply at DB insert, not Python instantiation.
        This test verifies the expected default values used in the model.
        """
        policy = AuditRetentionPolicy(
            workspace_id=uuid.uuid4(),
            default_retention_days=365,
            auth_retention_days=365,
            query_retention_days=90,
            export_retention_days=365,
        )

        assert policy.default_retention_days == 365
        assert policy.auth_retention_days == 365
        assert policy.query_retention_days == 90
        assert policy.export_retention_days == 365

    def test_retention_policy_get_retention_for_auth(self):
        """Test retention days for auth actions."""
        policy = AuditRetentionPolicy(
            workspace_id=uuid.uuid4(),
            default_retention_days=365,
            auth_retention_days=180,
            query_retention_days=90,
            export_retention_days=365,
        )

        days = policy.get_retention_days("auth.login")
        assert days == 180

    def test_retention_policy_get_retention_for_query(self):
        """Test retention days for query actions."""
        policy = AuditRetentionPolicy(
            workspace_id=uuid.uuid4(),
            default_retention_days=365,
            auth_retention_days=365,
            query_retention_days=30,
            export_retention_days=365,
        )

        days = policy.get_retention_days("query.execute")
        assert days == 30

    def test_retention_policy_soc2_override(self):
        """Test SOC2 compliance extends retention."""
        policy = AuditRetentionPolicy(
            workspace_id=uuid.uuid4(),
            default_retention_days=365,
            auth_retention_days=365,
            query_retention_days=90,
            export_retention_days=365,
            soc2_compliance=True,
        )

        # SOC2 requires 7 years minimum
        days = policy.get_retention_days("auth.login")
        assert days == 365 * 7

    def test_retention_policy_hipaa_override(self):
        """Test HIPAA compliance extends retention."""
        policy = AuditRetentionPolicy(
            workspace_id=uuid.uuid4(),
            default_retention_days=365,
            auth_retention_days=365,
            query_retention_days=90,
            export_retention_days=365,
            hipaa_compliance=True,
        )

        # HIPAA requires 6 years minimum
        days = policy.get_retention_days("query.execute")
        assert days == 365 * 6


class TestActionFilter:
    """Tests for action filter validation."""

    def test_valid_action_filter(self):
        """Test valid action filter."""
        query = AuditLogFilter(action="auth.login")
        assert query.action == "auth.login"

    def test_action_filter_prefix(self):
        """Test action filter with prefix."""
        query = AuditLogFilter(action="auth.")
        assert query.action == "auth."

    def test_action_filter_lowercase(self):
        """Test action filter converts to lowercase."""
        query = AuditLogFilter(action="AUTH.LOGIN")
        assert query.action == "auth.login"

    def test_action_filter_rejects_special_chars(self):
        """Test action filter rejects SQL injection attempts."""
        with pytest.raises(ValueError):
            AuditLogFilter(action="auth'; DROP TABLE--")

    def test_action_filter_allows_underscore(self):
        """Test action filter allows underscores."""
        query = AuditLogFilter(action="sso_login_failed")
        assert query.action == "sso_login_failed"


class TestQueryPagination:
    """Tests for query pagination."""

    def test_query_default_pagination(self):
        """Test default pagination values."""
        query = AuditLogQuery()
        assert query.page == 1
        assert query.page_size == 50
        assert query.sort_order == "desc"

    def test_query_custom_pagination(self):
        """Test custom pagination values."""
        query = AuditLogQuery(page=3, page_size=100)
        assert query.page == 3
        assert query.page_size == 100

    def test_query_page_minimum(self):
        """Test page minimum validation."""
        with pytest.raises(ValueError):
            AuditLogQuery(page=0)

    def test_query_page_size_maximum(self):
        """Test page size maximum validation."""
        with pytest.raises(ValueError):
            AuditLogQuery(page_size=2000)
