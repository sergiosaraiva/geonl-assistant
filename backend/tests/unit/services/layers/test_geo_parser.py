"""
Tests for GeoParser service.
"""
import io
import json
import tempfile
from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import Point, Polygon

from app.services.layers.geo_parser import (
    GeoParser,
    ParseError,
    UnsupportedFormatError,
    get_geo_parser,
)


class TestGeoParser:
    """Tests for GeoParser file parsing functionality."""

    @pytest.fixture
    def parser(self):
        """Get a GeoParser instance."""
        return GeoParser()

    @pytest.fixture
    def sample_geojson(self):
        """Create a sample GeoJSON file content."""
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"name": "Point 1", "value": 100},
                    "geometry": {"type": "Point", "coordinates": [-73.9, 40.7]},
                },
                {
                    "type": "Feature",
                    "properties": {"name": "Point 2", "value": 200},
                    "geometry": {"type": "Point", "coordinates": [-73.8, 40.8]},
                },
                {
                    "type": "Feature",
                    "properties": {"name": "Point 3", "value": 300},
                    "geometry": {"type": "Point", "coordinates": [-73.7, 40.9]},
                },
            ],
        }

    @pytest.fixture
    def sample_csv_latlon(self):
        """Create a sample CSV with lat/lon columns."""
        return """name,latitude,longitude,value
Store 1,40.7128,-74.0060,100
Store 2,40.7580,-73.9855,200
Store 3,40.7484,-73.9857,300
"""

    @pytest.fixture
    def sample_csv_wkt(self):
        """Create a sample CSV with WKT geometry column."""
        return """name,geometry,value
Store 1,"POINT(-74.0060 40.7128)",100
Store 2,"POINT(-73.9855 40.7580)",200
Store 3,"POINT(-73.9857 40.7484)",300
"""

    def test_parse_geojson(self, parser, sample_geojson):
        """Test parsing GeoJSON file."""
        content = json.dumps(sample_geojson).encode()
        file = io.BytesIO(content)

        gdf = parser.parse(file, "test.geojson")

        assert len(gdf) == 3
        assert "name" in gdf.columns
        assert "value" in gdf.columns
        assert all(gdf.geometry.geom_type == "Point")
        assert gdf.crs.to_epsg() == 4326

    def test_parse_csv_with_latlon(self, parser, sample_csv_latlon):
        """Test parsing CSV with latitude/longitude columns."""
        file = io.BytesIO(sample_csv_latlon.encode())

        gdf = parser.parse(file, "test.csv")

        assert len(gdf) == 3
        assert "name" in gdf.columns
        assert all(gdf.geometry.geom_type == "Point")
        assert gdf.crs.to_epsg() == 4326

    def test_parse_csv_with_wkt(self, parser, sample_csv_wkt):
        """Test parsing CSV with WKT geometry column."""
        file = io.BytesIO(sample_csv_wkt.encode())

        gdf = parser.parse(file, "test.csv")

        assert len(gdf) == 3
        assert "name" in gdf.columns
        assert all(gdf.geometry.geom_type == "Point")

    def test_parse_json_as_geojson(self, parser, sample_geojson):
        """Test parsing .json file as GeoJSON."""
        content = json.dumps(sample_geojson).encode()
        file = io.BytesIO(content)

        gdf = parser.parse(file, "test.json")

        assert len(gdf) == 3

    def test_unsupported_format(self, parser):
        """Test that unsupported formats raise error."""
        file = io.BytesIO(b"some content")

        with pytest.raises(UnsupportedFormatError):
            parser.parse(file, "test.xyz")

    def test_csv_without_coordinates_raises_error(self, parser):
        """Test that CSV without coordinates raises error."""
        csv_content = """name,value
Item 1,100
Item 2,200
"""
        file = io.BytesIO(csv_content.encode())

        with pytest.raises(ParseError) as exc_info:
            parser.parse(file, "test.csv")

        assert "coordinate" in str(exc_info.value).lower()

    def test_empty_geojson_raises_error(self, parser):
        """Test that empty GeoJSON raises error."""
        empty_geojson = {"type": "FeatureCollection", "features": []}
        content = json.dumps(empty_geojson).encode()
        file = io.BytesIO(content)

        with pytest.raises(ParseError) as exc_info:
            parser.parse(file, "test.geojson")

        assert "no features" in str(exc_info.value).lower()


class TestGeoParserValidation:
    """Tests for geometry validation functionality."""

    @pytest.fixture
    def parser(self):
        """Get a GeoParser instance."""
        return GeoParser()

    def test_validate_removes_null_geometries(self, parser):
        """Test that null geometries are removed."""
        gdf = gpd.GeoDataFrame(
            {"name": ["A", "B", "C"]},
            geometry=[Point(0, 0), None, Point(1, 1)],
            crs="EPSG:4326",
        )

        clean_gdf, warnings = parser.validate_geometries(gdf)

        assert len(clean_gdf) == 2
        assert any("null" in w.lower() for w in warnings)

    def test_validate_removes_empty_geometries(self, parser):
        """Test that empty geometries are removed."""
        from shapely import wkt

        empty_point = wkt.loads("POINT EMPTY")
        gdf = gpd.GeoDataFrame(
            {"name": ["A", "B", "C"]},
            geometry=[Point(0, 0), empty_point, Point(1, 1)],
            crs="EPSG:4326",
        )

        clean_gdf, warnings = parser.validate_geometries(gdf)

        assert len(clean_gdf) == 2
        assert any("empty" in w.lower() for w in warnings)

    def test_validate_fixes_invalid_geometries(self, parser):
        """Test that invalid geometries are attempted to be fixed."""
        # Create a self-intersecting polygon (bowtie)
        invalid_polygon = Polygon([(0, 0), (2, 2), (0, 2), (2, 0), (0, 0)])

        gdf = gpd.GeoDataFrame(
            {"name": ["Valid", "Invalid"]},
            geometry=[Point(0, 0), invalid_polygon],
            crs="EPSG:4326",
        )

        clean_gdf, warnings = parser.validate_geometries(gdf, fix_invalid=True)

        # The invalid geometry should either be fixed or removed
        assert len(clean_gdf) >= 1
        # All remaining geometries should be valid
        assert all(clean_gdf.geometry.is_valid)


class TestGeoParserCRS:
    """Tests for CRS transformation functionality."""

    @pytest.fixture
    def parser(self):
        """Get a GeoParser instance."""
        return GeoParser(target_srid=4326)

    def test_transforms_to_target_srid(self, parser):
        """Test that data is transformed to target SRID."""
        # Create GeoDataFrame in Web Mercator (EPSG:3857)
        gdf = gpd.GeoDataFrame(
            {"name": ["Point 1"]},
            geometry=[Point(-8238310, 4970241)],  # NYC in Web Mercator
            crs="EPSG:3857",
        )

        # Create a file and parse it
        with tempfile.NamedTemporaryFile(suffix=".geojson", delete=False) as f:
            gdf.to_file(f.name, driver="GeoJSON")
            tmp_path = Path(f.name)

        transformed = parser.parse_from_path(tmp_path)
        tmp_path.unlink()

        assert transformed.crs.to_epsg() == 4326
        # Coordinates should be in degrees (roughly NYC area)
        assert -75 < transformed.geometry.iloc[0].x < -73
        assert 40 < transformed.geometry.iloc[0].y < 41

    def test_assumes_wgs84_if_no_crs(self, parser):
        """Test that data without CRS is assumed to be WGS84."""
        gdf = gpd.GeoDataFrame(
            {"name": ["Point 1"]},
            geometry=[Point(-74, 40.7)],
            crs=None,
        )

        # Manually call transform (simulating internal logic)
        result = parser._transform_crs(gdf)

        assert result.crs.to_epsg() == 4326


class TestGeoParserSingleton:
    """Tests for singleton pattern."""

    def test_get_geo_parser_returns_same_instance(self):
        """Test that get_geo_parser returns singleton."""
        p1 = get_geo_parser()
        p2 = get_geo_parser()
        assert p1 is p2
