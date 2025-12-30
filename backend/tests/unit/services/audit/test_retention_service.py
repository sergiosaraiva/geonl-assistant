"""
Unit tests for Retention Service.

Tests:
- Retention policy CRUD
- Log cleanup functionality
- GDPR data subject requests
- GDPR right to be forgotten
"""
import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.audit import AuditLog, AuditRetentionPolicy
from app.schemas.audit import (
    GDPRDataExportRequest,
    RetentionPolicyCreate,
    RetentionPolicyUpdate,
)
from app.services.audit.retention_service import RetentionService


@pytest.fixture
def retention_service():
    """Create RetentionService instance."""
    return RetentionService()


@pytest.fixture
def mock_db():
    """Create mock database session."""
    db = AsyncMock()
    db.execute = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    return db


@pytest.fixture
def sample_retention_policy():
    """Create a sample retention policy."""
    policy = MagicMock(spec=AuditRetentionPolicy)
    policy.id = uuid.uuid4()
    policy.workspace_id = uuid.uuid4()
    policy.default_retention_days = 365
    policy.auth_retention_days = 365
    policy.query_retention_days = 90
    policy.export_retention_days = 365
    policy.soc2_compliance = False
    policy.gdpr_compliance = False
    policy.hipaa_compliance = False
    policy.created_at = datetime.now(UTC)
    policy.updated_at = datetime.now(UTC)
    return policy


class TestRetentionPolicyManagement:
    """Tests for retention policy management."""

    @pytest.mark.asyncio
    async def test_get_retention_policy_exists(self, retention_service, mock_db, sample_retention_policy):
        """Test getting existing retention policy."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_retention_policy
        mock_db.execute.return_value = mock_result

        policy = await retention_service.get_retention_policy(
            mock_db, sample_retention_policy.workspace_id
        )

        assert policy == sample_retention_policy

    @pytest.mark.asyncio
    async def test_get_retention_policy_not_exists(self, retention_service, mock_db):
        """Test getting non-existent retention policy."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        policy = await retention_service.get_retention_policy(mock_db, uuid.uuid4())

        assert policy is None

    @pytest.mark.asyncio
    async def test_create_retention_policy(self, retention_service, mock_db):
        """Test creating retention policy."""
        workspace_id = uuid.uuid4()

        # Mock no existing policy
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        policy_create = RetentionPolicyCreate(
            default_retention_days=180,
            soc2_compliance=True,
        )

        await retention_service.create_retention_policy(
            mock_db, workspace_id, policy_create
        )

        mock_db.add.assert_called_once()
        mock_db.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_retention_policy_duplicate(
        self, retention_service, mock_db, sample_retention_policy
    ):
        """Test creating duplicate retention policy raises error."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_retention_policy
        mock_db.execute.return_value = mock_result

        policy_create = RetentionPolicyCreate()

        with pytest.raises(ValueError, match="already exists"):
            await retention_service.create_retention_policy(
                mock_db, sample_retention_policy.workspace_id, policy_create
            )

    @pytest.mark.asyncio
    async def test_update_retention_policy(
        self, retention_service, mock_db, sample_retention_policy
    ):
        """Test updating retention policy."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_retention_policy
        mock_db.execute.return_value = mock_result

        policy_update = RetentionPolicyUpdate(
            default_retention_days=730,
            gdpr_compliance=True,
        )

        await retention_service.update_retention_policy(
            mock_db, sample_retention_policy.workspace_id, policy_update
        )

        assert sample_retention_policy.default_retention_days == 730
        assert sample_retention_policy.gdpr_compliance is True

    @pytest.mark.asyncio
    async def test_update_retention_policy_not_exists(self, retention_service, mock_db):
        """Test updating non-existent retention policy raises error."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        policy_update = RetentionPolicyUpdate(default_retention_days=730)

        with pytest.raises(ValueError, match="not found"):
            await retention_service.update_retention_policy(
                mock_db, uuid.uuid4(), policy_update
            )


class TestLogCleanup:
    """Tests for expired log cleanup."""

    @pytest.mark.asyncio
    async def test_cleanup_dry_run(self, retention_service, mock_db):
        """Test cleanup in dry run mode."""
        # Mock count of expired logs
        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 100
        mock_db.execute.return_value = mock_count_result

        result = await retention_service.cleanup_expired_logs(mock_db, dry_run=True)

        assert result["total_expired"] == 100
        assert result["deleted"] == 0
        assert result["dry_run"] is True

    @pytest.mark.asyncio
    async def test_cleanup_deletes_expired(self, retention_service, mock_db):
        """Test cleanup deletes expired logs."""
        # Mock count
        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 50

        # Mock batch of IDs to delete
        mock_batch_result = MagicMock()
        mock_batch_result.__iter__ = lambda self: iter([])

        mock_db.execute.side_effect = [
            mock_count_result,  # Count query
            mock_batch_result,  # No more to delete
        ]

        result = await retention_service.cleanup_expired_logs(mock_db, dry_run=False)

        assert result["dry_run"] is False

    @pytest.mark.asyncio
    async def test_cleanup_respects_batch_size(self, retention_service, mock_db):
        """Test cleanup respects batch size limit."""
        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 50000

        # Mock batch returns to simulate limited cleanup
        mock_batch_result = MagicMock()
        mock_batch_result.__iter__ = lambda self: iter([])

        mock_db.execute.side_effect = [
            mock_count_result,
            mock_batch_result,
        ]

        result = await retention_service.cleanup_expired_logs(
            mock_db, batch_size=1000, dry_run=False
        )

        assert result["total_expired"] == 50000


class TestGDPRDataSubjectRequest:
    """Tests for GDPR data subject access requests."""

    @pytest.mark.asyncio
    async def test_get_data_subject_data(self, retention_service, mock_db):
        """Test getting data for a data subject."""
        data_subject_id = uuid.uuid4()

        # Mock audit logs query
        mock_logs_result = MagicMock()
        mock_logs_result.scalars.return_value.all.return_value = []

        # Mock queries result
        mock_queries_result = MagicMock()
        mock_queries_result.scalars.return_value.all.return_value = []

        # Mock exports result
        mock_exports_result = MagicMock()
        mock_exports_result.scalars.return_value.all.return_value = []

        mock_db.execute.side_effect = [
            mock_logs_result,
            mock_queries_result,
            mock_exports_result,
        ]

        request = GDPRDataExportRequest(
            data_subject_id=data_subject_id,
            include_audit_logs=True,
            include_queries=True,
            include_exports=True,
        )

        result = await retention_service.get_data_subject_data(mock_db, request)

        assert result["data_subject_id"] == str(data_subject_id)
        assert "data" in result
        assert "audit_logs" in result["data"]
        assert "query_history" in result["data"]
        assert "exports" in result["data"]

    @pytest.mark.asyncio
    async def test_get_data_subject_data_partial(self, retention_service, mock_db):
        """Test getting partial data for a data subject."""
        data_subject_id = uuid.uuid4()

        # Mock audit logs query only
        mock_logs_result = MagicMock()
        mock_logs_result.scalars.return_value.all.return_value = []
        mock_db.execute.return_value = mock_logs_result

        request = GDPRDataExportRequest(
            data_subject_id=data_subject_id,
            include_audit_logs=True,
            include_queries=False,
            include_exports=False,
        )

        result = await retention_service.get_data_subject_data(mock_db, request)

        assert "audit_logs" in result["data"]
        assert "query_history" not in result["data"]
        assert "exports" not in result["data"]


class TestGDPRRightToBeForgotten:
    """Tests for GDPR right to be forgotten."""

    @pytest.mark.asyncio
    async def test_anonymize_data_subject(self, retention_service, mock_db):
        """Test anonymizing data subject data."""
        data_subject_id = uuid.uuid4()

        # Mock audit logs
        mock_log = MagicMock(spec=AuditLog)
        mock_log.user_id = data_subject_id
        mock_log.ip_address = "192.168.1.1"
        mock_log.user_agent = "Mozilla/5.0"
        mock_log.data_subject_id = data_subject_id
        mock_log.details = {"email": "user@example.com"}

        mock_logs_result = MagicMock()
        mock_logs_result.scalars.return_value.all.return_value = [mock_log]

        # Mock delete operations
        mock_delete_result = MagicMock()
        mock_delete_result.rowcount = 5

        mock_db.execute.side_effect = [
            mock_logs_result,  # Audit logs query
            mock_delete_result,  # Queries delete
            mock_delete_result,  # Exports delete
        ]

        result = await retention_service.anonymize_data_subject(
            mock_db,
            data_subject_id=data_subject_id,
            anonymize_audit_logs=True,
            delete_queries=True,
            delete_exports=True,
        )

        assert result.data_subject_id == data_subject_id
        assert result.audit_logs_anonymized == 1
        assert result.queries_deleted == 5
        assert result.exports_deleted == 5

        # Check that log was anonymized
        assert mock_log.user_id is None
        assert mock_log.ip_address is None
        assert mock_log.user_agent is None
        assert mock_log.data_subject_id is None

    @pytest.mark.asyncio
    async def test_anonymize_without_audit_logs(self, retention_service, mock_db):
        """Test anonymizing without modifying audit logs."""
        data_subject_id = uuid.uuid4()

        # Mock delete operations
        mock_delete_result = MagicMock()
        mock_delete_result.rowcount = 10

        mock_db.execute.side_effect = [
            mock_delete_result,  # Queries delete
            mock_delete_result,  # Exports delete
        ]

        result = await retention_service.anonymize_data_subject(
            mock_db,
            data_subject_id=data_subject_id,
            anonymize_audit_logs=False,
            delete_queries=True,
            delete_exports=True,
        )

        assert result.audit_logs_anonymized == 0
        assert result.queries_deleted == 10
        assert result.exports_deleted == 10


class TestRetentionStats:
    """Tests for retention statistics."""

    @pytest.mark.asyncio
    async def test_get_retention_stats(
        self, retention_service, mock_db, sample_retention_policy
    ):
        """Test getting retention statistics."""
        workspace_id = uuid.uuid4()

        # Mock total count
        mock_total_result = MagicMock()
        mock_total_result.scalar.return_value = 1000

        # Mock expiring count
        mock_expiring_result = MagicMock()
        mock_expiring_result.scalar.return_value = 50

        # Mock policy
        mock_policy_result = MagicMock()
        mock_policy_result.scalar_one_or_none.return_value = sample_retention_policy

        mock_db.execute.side_effect = [
            mock_total_result,
            mock_expiring_result,
            mock_policy_result,
        ]

        stats = await retention_service.get_retention_stats(mock_db, workspace_id)

        assert stats["total_logs"] == 1000
        assert stats["expiring_soon_30d"] == 50
        assert "estimated_storage_mb" in stats
        assert "policy" in stats
