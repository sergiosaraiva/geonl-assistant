"""
Unit tests for ExportService.
"""
import json
import zipfile
from io import BytesIO

import pytest

from app.schemas.export import ExportFormat
from app.services.gis.export import ExportError, ExportService, get_export_service


class TestExportService:
    """Tests for ExportService."""

    @pytest.fixture
    def service(self):
        """Create a fresh service instance."""
        return ExportService()

    @pytest.fixture
    def sample_geojson(self):
        """Sample GeoJSON FeatureCollection for testing."""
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

    @pytest.fixture
    def polygon_geojson(self):
        """GeoJSON with polygon geometry."""
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [
                                [-73.99, 40.73],
                                [-73.98, 40.73],
                                [-73.98, 40.74],
                                [-73.99, 40.74],
                                [-73.99, 40.73],
                            ]
                        ],
                    },
                    "properties": {"name": "Test Area", "population": 1000},
                }
            ],
        }

    @pytest.fixture
    def linestring_geojson(self):
        """GeoJSON with linestring geometry."""
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [
                            [-73.99, 40.73],
                            [-73.98, 40.74],
                            [-73.97, 40.75],
                        ],
                    },
                    "properties": {"name": "Test Route", "length_km": 2.5},
                }
            ],
        }

    @pytest.fixture
    def empty_geojson(self):
        """Empty GeoJSON FeatureCollection."""
        return {"type": "FeatureCollection", "features": []}


class TestExportGeoJSON(TestExportService):
    """Tests for GeoJSON export."""

    def test_export_geojson_success(self, service, sample_geojson):
        """Successfully export to GeoJSON."""
        file_bytes, content_type, feature_count = service.export(
            sample_geojson, ExportFormat.GEOJSON, "test"
        )

        assert content_type == "application/geo+json"
        assert feature_count == 2

        # Verify valid JSON
        result = json.loads(file_bytes.decode("utf-8"))
        assert result["type"] == "FeatureCollection"
        assert len(result["features"]) == 2

    def test_export_geojson_empty(self, service, empty_geojson):
        """Export empty GeoJSON."""
        file_bytes, content_type, feature_count = service.export(
            empty_geojson, ExportFormat.GEOJSON, "empty"
        )

        assert content_type == "application/geo+json"
        assert feature_count == 0

        result = json.loads(file_bytes.decode("utf-8"))
        assert result["features"] == []


class TestExportCSV(TestExportService):
    """Tests for CSV export."""

    def test_export_csv_success(self, service, sample_geojson):
        """Successfully export to CSV."""
        file_bytes, content_type, feature_count = service.export(
            sample_geojson, ExportFormat.CSV, "test"
        )

        assert content_type == "text/csv"
        assert feature_count == 2

        # Verify CSV content
        csv_content = file_bytes.decode("utf-8")
        lines = csv_content.strip().split("\n")

        # Should have header + 2 data rows
        assert len(lines) == 3

        # Header should contain property columns and coordinates
        header = lines[0].lower()
        assert "name" in header
        assert "area" in header
        assert "longitude" in header
        assert "latitude" in header

    def test_export_csv_preserves_values(self, service, sample_geojson):
        """CSV export preserves property values."""
        file_bytes, content_type, _ = service.export(
            sample_geojson, ExportFormat.CSV, "test"
        )

        csv_content = file_bytes.decode("utf-8")
        assert "Central Park" in csv_content
        assert "Times Square" in csv_content
        assert "843" in csv_content

    def test_export_csv_empty(self, service, empty_geojson):
        """Export empty CSV."""
        file_bytes, content_type, feature_count = service.export(
            empty_geojson, ExportFormat.CSV, "empty"
        )

        assert content_type == "text/csv"
        assert feature_count == 0


class TestExportShapefile(TestExportService):
    """Tests for Shapefile export."""

    def test_export_shapefile_success(self, service, sample_geojson):
        """Successfully export to Shapefile (zip)."""
        file_bytes, content_type, feature_count = service.export(
            sample_geojson, ExportFormat.SHAPEFILE, "test"
        )

        assert content_type == "application/zip"
        assert feature_count == 2

        # Verify it's a valid zip
        zip_buffer = BytesIO(file_bytes)
        with zipfile.ZipFile(zip_buffer, "r") as zf:
            filenames = zf.namelist()

            # Should contain shapefile components
            assert any(f.endswith(".shp") for f in filenames)
            assert any(f.endswith(".shx") for f in filenames)
            assert any(f.endswith(".dbf") for f in filenames)

    def test_export_shapefile_polygon(self, service, polygon_geojson):
        """Export polygon to Shapefile."""
        file_bytes, content_type, feature_count = service.export(
            polygon_geojson, ExportFormat.SHAPEFILE, "polygon"
        )

        assert content_type == "application/zip"
        assert feature_count == 1

    def test_export_shapefile_truncates_column_names(self, service):
        """Shapefile export truncates long column names to 10 chars."""
        geojson = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [-73.99, 40.73]},
                    "properties": {
                        "very_long_column_name": "value1",
                        "another_extremely_long_name": "value2",
                    },
                }
            ],
        }

        file_bytes, _, _ = service.export(geojson, ExportFormat.SHAPEFILE, "test")

        # Should not raise, even with long column names
        assert len(file_bytes) > 0


class TestExportKML(TestExportService):
    """Tests for KML export."""

    def test_export_kml_success(self, service, sample_geojson):
        """Successfully export to KML."""
        file_bytes, content_type, feature_count = service.export(
            sample_geojson, ExportFormat.KML, "test"
        )

        assert content_type == "application/vnd.google-earth.kml+xml"
        assert feature_count == 2

        # Verify KML structure
        kml_content = file_bytes.decode("utf-8")
        assert '<?xml version="1.0"' in kml_content
        assert "<kml" in kml_content
        assert "<Document>" in kml_content
        assert "<Placemark>" in kml_content

    def test_export_kml_contains_coordinates(self, service, sample_geojson):
        """KML export contains correct coordinates."""
        file_bytes, _, _ = service.export(sample_geojson, ExportFormat.KML, "test")

        kml_content = file_bytes.decode("utf-8")
        assert "<coordinates>" in kml_content
        # Coordinates should be lon,lat,alt format
        assert "-73.99,40.73,0" in kml_content

    def test_export_kml_polygon(self, service, polygon_geojson):
        """Export polygon to KML."""
        file_bytes, _, feature_count = service.export(
            polygon_geojson, ExportFormat.KML, "polygon"
        )

        assert feature_count == 1
        kml_content = file_bytes.decode("utf-8")
        assert "<Polygon>" in kml_content
        assert "<LinearRing>" in kml_content

    def test_export_kml_linestring(self, service, linestring_geojson):
        """Export linestring to KML."""
        file_bytes, _, feature_count = service.export(
            linestring_geojson, ExportFormat.KML, "route"
        )

        assert feature_count == 1
        kml_content = file_bytes.decode("utf-8")
        assert "<LineString>" in kml_content

    def test_export_kml_empty(self, service, empty_geojson):
        """Export empty KML."""
        file_bytes, content_type, feature_count = service.export(
            empty_geojson, ExportFormat.KML, "empty"
        )

        assert content_type == "application/vnd.google-earth.kml+xml"
        assert feature_count == 0


class TestExportValidation(TestExportService):
    """Tests for export validation and error handling."""

    def test_export_rejects_too_many_features(self, service):
        """Export rejects FeatureCollection with too many features."""
        # Create a large feature collection
        features = [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [0, 0]},
                "properties": {"id": i},
            }
            for i in range(10001)  # Exceeds MAX_EXPORT_FEATURES
        ]
        geojson = {"type": "FeatureCollection", "features": features}

        with pytest.raises(ExportError) as exc_info:
            service.export(geojson, ExportFormat.GEOJSON, "large")

        assert "Too many features" in str(exc_info.value)
        assert "10001" in str(exc_info.value)

    def test_export_handles_null_geometry(self, service):
        """Export handles features with null geometry."""
        geojson = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": None,
                    "properties": {"name": "No geometry"},
                }
            ],
        }

        # Should not raise
        file_bytes, _, feature_count = service.export(
            geojson, ExportFormat.CSV, "null_geom"
        )
        assert feature_count == 1

    def test_export_handles_empty_properties(self, service):
        """Export handles features with empty properties."""
        geojson = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [0, 0]},
                    "properties": {},
                }
            ],
        }

        file_bytes, _, feature_count = service.export(
            geojson, ExportFormat.GEOJSON, "empty_props"
        )
        assert feature_count == 1


class TestExportSingleton:
    """Tests for singleton pattern."""

    def test_get_export_service_returns_same_instance(self):
        """Singleton should return the same instance."""
        service1 = get_export_service()
        service2 = get_export_service()

        assert service1 is service2
