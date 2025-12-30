"""
Comprehensive integration tests for Audit API endpoints.

Tests all endpoints including:
- Query audit logs (authenticated, admin only)
- Export audit logs (authenticated, admin only)
- Get audit statistics (authenticated, admin only)
- Retention policy management (authenticated, admin only)
- GDPR data export and deletion (authenticated, admin only)
- Integrity verification (authenticated, admin only)

Covers:
- Success cases
- Authentication requirements
- Authorization requirements
- Error handling
- Query parameters and filtering
"""
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.main import app
from app.models.collaboration import WorkspaceRole


@pytest.fixture
def client():
    """Create a test client."""
    return TestClient(app)


@pytest.fixture
def mock_user():
    """Create a mock regular user (JWT authenticated)."""
    user = MagicMock()
    user.id = uuid4()
    user.email = "test@example.com"
    user.username = "testuser"
    user.is_active = True
    user.is_superuser = False
    user.created_at = datetime.now(UTC)
    if hasattr(user, "_api_key"):
        delattr(user, "_api_key")
    return user


@pytest.fixture
def mock_admin_user():
    """Create a mock admin/superuser (JWT authenticated)."""
    user = MagicMock()
    user.id = uuid4()
    user.email = "admin@example.com"
    user.username = "adminuser"
    user.is_active = True
    user.is_superuser = True
    user.created_at = datetime.now(UTC)
    if hasattr(user, "_api_key"):
        delattr(user, "_api_key")
    return user


@pytest.fixture
def mock_workspace_member():
    """Create a mock workspace member with admin role."""
    member = MagicMock()
    member.id = uuid4()
    member.workspace_id = uuid4()
    member.user_id = uuid4()
    member.role = WorkspaceRole.ADMIN.value
    return member


@pytest.fixture
def mock_audit_log():
    """Create a mock audit log entry."""
    log = MagicMock()
    log.id = uuid4()
    log.workspace_id = uuid4()
    log.user_id = uuid4()
    log.action = "auth.login"
    log.resource_type = "user"
    log.resource_id = None
    log.details = {"ip_address": "192.168.1.1"}
    log.ip_address = "192.168.1.1"
    log.user_agent = "Mozilla/5.0"
    log.request_id = "req-123"
    log.timestamp = datetime.now(UTC)
    log.success = True
    log.error_message = None
    log.checksum = "abc123"
    log.sequence_number = 1
    log.user = None  # No related user loaded
    return log


@pytest.fixture
def mock_retention_policy():
    """Create a mock retention policy."""
    policy = MagicMock()
    policy.id = uuid4()
    policy.workspace_id = uuid4()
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


# =============================================================================
# Authentication Tests
# =============================================================================


class TestAuditAuthenticationRequirements:
    """Tests for authentication requirements on audit endpoints."""

    def test_query_logs_requires_auth(self, client):
        """Query logs endpoint should require authentication."""
        workspace_id = uuid4()
        response = client.get(
            "/api/v1/audit/logs", params={"workspace_id": str(workspace_id)}
        )
        assert response.status_code == 401

    def test_export_logs_requires_auth(self, client):
        """Export logs endpoint should require authentication."""
        workspace_id = uuid4()
        response = client.post(
            "/api/v1/audit/logs/export",
            params={"workspace_id": str(workspace_id)},
            json={"format": "csv"},
        )
        assert response.status_code == 401

    def test_stats_requires_auth(self, client):
        """Stats endpoint should require authentication."""
        workspace_id = uuid4()
        response = client.get(
            "/api/v1/audit/stats", params={"workspace_id": str(workspace_id)}
        )
        assert response.status_code == 401

    def test_retention_policy_requires_auth(self, client):
        """Retention policy endpoint should require authentication."""
        workspace_id = uuid4()
        response = client.get(
            "/api/v1/audit/retention", params={"workspace_id": str(workspace_id)}
        )
        assert response.status_code == 401

    def test_user_activity_requires_auth(self, client):
        """User activity endpoint should require authentication."""
        workspace_id = uuid4()
        response = client.get(
            "/api/v1/audit/user-activity", params={"workspace_id": str(workspace_id)}
        )
        assert response.status_code == 401


# =============================================================================
# Query Audit Logs Tests
# =============================================================================


class TestQueryAuditLogsEndpoint:
    """Tests for GET /api/v1/audit/logs."""

    def test_query_logs_success(
        self, client, mock_admin_user, mock_workspace_member, mock_audit_log
    ):
        """Admin should successfully query audit logs."""
        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_audit_service") as mock_service,
        ):
            audit_service = MagicMock()
            mock_service.return_value = audit_service

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            mock_audit_log.workspace_id = workspace_id
            audit_service.query = AsyncMock(return_value=([mock_audit_log], 1))

            response = client.get(
                "/api/v1/audit/logs",
                params={"workspace_id": str(workspace_id)},
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200
            data = response.json()
            assert "logs" in data
            assert "total" in data
            assert "page" in data
            assert "page_size" in data
            assert "has_more" in data

    def test_query_logs_with_filters(
        self, client, mock_admin_user, mock_workspace_member, mock_audit_log
    ):
        """Should apply action and date filters."""
        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_audit_service") as mock_service,
        ):
            audit_service = MagicMock()
            mock_service.return_value = audit_service

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            mock_audit_log.workspace_id = workspace_id
            audit_service.query = AsyncMock(return_value=([mock_audit_log], 1))

            response = client.get(
                "/api/v1/audit/logs",
                params={
                    "workspace_id": str(workspace_id),
                    "action": "auth.login",
                    "success": True,
                    "page": 1,
                    "page_size": 20,
                },
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200

    def test_query_logs_pagination(
        self, client, mock_admin_user, mock_workspace_member, mock_audit_log
    ):
        """Should support pagination parameters."""
        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_audit_service") as mock_service,
        ):
            audit_service = MagicMock()
            mock_service.return_value = audit_service

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            audit_service.query = AsyncMock(return_value=([], 100))

            response = client.get(
                "/api/v1/audit/logs",
                params={
                    "workspace_id": str(workspace_id),
                    "page": 2,
                    "page_size": 25,
                },
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["page"] == 2
            assert data["page_size"] == 25

    def test_query_logs_empty_results(
        self, client, mock_admin_user, mock_workspace_member
    ):
        """Should handle empty results gracefully."""
        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_audit_service") as mock_service,
        ):
            audit_service = MagicMock()
            mock_service.return_value = audit_service

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            audit_service.query = AsyncMock(return_value=([], 0))

            response = client.get(
                "/api/v1/audit/logs",
                params={"workspace_id": str(workspace_id)},
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["logs"] == []
            assert data["total"] == 0


# =============================================================================
# Export Audit Logs Tests
# =============================================================================


class TestExportAuditLogsEndpoint:
    """Tests for POST /api/v1/audit/logs/export."""

    def test_export_csv_success(
        self, client, mock_admin_user, mock_workspace_member
    ):
        """Admin should successfully export logs as CSV."""
        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_audit_service") as mock_service,
        ):
            audit_service = MagicMock()
            mock_service.return_value = audit_service

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            # Mock export record
            mock_export = MagicMock()
            mock_export.id = uuid4()
            mock_export.workspace_id = workspace_id
            mock_export.format = "csv"
            mock_export.filters = {}
            mock_export.row_count = 100
            mock_export.file_size_bytes = 5000
            mock_export.file_hash = "sha256:abc123"
            mock_export.data_subject_request = False
            mock_export.created_at = datetime.now(UTC)

            audit_service.export_logs = AsyncMock(
                return_value=("csv,content,here", "text/csv", mock_export)
            )

            response = client.post(
                "/api/v1/audit/logs/export",
                params={"workspace_id": str(workspace_id)},
                json={"format": "csv", "filters": {}},
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200
            assert "text/csv" in response.headers["content-type"]

    def test_export_json_success(
        self, client, mock_admin_user, mock_workspace_member
    ):
        """Admin should successfully export logs as JSON."""
        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_audit_service") as mock_service,
        ):
            audit_service = MagicMock()
            mock_service.return_value = audit_service

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            mock_export = MagicMock()
            mock_export.id = uuid4()
            mock_export.workspace_id = workspace_id
            mock_export.format = "json"
            mock_export.filters = {}
            mock_export.row_count = 100
            mock_export.file_size_bytes = 5000
            mock_export.file_hash = "sha256:abc123"
            mock_export.data_subject_request = False
            mock_export.created_at = datetime.now(UTC)

            audit_service.export_logs = AsyncMock(
                return_value=('{"logs": []}', "application/json", mock_export)
            )

            response = client.post(
                "/api/v1/audit/logs/export",
                params={"workspace_id": str(workspace_id)},
                json={"format": "json", "filters": {}},
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200
            assert "application/json" in response.headers["content-type"]


# =============================================================================
# Audit Statistics Tests
# =============================================================================


class TestAuditStatsEndpoint:
    """Tests for GET /api/v1/audit/stats."""

    def test_get_stats_success(
        self, client, mock_admin_user, mock_workspace_member
    ):
        """Admin should successfully get audit statistics."""
        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_audit_service") as mock_service,
        ):
            audit_service = MagicMock()
            mock_service.return_value = audit_service

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            mock_stats = MagicMock()
            mock_stats.workspace_id = workspace_id
            mock_stats.from_date = datetime.now(UTC) - timedelta(days=30)
            mock_stats.to_date = datetime.now(UTC)
            mock_stats.total_events = 1000
            mock_stats.success_count = 950
            mock_stats.failure_count = 50
            mock_stats.unique_users = 25
            mock_stats.unique_ips = 30
            mock_stats.actions_by_category = {"auth": 500, "query": 400}
            mock_stats.top_actions = []
            mock_stats.events_by_day = []
            mock_stats.failed_logins = 10
            mock_stats.unique_login_ips = 20

            audit_service.get_statistics = AsyncMock(return_value=mock_stats)

            response = client.get(
                "/api/v1/audit/stats",
                params={"workspace_id": str(workspace_id)},
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200
            data = response.json()
            assert "total_events" in data
            assert "success_count" in data
            assert "failure_count" in data

    def test_get_stats_with_date_range(
        self, client, mock_admin_user, mock_workspace_member
    ):
        """Should support date range filtering."""
        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id
        from_date = (datetime.now(UTC) - timedelta(days=7)).isoformat()
        to_date = datetime.now(UTC).isoformat()

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_audit_service") as mock_service,
        ):
            audit_service = MagicMock()
            mock_service.return_value = audit_service

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            mock_stats = MagicMock()
            mock_stats.workspace_id = workspace_id
            mock_stats.from_date = datetime.now(UTC) - timedelta(days=7)
            mock_stats.to_date = datetime.now(UTC)
            mock_stats.total_events = 500
            mock_stats.success_count = 480
            mock_stats.failure_count = 20
            mock_stats.unique_users = 15
            mock_stats.unique_ips = 20
            mock_stats.actions_by_category = {}
            mock_stats.top_actions = []
            mock_stats.events_by_day = []
            mock_stats.failed_logins = 5
            mock_stats.unique_login_ips = 10

            audit_service.get_statistics = AsyncMock(return_value=mock_stats)

            response = client.get(
                "/api/v1/audit/stats",
                params={
                    "workspace_id": str(workspace_id),
                    "from_date": from_date,
                    "to_date": to_date,
                },
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200


# =============================================================================
# Retention Policy Tests
# =============================================================================


class TestRetentionPolicyEndpoints:
    """Tests for retention policy management endpoints."""

    def test_get_retention_policy_success(
        self, client, mock_admin_user, mock_workspace_member, mock_retention_policy
    ):
        """Admin should successfully get retention policy."""
        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_retention_service") as mock_service,
        ):
            retention_service = MagicMock()
            mock_service.return_value = retention_service

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            mock_retention_policy.workspace_id = workspace_id
            retention_service.get_retention_policy = AsyncMock(
                return_value=mock_retention_policy
            )

            response = client.get(
                "/api/v1/audit/retention",
                params={"workspace_id": str(workspace_id)},
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200
            data = response.json()
            assert "default_retention_days" in data

    def test_get_retention_policy_not_found(
        self, client, mock_admin_user, mock_workspace_member
    ):
        """Should return 200 with null when policy doesn't exist."""
        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_retention_service") as mock_service,
        ):
            retention_service = MagicMock()
            mock_service.return_value = retention_service

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            retention_service.get_retention_policy = AsyncMock(return_value=None)

            response = client.get(
                "/api/v1/audit/retention",
                params={"workspace_id": str(workspace_id)},
                headers={"Authorization": f"Bearer {token}"},
            )

            # Route returns None with 200 status when policy doesn't exist
            assert response.status_code == 200
            assert response.json() is None

    def test_create_retention_policy_success(
        self, client, mock_admin_user, mock_workspace_member
    ):
        """Admin should successfully create retention policy."""
        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_retention_service") as mock_service,
            patch("app.api.routes.audit._log_audit_action") as mock_log_action,
        ):
            retention_service = MagicMock()
            mock_service.return_value = retention_service
            mock_log_action.return_value = None

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            mock_policy = MagicMock()
            mock_policy.id = uuid4()
            mock_policy.workspace_id = workspace_id
            mock_policy.default_retention_days = 365
            mock_policy.auth_retention_days = 365
            mock_policy.query_retention_days = 90
            mock_policy.export_retention_days = 365
            mock_policy.soc2_compliance = True
            mock_policy.gdpr_compliance = False
            mock_policy.hipaa_compliance = False
            mock_policy.created_at = datetime.now(UTC)
            mock_policy.updated_at = datetime.now(UTC)

            retention_service.create_retention_policy = AsyncMock(
                return_value=mock_policy
            )

            response = client.post(
                "/api/v1/audit/retention",
                params={"workspace_id": str(workspace_id)},
                json={
                    "default_retention_days": 365,
                    "soc2_compliance": True,
                },
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 201
            data = response.json()
            assert data["soc2_compliance"] is True

    def test_update_retention_policy_success(
        self, client, mock_admin_user, mock_workspace_member, mock_retention_policy
    ):
        """Admin should successfully update retention policy."""
        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_retention_service") as mock_service,
            patch("app.api.routes.audit._log_audit_action") as mock_log_action,
        ):
            retention_service = MagicMock()
            mock_service.return_value = retention_service
            mock_log_action.return_value = None

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            mock_retention_policy.workspace_id = workspace_id
            mock_retention_policy.gdpr_compliance = True
            retention_service.update_retention_policy = AsyncMock(
                return_value=mock_retention_policy
            )
            retention_service.recalculate_expiration = AsyncMock(return_value=None)

            response = client.put(
                "/api/v1/audit/retention",
                params={"workspace_id": str(workspace_id)},
                json={"gdpr_compliance": True},
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200


# =============================================================================
# GDPR Endpoints Tests
# =============================================================================


class TestGDPREndpoints:
    """Tests for GDPR data export and deletion endpoints."""

    def test_gdpr_export_success(
        self, client, mock_admin_user, mock_workspace_member
    ):
        """Admin should successfully create GDPR data export."""
        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id
        data_subject_id = uuid4()

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_retention_service") as mock_service,
            patch("app.api.routes.audit._log_audit_action") as mock_log_action,
        ):
            retention_service = MagicMock()
            mock_service.return_value = retention_service
            mock_log_action.return_value = None

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            mock_export_response = MagicMock()
            mock_export_response.request_id = uuid4()
            mock_export_response.data_subject_id = data_subject_id
            mock_export_response.export_url = None
            mock_export_response.expires_at = datetime.now(UTC) + timedelta(days=30)
            mock_export_response.status = "ready"
            mock_export_response.created_at = datetime.now(UTC)

            retention_service.create_gdpr_export = AsyncMock(
                return_value=mock_export_response
            )

            response = client.post(
                "/api/v1/audit/gdpr/export",
                params={"workspace_id": str(workspace_id)},
                json={
                    "data_subject_id": str(data_subject_id),
                    "include_audit_logs": True,
                    "include_queries": True,
                    "include_exports": True,
                },
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "ready"

    def test_gdpr_delete_success(
        self, client, mock_admin_user, mock_workspace_member
    ):
        """Admin should successfully anonymize data subject."""
        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id
        data_subject_id = uuid4()

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_retention_service") as mock_service,
            patch("app.api.routes.audit.get_audit_service") as mock_audit_service,
        ):
            retention_service = MagicMock()
            mock_service.return_value = retention_service

            # Mock audit service for logging (called directly in route)
            audit_service = MagicMock()
            mock_audit_service.return_value = audit_service
            audit_service.log = AsyncMock(return_value=None)

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            mock_delete_response = MagicMock()
            mock_delete_response.request_id = uuid4()
            mock_delete_response.data_subject_id = data_subject_id
            mock_delete_response.audit_logs_anonymized = 50
            mock_delete_response.queries_deleted = 25
            mock_delete_response.exports_deleted = 5
            mock_delete_response.completed_at = datetime.now(UTC)

            retention_service.anonymize_data_subject = AsyncMock(
                return_value=mock_delete_response
            )

            response = client.post(
                "/api/v1/audit/gdpr/delete",
                params={"workspace_id": str(workspace_id)},
                json={
                    "data_subject_id": str(data_subject_id),
                    "anonymize_audit_logs": True,
                    "delete_queries": True,
                    "delete_exports": True,
                },
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["audit_logs_anonymized"] == 50
            assert data["queries_deleted"] == 25
            assert data["exports_deleted"] == 5


# =============================================================================
# Integrity Verification Tests
# =============================================================================


class TestIntegrityVerificationEndpoint:
    """Tests for POST /api/v1/audit/verify-integrity."""

    def test_verify_integrity_success(
        self, client, mock_admin_user, mock_workspace_member
    ):
        """Admin should successfully verify audit log integrity."""
        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_audit_service") as mock_service,
            patch("app.api.routes.audit._log_audit_action") as mock_log_action,
        ):
            audit_service = MagicMock()
            mock_service.return_value = audit_service
            mock_log_action.return_value = None

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            mock_integrity_result = MagicMock()
            mock_integrity_result.workspace_id = workspace_id
            mock_integrity_result.checked_count = 100
            mock_integrity_result.valid_count = 100
            mock_integrity_result.invalid_count = 0
            mock_integrity_result.is_chain_valid = True
            mock_integrity_result.invalid_entries = []
            mock_integrity_result.verified_at = datetime.now(UTC)

            audit_service.verify_integrity = AsyncMock(
                return_value=mock_integrity_result
            )

            response = client.post(
                "/api/v1/audit/integrity/verify",
                json={"workspace_id": str(workspace_id)},
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["is_chain_valid"] is True
            assert data["invalid_count"] == 0

    def test_verify_integrity_with_invalid_entries(
        self, client, mock_admin_user, mock_workspace_member
    ):
        """Should report invalid entries when integrity check fails."""
        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_audit_service") as mock_service,
            patch("app.api.routes.audit._log_audit_action") as mock_log_action,
        ):
            audit_service = MagicMock()
            mock_service.return_value = audit_service
            mock_log_action.return_value = None

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            invalid_entry = MagicMock()
            invalid_entry.log_id = uuid4()
            invalid_entry.sequence_number = 50
            invalid_entry.expected_checksum = "abc123"
            invalid_entry.actual_checksum = "def456"
            invalid_entry.is_valid = False

            mock_integrity_result = MagicMock()
            mock_integrity_result.workspace_id = workspace_id
            mock_integrity_result.checked_count = 100
            mock_integrity_result.valid_count = 99
            mock_integrity_result.invalid_count = 1
            mock_integrity_result.is_chain_valid = False
            mock_integrity_result.invalid_entries = [invalid_entry]
            mock_integrity_result.verified_at = datetime.now(UTC)

            audit_service.verify_integrity = AsyncMock(
                return_value=mock_integrity_result
            )

            response = client.post(
                "/api/v1/audit/integrity/verify",
                json={"workspace_id": str(workspace_id)},
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["is_chain_valid"] is False
            assert data["invalid_count"] == 1


# =============================================================================
# User Activity Report Tests
# =============================================================================


class TestUserActivityEndpoint:
    """Tests for GET /api/v1/audit/user-activity."""

    def test_user_activity_success(
        self, client, mock_admin_user, mock_workspace_member
    ):
        """Admin should successfully get user activity report."""
        from app.schemas.audit import AuditUserActivity

        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_audit_service") as mock_service,
        ):
            audit_service = MagicMock()
            mock_service.return_value = audit_service

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            # The route calls get_user_activity and returns a list of AuditUserActivity
            user_activity = AuditUserActivity(
                user_id=uuid4(),
                user_email="user@example.com",
                event_count=100,
                last_activity=datetime.now(UTC),
                actions={"auth.login": 10, "query.execute": 90},
            )

            # get_user_activity returns a list of user activities
            audit_service.get_user_activity = AsyncMock(return_value=[user_activity])

            response = client.get(
                "/api/v1/audit/user-activity",
                params={"workspace_id": str(workspace_id)},
                headers={"Authorization": f"Bearer {token}"},
            )

            assert response.status_code == 200
            data = response.json()
            assert "users" in data
            assert len(data["users"]) == 1


# =============================================================================
# Security Tests
# =============================================================================


class TestAuditSecurityHeaders:
    """Tests for security headers on audit endpoints."""

    def test_audit_response_has_security_headers(
        self, client, mock_admin_user, mock_workspace_member
    ):
        """Audit responses should include security headers."""
        token = create_access_token(subject=str(mock_admin_user.id))
        workspace_id = mock_workspace_member.workspace_id

        with (
            patch("app.api.deps.get_db") as mock_deps_db,
            patch("app.services.auth.AuthService.get_current_user") as mock_get_user,
            patch(
                "app.api.routes.audit._require_workspace_admin"
            ) as mock_require_admin,
            patch("app.api.routes.audit.get_audit_service") as mock_service,
        ):
            audit_service = MagicMock()
            mock_service.return_value = audit_service

            mock_db = AsyncMock()
            mock_deps_db.return_value = mock_db
            mock_get_user.return_value = mock_admin_user
            mock_require_admin.return_value = mock_workspace_member

            audit_service.query = AsyncMock(return_value=([], 0))

            response = client.get(
                "/api/v1/audit/logs",
                params={"workspace_id": str(workspace_id)},
                headers={"Authorization": f"Bearer {token}"},
            )

            assert "x-content-type-options" in response.headers
            assert "x-frame-options" in response.headers

    def test_invalid_token_rejected(self, client):
        """Request with invalid token should be rejected."""
        workspace_id = uuid4()
        response = client.get(
            "/api/v1/audit/logs",
            params={"workspace_id": str(workspace_id)},
            headers={"Authorization": "Bearer invalid_token_here"},
        )

        assert response.status_code == 401

    def test_expired_token_rejected(self, client):
        """Request with expired token should be rejected."""
        workspace_id = uuid4()
        expired_token = create_access_token(
            subject=str(uuid4()), expires_delta=timedelta(seconds=-1)
        )

        response = client.get(
            "/api/v1/audit/logs",
            params={"workspace_id": str(workspace_id)},
            headers={"Authorization": f"Bearer {expired_token}"},
        )

        assert response.status_code == 401
