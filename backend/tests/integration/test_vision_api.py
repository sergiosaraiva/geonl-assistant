"""
Integration tests for Vision API endpoints.
"""

import io
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient, ASGITransport
from PIL import Image

from app.main import app


class TestVisionAPIIntegration:
    """Integration tests for vision API endpoints."""

    @pytest.fixture
    def sample_jpeg(self) -> bytes:
        """Generate a valid JPEG image for testing."""
        img = Image.new("RGB", (800, 600), color="blue")
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG")
        return buffer.getvalue()

    @pytest.fixture
    def sample_pdf(self) -> bytes:
        """Generate a minimal valid PDF for testing."""
        pdf_content = b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>
endobj
xref
0 4
0000000000 65535 f
0000000009 00000 n
0000000058 00000 n
0000000115 00000 n
trailer
<< /Size 4 /Root 1 0 R >>
startxref
193
%%EOF"""
        return pdf_content

    @pytest.fixture
    def mock_image_analysis_result(self):
        """Mock result from image analyzer."""
        return {
            "description": "A test image showing urban landscape",
            "features": [
                {"feature_type": "building", "description": "Office building", "confidence": 0.9}
            ],
            "locations": [
                {"text": "downtown", "type": "area", "confidence": 0.7}
            ],
            "confidence": 0.8,
            "analysis_type": "general",
        }

    # ==========================================================================
    # Image Analysis Endpoint Tests
    # ==========================================================================

    @pytest.mark.asyncio
    async def test_analyze_image_unauthorized(self, sample_jpeg: bytes):
        """Test that image analysis requires authentication."""
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/api/v1/vision/analyze",
                files={"file": ("test.jpg", sample_jpeg, "image/jpeg")},
            )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_analyze_image_invalid_file_type(self, auth_headers):
        """Test rejection of invalid file type."""
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/api/v1/vision/analyze",
                headers=auth_headers,
                files={"file": ("test.exe", b"fake exe content", "application/x-executable")},
            )

        assert response.status_code == 400
        assert "Unsupported" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_analyze_image_too_large(self, auth_headers):
        """Test rejection of oversized image."""
        # Create data larger than 10MB limit
        large_data = b"x" * (11 * 1024 * 1024)

        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/api/v1/vision/analyze",
                headers=auth_headers,
                files={"file": ("large.jpg", large_data, "image/jpeg")},
            )

        assert response.status_code == 400
        assert "too large" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_analyze_image_success(
        self,
        auth_headers,
        sample_jpeg: bytes,
        mock_image_analysis_result,
    ):
        """Test successful image analysis."""
        # Mock the image analyzer
        with patch(
            "app.api.routes.vision.get_image_analyzer"
        ) as mock_get_analyzer:
            mock_analyzer = MagicMock()
            mock_analyzer.analyze_image = AsyncMock(return_value=mock_image_analysis_result)
            mock_analyzer.VISION_MODEL = "gpt-4o"
            mock_get_analyzer.return_value = mock_analyzer

            async with AsyncClient(
                transport=ASGITransport(app=app),
                base_url="http://test",
            ) as client:
                response = await client.post(
                    "/api/v1/vision/analyze",
                    headers=auth_headers,
                    files={"file": ("test.jpg", sample_jpeg, "image/jpeg")},
                    data={
                        "prompt": "Describe this image",
                        "analysis_type": "general",
                    },
                )

        assert response.status_code == 200
        data = response.json()
        assert "analysis_id" in data
        assert "description" in data
        assert "detected_features" in data

    # ==========================================================================
    # Address Extraction Endpoint Tests
    # ==========================================================================

    @pytest.mark.asyncio
    async def test_extract_addresses_unauthorized(self, sample_pdf: bytes):
        """Test that address extraction requires authentication."""
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/api/v1/vision/extract-addresses",
                files={"file": ("doc.pdf", sample_pdf, "application/pdf")},
            )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_extract_addresses_invalid_file_type(self, auth_headers, sample_jpeg: bytes):
        """Test rejection of non-PDF file for address extraction."""
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/api/v1/vision/extract-addresses",
                headers=auth_headers,
                files={"file": ("test.jpg", sample_jpeg, "image/jpeg")},
            )

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_extract_addresses_success(self, auth_headers, sample_pdf: bytes):
        """Test successful address extraction."""
        mock_doc_result = MagicMock()
        mock_doc_result.total_pages = 1
        mock_doc_result.text_content = "123 Main St, New York, NY 10001"
        mock_doc_result.tables = []

        mock_extraction_result = MagicMock()
        mock_extraction_result.addresses = []
        mock_extraction_result.total_found = 0

        with patch("app.api.routes.vision.get_document_processor") as mock_doc:
            mock_doc.return_value.process_pdf = AsyncMock(return_value=mock_doc_result)

            with patch("app.api.routes.vision.get_address_extractor") as mock_addr:
                mock_addr.return_value.extract_addresses = AsyncMock(
                    return_value=mock_extraction_result
                )

                async with AsyncClient(
                    transport=ASGITransport(app=app),
                    base_url="http://test",
                ) as client:
                    response = await client.post(
                        "/api/v1/vision/extract-addresses",
                        headers=auth_headers,
                        files={"file": ("doc.pdf", sample_pdf, "application/pdf")},
                        data={"geocode_addresses": "true"},
                    )

        assert response.status_code == 200
        data = response.json()
        assert "analysis_id" in data
        assert "addresses" in data
        assert "document_pages" in data

    # ==========================================================================
    # Map to GeoJSON Endpoint Tests
    # ==========================================================================

    @pytest.mark.asyncio
    async def test_map_to_geojson_unauthorized(self, sample_jpeg: bytes):
        """Test that map conversion requires authentication."""
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/api/v1/vision/map-to-geojson",
                files={"file": ("map.jpg", sample_jpeg, "image/jpeg")},
            )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_map_to_geojson_success(self, auth_headers, sample_jpeg: bytes):
        """Test successful map to GeoJSON conversion."""
        mock_result = {
            "description": "A street map",
            "geojson": {"type": "FeatureCollection", "features": []},
            "warnings": [],
        }

        with patch("app.api.routes.vision.get_image_analyzer") as mock_get:
            mock_analyzer = MagicMock()
            mock_analyzer.interpret_map_image = AsyncMock(return_value=mock_result)
            mock_analyzer.VISION_MODEL = "gpt-4o"
            mock_get.return_value = mock_analyzer

            async with AsyncClient(
                transport=ASGITransport(app=app),
                base_url="http://test",
            ) as client:
                response = await client.post(
                    "/api/v1/vision/map-to-geojson",
                    headers=auth_headers,
                    files={"file": ("map.jpg", sample_jpeg, "image/jpeg")},
                    data={
                        "reference_points": "[]",
                    },
                )

        assert response.status_code == 200
        data = response.json()
        assert "analysis_id" in data
        assert "geojson" in data
        assert data["geojson"]["type"] == "FeatureCollection"

    # ==========================================================================
    # Landmark Detection Endpoint Tests
    # ==========================================================================

    @pytest.mark.asyncio
    async def test_detect_landmarks_unauthorized(self, sample_jpeg: bytes):
        """Test that landmark detection requires authentication."""
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/api/v1/vision/detect-landmarks",
                files={"file": ("photo.jpg", sample_jpeg, "image/jpeg")},
            )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_detect_landmarks_success(self, auth_headers, sample_jpeg: bytes):
        """Test successful landmark detection."""
        mock_result = {
            "description": "Photo showing the Eiffel Tower",
            "landmarks": [
                {
                    "name": "Eiffel Tower",
                    "description": "Famous tower",
                    "confidence": 0.95,
                    "possible_locations": [
                        {"name": "Paris", "lat": 48.8584, "lon": 2.2945, "country": "France", "match_score": 0.9}
                    ],
                }
            ],
            "analysis_type": "landmark",
        }

        with patch("app.api.routes.vision.get_image_analyzer") as mock_get:
            mock_analyzer = MagicMock()
            mock_analyzer.detect_landmarks = AsyncMock(return_value=mock_result)
            mock_analyzer.VISION_MODEL = "gpt-4o"
            mock_get.return_value = mock_analyzer

            async with AsyncClient(
                transport=ASGITransport(app=app),
                base_url="http://test",
            ) as client:
                response = await client.post(
                    "/api/v1/vision/detect-landmarks",
                    headers=auth_headers,
                    files={"file": ("photo.jpg", sample_jpeg, "image/jpeg")},
                )

        assert response.status_code == 200
        data = response.json()
        assert "analysis_id" in data
        assert "landmarks" in data
        assert len(data["landmarks"]) == 1
        assert data["landmarks"][0]["name"] == "Eiffel Tower"

    # ==========================================================================
    # History Endpoint Tests
    # ==========================================================================

    @pytest.mark.asyncio
    async def test_list_analyses_unauthorized(self):
        """Test that listing analyses requires authentication."""
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.get("/api/v1/vision/analyses")

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_list_analyses_empty(self, auth_headers):
        """Test listing analyses when none exist."""
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.get(
                "/api/v1/vision/analyses",
                headers=auth_headers,
            )

        assert response.status_code == 200
        data = response.json()
        assert "analyses" in data
        assert "total" in data
        assert data["page"] == 1

    @pytest.mark.asyncio
    async def test_get_analysis_not_found(self, auth_headers):
        """Test getting non-existent analysis."""
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.get(
                "/api/v1/vision/analyses/00000000-0000-0000-0000-000000000000",
                headers=auth_headers,
            )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_analysis_not_found(self, auth_headers):
        """Test deleting non-existent analysis."""
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.delete(
                "/api/v1/vision/analyses/00000000-0000-0000-0000-000000000000",
                headers=auth_headers,
            )

        assert response.status_code == 404
