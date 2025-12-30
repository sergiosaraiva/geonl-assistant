"""
Tests for SchemaDiscovery service.
"""
import pandas as pd
import pytest
from geopandas import GeoDataFrame
from shapely.geometry import LineString, Point, Polygon

from app.schemas.layers import ColumnType, GeometryType
from app.services.layers.schema_discovery import SchemaDiscovery, get_schema_discovery


class TestSchemaDiscovery:
    """Tests for schema discovery functionality."""

    @pytest.fixture
    def discovery(self):
        """Get a SchemaDiscovery instance."""
        return SchemaDiscovery()

    @pytest.fixture
    def sample_point_gdf(self):
        """Create a sample GeoDataFrame with points."""
        return GeoDataFrame(
            {
                "name": ["Store A", "Store B", "Store C"],
                "revenue": [100000.50, 200000.75, 150000.25],
                "employees": [10, 25, 15],
                "is_open": [True, True, False],
                "opening_date": pd.to_datetime(["2020-01-01", "2021-06-15", "2022-03-20"]),
            },
            geometry=[
                Point(-74.006, 40.7128),
                Point(-73.9855, 40.758),
                Point(-73.9857, 40.7484),
            ],
            crs="EPSG:4326",
        )

    @pytest.fixture
    def sample_polygon_gdf(self):
        """Create a sample GeoDataFrame with polygons."""
        return GeoDataFrame(
            {
                "name": ["Area 1", "Area 2"],
                "population": [50000, 75000],
            },
            geometry=[
                Polygon([(-74, 40.7), (-73.9, 40.7), (-73.9, 40.8), (-74, 40.8), (-74, 40.7)]),
                Polygon([(-73.9, 40.7), (-73.8, 40.7), (-73.8, 40.8), (-73.9, 40.8), (-73.9, 40.7)]),
            ],
            crs="EPSG:4326",
        )

    def test_discover_schema_returns_columns(self, discovery, sample_point_gdf):
        """Test that discover_schema returns column info."""
        columns = discovery.discover_schema(sample_point_gdf)

        assert len(columns) == 5  # name, revenue, employees, is_open, opening_date
        column_names = [c.name for c in columns]
        assert "name" in column_names
        assert "revenue" in column_names
        assert "employees" in column_names

    def test_discover_schema_excludes_geometry(self, discovery, sample_point_gdf):
        """Test that geometry column is excluded from schema."""
        columns = discovery.discover_schema(sample_point_gdf)

        column_names = [c.name for c in columns]
        assert "geometry" not in column_names

    def test_infers_string_type(self, discovery, sample_point_gdf):
        """Test that string columns are detected."""
        columns = discovery.discover_schema(sample_point_gdf)

        name_col = next(c for c in columns if c.name == "name")
        assert name_col.type == ColumnType.STRING

    def test_infers_float_type(self, discovery, sample_point_gdf):
        """Test that float columns are detected."""
        columns = discovery.discover_schema(sample_point_gdf)

        revenue_col = next(c for c in columns if c.name == "revenue")
        assert revenue_col.type == ColumnType.FLOAT

    def test_infers_integer_type(self, discovery, sample_point_gdf):
        """Test that integer columns are detected."""
        columns = discovery.discover_schema(sample_point_gdf)

        employees_col = next(c for c in columns if c.name == "employees")
        assert employees_col.type == ColumnType.INTEGER

    def test_infers_boolean_type(self, discovery, sample_point_gdf):
        """Test that boolean columns are detected."""
        columns = discovery.discover_schema(sample_point_gdf)

        is_open_col = next(c for c in columns if c.name == "is_open")
        assert is_open_col.type == ColumnType.BOOLEAN

    def test_infers_datetime_type(self, discovery, sample_point_gdf):
        """Test that datetime columns are detected."""
        columns = discovery.discover_schema(sample_point_gdf)

        date_col = next(c for c in columns if c.name == "opening_date")
        assert date_col.type == ColumnType.DATETIME

    def test_detects_nullable_columns(self, discovery):
        """Test that nullable columns are detected."""
        gdf = GeoDataFrame(
            {
                "with_nulls": ["A", None, "C"],
                "no_nulls": ["X", "Y", "Z"],
            },
            geometry=[Point(0, 0), Point(1, 1), Point(2, 2)],
            crs="EPSG:4326",
        )

        columns = discovery.discover_schema(gdf)

        with_nulls_col = next(c for c in columns if c.name == "with_nulls")
        no_nulls_col = next(c for c in columns if c.name == "no_nulls")

        assert with_nulls_col.nullable is True
        assert no_nulls_col.nullable is False

    def test_provides_sample_values(self, discovery, sample_point_gdf):
        """Test that sample values are provided."""
        columns = discovery.discover_schema(sample_point_gdf)

        name_col = next(c for c in columns if c.name == "name")
        assert len(name_col.sample_values) > 0
        assert "Store A" in name_col.sample_values or "Store B" in name_col.sample_values


class TestGeometryTypeDetection:
    """Tests for geometry type detection."""

    @pytest.fixture
    def discovery(self):
        """Get a SchemaDiscovery instance."""
        return SchemaDiscovery()

    def test_detect_point_geometry(self, discovery):
        """Test Point geometry detection."""
        gdf = GeoDataFrame(
            {"name": ["A", "B"]},
            geometry=[Point(0, 0), Point(1, 1)],
            crs="EPSG:4326",
        )

        geom_type = discovery.detect_geometry_type(gdf)
        assert geom_type == GeometryType.POINT

    def test_detect_polygon_geometry(self, discovery):
        """Test Polygon geometry detection."""
        gdf = GeoDataFrame(
            {"name": ["A"]},
            geometry=[Polygon([(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)])],
            crs="EPSG:4326",
        )

        geom_type = discovery.detect_geometry_type(gdf)
        assert geom_type == GeometryType.POLYGON

    def test_detect_linestring_geometry(self, discovery):
        """Test LineString geometry detection."""
        gdf = GeoDataFrame(
            {"name": ["A"]},
            geometry=[LineString([(0, 0), (1, 1), (2, 0)])],
            crs="EPSG:4326",
        )

        geom_type = discovery.detect_geometry_type(gdf)
        assert geom_type == GeometryType.LINESTRING

    def test_detect_dominant_geometry_type(self, discovery):
        """Test that most common geometry type is detected."""
        gdf = GeoDataFrame(
            {"name": ["A", "B", "C", "D"]},
            geometry=[
                Point(0, 0),
                Point(1, 1),
                Point(2, 2),
                Polygon([(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)]),
            ],
            crs="EPSG:4326",
        )

        geom_type = discovery.detect_geometry_type(gdf)
        assert geom_type == GeometryType.POINT  # 3 points vs 1 polygon


class TestBoundsCalculation:
    """Tests for bounding box calculation."""

    @pytest.fixture
    def discovery(self):
        """Get a SchemaDiscovery instance."""
        return SchemaDiscovery()

    def test_calculate_bounds(self, discovery):
        """Test bounding box calculation."""
        gdf = GeoDataFrame(
            {"name": ["A", "B", "C"]},
            geometry=[
                Point(-74.0, 40.0),
                Point(-73.0, 41.0),
                Point(-73.5, 40.5),
            ],
            crs="EPSG:4326",
        )

        bounds = discovery.calculate_bounds(gdf)

        assert bounds is not None
        assert bounds.minx == -74.0
        assert bounds.miny == 40.0
        assert bounds.maxx == -73.0
        assert bounds.maxy == 41.0

    def test_calculate_bounds_empty_gdf(self, discovery):
        """Test bounds calculation with empty GeoDataFrame."""
        gdf = GeoDataFrame({"name": []}, geometry=[], crs="EPSG:4326")

        bounds = discovery.calculate_bounds(gdf)

        assert bounds is None


class TestSpecialColumnDetection:
    """Tests for special column detection (lat/lon)."""

    @pytest.fixture
    def discovery(self):
        """Get a SchemaDiscovery instance."""
        return SchemaDiscovery()

    def test_detect_latitude_column(self, discovery):
        """Test latitude column detection."""
        gdf = GeoDataFrame(
            {
                "latitude": [40.7, 40.8, 40.9],
                "longitude": [-74.0, -73.9, -73.8],
            },
            geometry=[Point(0, 0), Point(0, 0), Point(0, 0)],
            crs="EPSG:4326",
        )

        columns = discovery.discover_schema(gdf)

        lat_col = next(c for c in columns if c.name == "latitude")
        assert lat_col.detected_as == "latitude"

    def test_detect_longitude_column(self, discovery):
        """Test longitude column detection."""
        gdf = GeoDataFrame(
            {
                "lat": [40.7, 40.8, 40.9],
                "lon": [-74.0, -73.9, -73.8],
            },
            geometry=[Point(0, 0), Point(0, 0), Point(0, 0)],
            crs="EPSG:4326",
        )

        columns = discovery.discover_schema(gdf)

        lon_col = next(c for c in columns if c.name == "lon")
        assert lon_col.detected_as == "longitude"

    def test_non_coordinate_column_not_detected(self, discovery):
        """Test that non-coordinate columns aren't mislabeled."""
        gdf = GeoDataFrame(
            {
                "latitude": [1000, 2000, 3000],  # Out of lat range
                "population": [50000, 75000, 100000],
            },
            geometry=[Point(0, 0), Point(0, 0), Point(0, 0)],
            crs="EPSG:4326",
        )

        columns = discovery.discover_schema(gdf)

        lat_col = next(c for c in columns if c.name == "latitude")
        # Values are out of latitude range, so shouldn't be detected as latitude
        assert lat_col.detected_as is None


class TestSchemaDiscoverySingleton:
    """Tests for singleton pattern."""

    def test_get_schema_discovery_returns_same_instance(self):
        """Test that get_schema_discovery returns singleton."""
        sd1 = get_schema_discovery()
        sd2 = get_schema_discovery()
        assert sd1 is sd2
