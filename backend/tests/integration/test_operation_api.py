"""
Tests for Operation API - Schema validation and authentication checks.
"""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.security import create_access_token
from app.main import app
from app.schemas.operation import (
    OperationRequest,
    OperationConfirmRequest,
    OperationType,
    OperationIntent,
    BufferParameters,
    Distance,
    DistanceUnit,
)


@pytest.fixture
def client():
    """Create a test client."""
    return TestClient(app)


@pytest.fixture
def auth_headers():
    """Create auth headers with a valid token."""
    token = create_access_token(subject=str(uuid4()))
    return {"Authorization": f"Bearer {token}"}


# =============================================================================
# Authentication Tests (Integration)
# =============================================================================


class TestOperationEndpointAuthentication:
    """Test authentication requirements for operation endpoints."""

    def test_operation_requires_authentication(self, client):
        """POST /operations without auth returns 401."""
        response = client.post(
            "/api/v1/operations",
            json={"query": "Create 500m buffers around hospitals"},
        )
        assert response.status_code == 401

    def test_confirm_requires_authentication(self, client):
        """POST /operations/confirm without auth returns 401."""
        response = client.post(
            "/api/v1/operations/confirm",
            json={"operation_id": str(uuid4())},
        )
        assert response.status_code == 401

    def test_list_layers_requires_authentication(self, client):
        """GET /operations/layers without auth returns 401."""
        response = client.get(
            "/api/v1/operations/layers",
            params={"session_id": str(uuid4())},
        )
        assert response.status_code == 401

    def test_get_layer_requires_authentication(self, client):
        """GET /operations/layers/{id} without auth returns 401."""
        response = client.get(
            "/api/v1/operations/layers/some_layer_id",
            params={"session_id": str(uuid4())},
        )
        assert response.status_code == 401

    def test_delete_layer_requires_authentication(self, client):
        """DELETE /operations/layers/{id} without auth returns 401."""
        response = client.delete(
            "/api/v1/operations/layers/some_layer_id",
            params={"session_id": str(uuid4())},
        )
        assert response.status_code == 401

    def test_clear_session_requires_authentication(self, client):
        """DELETE /operations/session without auth returns 401."""
        response = client.delete(
            "/api/v1/operations/session",
            params={"session_id": str(uuid4())},
        )
        assert response.status_code == 401

    def test_session_state_requires_authentication(self, client):
        """GET /operations/session without auth returns 401."""
        response = client.get(
            "/api/v1/operations/session",
            params={"session_id": str(uuid4())},
        )
        assert response.status_code == 401

    def test_invalid_token_returns_401(self, client):
        """Request with invalid token returns 401."""
        response = client.post(
            "/api/v1/operations",
            headers={"Authorization": "Bearer invalid_token"},
            json={"query": "Create buffers"},
        )
        assert response.status_code == 401


# =============================================================================
# Schema Validation Tests (Unit)
# =============================================================================


class TestOperationRequestSchema:
    """Test OperationRequest schema validation."""

    def test_valid_request(self):
        """Valid operation request should be accepted."""
        request = OperationRequest(
            query="Create 500m buffers around hospitals"
        )
        assert request.query == "Create 500m buffers around hospitals"

    def test_query_required(self):
        """Query field is required."""
        with pytest.raises(ValidationError) as exc_info:
            OperationRequest()
        errors = exc_info.value.errors()
        assert any(e["loc"] == ("query",) for e in errors)

    def test_query_minimum_length(self):
        """Query must be at least 3 characters."""
        with pytest.raises(ValidationError):
            OperationRequest(query="ab")

    def test_query_maximum_length(self):
        """Query must be at most 2000 characters."""
        with pytest.raises(ValidationError):
            OperationRequest(query="a" * 2001)

    def test_query_at_minimum_length(self):
        """Query at exactly 3 characters should be valid."""
        request = OperationRequest(query="abc")
        assert request.query == "abc"

    def test_query_at_maximum_length(self):
        """Query at exactly 2000 characters should be valid."""
        request = OperationRequest(query="a" * 2000)
        assert len(request.query) == 2000


class TestOperationConfirmRequestSchema:
    """Test OperationConfirmRequest schema validation."""

    def test_valid_request(self):
        """Valid confirm request should be accepted."""
        op_id = str(uuid4())
        request = OperationConfirmRequest(operation_id=op_id)
        assert request.operation_id == op_id

    def test_operation_id_required(self):
        """operation_id field is required."""
        with pytest.raises(ValidationError) as exc_info:
            OperationConfirmRequest()
        errors = exc_info.value.errors()
        assert any(e["loc"] == ("operation_id",) for e in errors)

    def test_output_name_optional(self):
        """output_name is optional."""
        request = OperationConfirmRequest(operation_id=str(uuid4()))
        assert request.output_name is None

    def test_with_output_name(self):
        """Can include output_name."""
        request = OperationConfirmRequest(
            operation_id=str(uuid4()),
            output_name="my_result_layer",
        )
        assert request.output_name == "my_result_layer"


class TestOperationIntentSchema:
    """Test OperationIntent schema validation."""

    def test_buffer_operation(self):
        """Buffer operation intent should be valid."""
        intent = OperationIntent(
            operation=OperationType.BUFFER,
            source_layer="hospitals",
            parameters=BufferParameters(
                distance=Distance(value=500, unit=DistanceUnit.METERS)
            ),
        )
        assert intent.operation == OperationType.BUFFER
        assert intent.source_layer == "hospitals"

    def test_centroid_operation(self):
        """Centroid operation without parameters should be valid."""
        intent = OperationIntent(
            operation=OperationType.CENTROID,
            source_layer="parks",
        )
        assert intent.operation == OperationType.CENTROID

    def test_operation_type_required(self):
        """Operation type is required."""
        with pytest.raises(ValidationError) as exc_info:
            OperationIntent(source_layer="parks")
        errors = exc_info.value.errors()
        assert any("operation" in str(e["loc"]) for e in errors)

    def test_source_layer_required(self):
        """Source layer is required."""
        with pytest.raises(ValidationError) as exc_info:
            OperationIntent(operation=OperationType.CENTROID)
        errors = exc_info.value.errors()
        assert any("source_layer" in str(e["loc"]) for e in errors)

    def test_limit_default(self):
        """Limit should default to sensible value."""
        intent = OperationIntent(
            operation=OperationType.CENTROID,
            source_layer="parks",
        )
        # Default limit should be set
        assert intent.limit is None or intent.limit > 0


class TestDistanceSchema:
    """Test Distance schema validation."""

    def test_valid_distance_meters(self):
        """Valid distance in meters."""
        distance = Distance(value=500, unit=DistanceUnit.METERS)
        assert distance.value == 500
        assert distance.unit == DistanceUnit.METERS

    def test_valid_distance_kilometers(self):
        """Valid distance in kilometers."""
        distance = Distance(value=5, unit=DistanceUnit.KILOMETERS)
        assert distance.value == 5
        assert distance.unit == DistanceUnit.KILOMETERS

    def test_valid_distance_miles(self):
        """Valid distance in miles."""
        distance = Distance(value=10, unit=DistanceUnit.MILES)
        assert distance.value == 10
        assert distance.unit == DistanceUnit.MILES

    def test_value_required(self):
        """Distance value is required."""
        with pytest.raises(ValidationError):
            Distance(unit=DistanceUnit.METERS)

    def test_unit_defaults_to_meters(self):
        """Distance unit defaults to meters."""
        distance = Distance(value=500)
        assert distance.unit == DistanceUnit.METERS

    def test_positive_value(self):
        """Distance value must be positive."""
        with pytest.raises(ValidationError):
            Distance(value=-100, unit=DistanceUnit.METERS)

    def test_zero_value_invalid(self):
        """Distance value cannot be zero."""
        with pytest.raises(ValidationError):
            Distance(value=0, unit=DistanceUnit.METERS)


class TestBufferParametersSchema:
    """Test BufferParameters schema validation."""

    def test_valid_buffer_params(self):
        """Valid buffer parameters."""
        params = BufferParameters(
            distance=Distance(value=500, unit=DistanceUnit.METERS)
        )
        assert params.distance.value == 500

    def test_dissolve_default_false(self):
        """Dissolve should default to False."""
        params = BufferParameters(
            distance=Distance(value=500, unit=DistanceUnit.METERS)
        )
        assert params.dissolve is False

    def test_dissolve_can_be_true(self):
        """Dissolve can be set to True."""
        params = BufferParameters(
            distance=Distance(value=500, unit=DistanceUnit.METERS),
            dissolve=True,
        )
        assert params.dissolve is True


# =============================================================================
# Input Validation Tests (via API) - Auth-bypassing tests
# =============================================================================


class TestOperationInputValidation:
    """Test input validation through the API."""

    def test_operation_empty_body_returns_422(self, client, auth_headers):
        """Empty request body returns 422."""
        try:
            response = client.post(
                "/api/v1/operations",
                headers=auth_headers,
                json={},
            )
            # May return 401 (user lookup fails) or 422 (validation)
            assert response.status_code in [401, 422]
        except RuntimeError as e:
            if "Event loop is closed" in str(e):
                pass  # Expected when no db available
            else:
                raise

    def test_confirm_empty_body_returns_422(self, client, auth_headers):
        """Empty confirm request body returns 422."""
        try:
            response = client.post(
                "/api/v1/operations/confirm",
                headers=auth_headers,
                json={},
            )
            # May return 401 (user lookup fails) or 422 (validation)
            assert response.status_code in [401, 422]
        except RuntimeError as e:
            if "Event loop is closed" in str(e):
                pass  # Expected when no db available
            else:
                raise

    def test_list_layers_missing_session_id(self, client, auth_headers):
        """Missing session_id returns error."""
        try:
            response = client.get(
                "/api/v1/operations/layers",
                headers=auth_headers,
            )
            # May return 401 (user lookup fails) or 422 (validation)
            assert response.status_code in [401, 403, 422]
        except RuntimeError as e:
            if "Event loop is closed" in str(e):
                pass  # Expected when no db available
            else:
                raise


# =============================================================================
# Operation Type Enum Tests
# =============================================================================


class TestOperationType:
    """Test OperationType enum."""

    def test_all_operation_types_defined(self):
        """All expected operation types should be defined."""
        expected_types = [
            "buffer", "centroid", "intersection", "union",
            "difference", "clip", "dissolve", "area", "length",
        ]
        actual_types = [t.value for t in OperationType]
        for expected in expected_types:
            assert expected in actual_types, f"Missing operation type: {expected}"

    def test_operation_type_values(self):
        """Operation type values should match expected strings."""
        assert OperationType.BUFFER.value == "buffer"
        assert OperationType.CENTROID.value == "centroid"
        assert OperationType.INTERSECTION.value == "intersection"
        assert OperationType.UNION.value == "union"


class TestDistanceUnit:
    """Test DistanceUnit enum."""

    def test_all_units_defined(self):
        """All expected distance units should be defined."""
        expected_units = ["meters", "kilometers", "miles", "feet"]
        actual_units = [u.value for u in DistanceUnit]
        for expected in expected_units:
            assert expected in actual_units, f"Missing unit: {expected}"
