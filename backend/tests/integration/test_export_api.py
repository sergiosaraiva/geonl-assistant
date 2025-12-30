"""
Integration tests for Export API endpoints.
"""
import zipfile
from io import BytesIO
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.main import app


class TestExportEndpoint:
    """Tests for POST /api/v1/export endpoint."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self):
        """Create a mock authenticated user (JWT auth, no API key)."""
        from app.models.user import User

        user = MagicMock(spec=User)
        user.id = uuid4()
        user.email = "test@example.com"
        user.username = "testuser"
        user.is_active = True
        return user

    @pytest.fixture
    def auth_headers(self, mock_user):
        """Create auth headers with valid token."""
        token = create_access_token(subject=str(mock_user.id))
        return {"Authorization": f"Bearer {token}"}

    @pytest.fixture
    def sample_geojson(self):
        """Sample GeoJSON for export."""
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [-73.99, 40.73]},
                    "properties": {"name": "Central Park", "area": 843},
                },
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [-73.98, 40.75]},
                    "properties": {"name": "Times Square", "area": 10},
                },
            ],
        }

    def test_export_requires_authentication(self, client, sample_geojson):
        """Export endpoint requires authentication."""
        response = client.post(
            "/api/v1/export",
            json={"geojson": sample_geojson, "format": "geojson"},
        )
        assert response.status_code == 401

    def test_export_geojson_success(
        self, client, mock_user, auth_headers, sample_geojson
    ):
        """Successfully export to GeoJSON."""
        with patch("app.api.deps.get_db"), patch(
            "app.services.auth.AuthService.get_current_user"
        ) as mock_get_user:
            mock_get_user.return_value = mock_user

            response = client.post(
                "/api/v1/export",
                json={
                    "geojson": sample_geojson,
                    "format": "geojson",
                    "filename": "parks",
                },
                headers=auth_headers,
            )

            assert response.status_code == 200
            assert response.headers["content-type"] == "application/geo+json"
            assert 'filename="parks.geojson"' in response.headers["content-disposition"]
            assert response.headers["x-feature-count"] == "2"

            # Verify content
            result = response.json()
            assert result["type"] == "FeatureCollection"
            assert len(result["features"]) == 2

    def test_export_csv_success(self, client, mock_user, auth_headers, sample_geojson):
        """Successfully export to CSV."""
        with patch("app.api.deps.get_db"), patch(
            "app.services.auth.AuthService.get_current_user"
        ) as mock_get_user:
            mock_get_user.return_value = mock_user

            response = client.post(
                "/api/v1/export",
                json={
                    "geojson": sample_geojson,
                    "format": "csv",
                    "filename": "parks",
                },
                headers=auth_headers,
            )

            assert response.status_code == 200
            assert "text/csv" in response.headers["content-type"]
            assert 'filename="parks.csv"' in response.headers["content-disposition"]

            # Verify content
            csv_content = response.text
            assert "name" in csv_content.lower()
            assert "Central Park" in csv_content

    def test_export_shapefile_success(
        self, client, mock_user, auth_headers, sample_geojson
    ):
        """Successfully export to Shapefile."""
        with patch("app.api.deps.get_db"), patch(
            "app.services.auth.AuthService.get_current_user"
        ) as mock_get_user:
            mock_get_user.return_value = mock_user

            response = client.post(
                "/api/v1/export",
                json={
                    "geojson": sample_geojson,
                    "format": "shapefile",
                    "filename": "parks",
                },
                headers=auth_headers,
            )

            assert response.status_code == 200
            assert response.headers["content-type"] == "application/zip"
            assert 'filename="parks.zip"' in response.headers["content-disposition"]

            # Verify it's a valid zip with shapefile components
            zip_buffer = BytesIO(response.content)
            with zipfile.ZipFile(zip_buffer, "r") as zf:
                filenames = zf.namelist()
                assert any(f.endswith(".shp") for f in filenames)
                assert any(f.endswith(".dbf") for f in filenames)

    def test_export_kml_success(self, client, mock_user, auth_headers, sample_geojson):
        """Successfully export to KML."""
        with patch("app.api.deps.get_db"), patch(
            "app.services.auth.AuthService.get_current_user"
        ) as mock_get_user:
            mock_get_user.return_value = mock_user

            response = client.post(
                "/api/v1/export",
                json={
                    "geojson": sample_geojson,
                    "format": "kml",
                    "filename": "parks",
                },
                headers=auth_headers,
            )

            assert response.status_code == 200
            assert (
                response.headers["content-type"]
                == "application/vnd.google-earth.kml+xml"
            )
            assert 'filename="parks.kml"' in response.headers["content-disposition"]

            # Verify KML content
            kml_content = response.text
            assert '<?xml version="1.0"' in kml_content
            assert "<kml" in kml_content
            assert "<Placemark>" in kml_content


class TestExportValidation:
    """Tests for export request validation."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self):
        """Create a mock authenticated user (JWT auth, no API key)."""
        from app.models.user import User

        user = MagicMock(spec=User)
        user.id = uuid4()
        user.email = "test@example.com"
        user.is_active = True
        return user

    @pytest.fixture
    def auth_headers(self, mock_user):
        """Create auth headers with valid token."""
        token = create_access_token(subject=str(mock_user.id))
        return {"Authorization": f"Bearer {token}"}

    def test_export_rejects_invalid_geojson_type(self, client, mock_user, auth_headers):
        """Export rejects non-FeatureCollection GeoJSON."""
        with patch("app.api.deps.get_db"), patch(
            "app.services.auth.AuthService.get_current_user"
        ) as mock_get_user:
            mock_get_user.return_value = mock_user

            response = client.post(
                "/api/v1/export",
                json={
                    "geojson": {"type": "Feature", "geometry": None, "properties": {}},
                    "format": "geojson",
                },
                headers=auth_headers,
            )

            assert response.status_code == 422
            assert "FeatureCollection" in response.text

    def test_export_rejects_invalid_format(self, client, mock_user, auth_headers):
        """Export rejects invalid format."""
        with patch("app.api.deps.get_db"), patch(
            "app.services.auth.AuthService.get_current_user"
        ) as mock_get_user:
            mock_get_user.return_value = mock_user

            response = client.post(
                "/api/v1/export",
                json={
                    "geojson": {"type": "FeatureCollection", "features": []},
                    "format": "invalid_format",
                },
                headers=auth_headers,
            )

            assert response.status_code == 422

    def test_export_sanitizes_filename(self, client, mock_user, auth_headers):
        """Export sanitizes dangerous filenames."""
        with patch("app.api.deps.get_db"), patch(
            "app.services.auth.AuthService.get_current_user"
        ) as mock_get_user:
            mock_get_user.return_value = mock_user

            response = client.post(
                "/api/v1/export",
                json={
                    "geojson": {"type": "FeatureCollection", "features": []},
                    "format": "geojson",
                    "filename": "../../../etc/passwd",
                },
                headers=auth_headers,
            )

            # Should succeed with sanitized filename
            assert response.status_code == 200
            # Path traversal should be removed
            assert "../" not in response.headers["content-disposition"]

    def test_export_handles_empty_features(self, client, mock_user, auth_headers):
        """Export handles empty feature collection."""
        with patch("app.api.deps.get_db"), patch(
            "app.services.auth.AuthService.get_current_user"
        ) as mock_get_user:
            mock_get_user.return_value = mock_user

            response = client.post(
                "/api/v1/export",
                json={
                    "geojson": {"type": "FeatureCollection", "features": []},
                    "format": "geojson",
                },
                headers=auth_headers,
            )

            assert response.status_code == 200
            assert response.headers["x-feature-count"] == "0"


class TestExportFormatsEndpoint:
    """Tests for GET /api/v1/export/formats endpoint."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)

    def test_list_formats_success(self, client):
        """Successfully list export formats."""
        response = client.get("/api/v1/export/formats")

        assert response.status_code == 200
        data = response.json()
        assert "formats" in data

        formats = data["formats"]
        assert len(formats) == 4  # geojson, csv, shapefile, kml

        # Verify each format has required fields
        for fmt in formats:
            assert "format" in fmt
            assert "content_type" in fmt
            assert "extension" in fmt
            assert "description" in fmt

    def test_list_formats_contains_all_types(self, client):
        """Formats list contains all expected types."""
        response = client.get("/api/v1/export/formats")
        data = response.json()

        format_names = [f["format"] for f in data["formats"]]
        assert "geojson" in format_names
        assert "csv" in format_names
        assert "shapefile" in format_names
        assert "kml" in format_names
