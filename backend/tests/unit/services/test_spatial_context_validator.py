"""
Unit tests for SpatialContextValidator.

Tests validation of user-drawn geometries and selected features
for the visual query builder feature.
"""

import pytest

from app.services.gis.spatial_context_validator import (
    SpatialContextValidator,
    GeometryValidationResult,
)


class TestSpatialContextValidator:
    """Tests for SpatialContextValidator class."""

    def setup_method(self):
        """Set up test fixtures."""
        self.validator = SpatialContextValidator()

    # ==========================================================================
    # Test: Valid Polygon Validation
    # ==========================================================================

    def test_valid_simple_polygon(self):
        """Test that a simple valid polygon passes validation."""
        geometry = {
            "type": "Polygon",
            "coordinates": [
                [
                    [-73.97, 40.77],
                    [-73.98, 40.77],
                    [-73.98, 40.76],
                    [-73.97, 40.76],
                    [-73.97, 40.77],  # Closing coordinate
                ]
            ],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is True
        assert result.error is None
        assert result.sanitized_geometry is not None
        assert result.sanitized_geometry["type"] == "Polygon"

    def test_valid_polygon_with_many_vertices(self):
        """Test polygon with many vertices (but under limit)."""
        import math

        vertices = []
        for i in range(100):
            angle = 2 * math.pi * i / 100
            lng = -73.97 + 0.01 * math.cos(angle)
            lat = 40.77 + 0.01 * math.sin(angle)
            vertices.append([lng, lat])
        vertices.append(vertices[0])  # Close the polygon

        geometry = {
            "type": "Polygon",
            "coordinates": [vertices],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is True

    # ==========================================================================
    # Test: Invalid Polygon Validation
    # ==========================================================================

    def test_polygon_exceeds_max_vertices(self):
        """Test that polygon with too many vertices is rejected."""
        import math

        vertices = []
        for i in range(1100):
            angle = 2 * math.pi * i / 1100
            lng = -73.97 + 0.01 * math.cos(angle)
            lat = 40.77 + 0.01 * math.sin(angle)
            vertices.append([lng, lat])
        vertices.append(vertices[0])

        geometry = {
            "type": "Polygon",
            "coordinates": [vertices],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is False
        assert "vertices" in result.error.lower()
        assert "1000" in result.error

    def test_polygon_with_invalid_longitude(self):
        """Test that polygon with out-of-bounds longitude is rejected."""
        geometry = {
            "type": "Polygon",
            "coordinates": [
                [
                    [-200.0, 40.77],  # Invalid longitude
                    [-73.98, 40.77],
                    [-73.98, 40.76],
                    [-73.97, 40.76],
                    [-200.0, 40.77],
                ]
            ],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is False
        assert "longitude" in result.error.lower() or "out of range" in result.error.lower()

    def test_polygon_with_invalid_latitude(self):
        """Test that polygon with out-of-bounds latitude is rejected."""
        geometry = {
            "type": "Polygon",
            "coordinates": [
                [
                    [-73.97, 100.0],  # Invalid latitude
                    [-73.98, 40.77],
                    [-73.98, 40.76],
                    [-73.97, 40.76],
                    [-73.97, 100.0],
                ]
            ],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is False
        assert "latitude" in result.error.lower() or "out of range" in result.error.lower()

    def test_polygon_with_empty_coordinates(self):
        """Test that polygon with empty coordinates is rejected."""
        geometry = {
            "type": "Polygon",
            "coordinates": [],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is False
        assert "coordinates" in result.error.lower()

    def test_polygon_with_too_few_vertices(self):
        """Test that polygon with fewer than 4 vertices is rejected."""
        geometry = {
            "type": "Polygon",
            "coordinates": [
                [
                    [-73.97, 40.77],
                    [-73.98, 40.76],
                    [-73.97, 40.77],  # Only 3 points
                ]
            ],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is False
        assert "few" in result.error.lower() or "min" in result.error.lower()

    # ==========================================================================
    # Test: Circle Validation
    # ==========================================================================

    def test_valid_circle(self):
        """Test that a valid circle passes validation."""
        geometry = {
            "type": "Circle",
            "coordinates": [[-73.97, 40.77]],
            "radius_meters": 1000,
            "center": [-73.97, 40.77],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is True
        assert result.sanitized_geometry is not None
        assert result.sanitized_geometry["type"] == "Circle"
        assert result.sanitized_geometry["radius_meters"] == 1000.0

    def test_circle_exceeds_max_radius(self):
        """Test that circle with excessive radius is rejected."""
        geometry = {
            "type": "Circle",
            "coordinates": [[-73.97, 40.77]],
            "radius_meters": 150000,  # 150km, exceeds 100km limit
            "center": [-73.97, 40.77],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is False
        assert "radius" in result.error.lower()
        assert "100000" in result.error

    def test_circle_with_zero_radius(self):
        """Test that circle with zero radius is rejected."""
        geometry = {
            "type": "Circle",
            "coordinates": [[-73.97, 40.77]],
            "radius_meters": 0,
            "center": [-73.97, 40.77],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is False
        assert "radius" in result.error.lower()

    def test_circle_with_negative_radius(self):
        """Test that circle with negative radius is rejected."""
        geometry = {
            "type": "Circle",
            "coordinates": [[-73.97, 40.77]],
            "radius_meters": -500,
            "center": [-73.97, 40.77],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is False
        assert "radius" in result.error.lower()

    def test_circle_missing_center(self):
        """Test that circle without center is rejected."""
        geometry = {
            "type": "Circle",
            "coordinates": [[-73.97, 40.77]],
            "radius_meters": 1000,
            # center is missing
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is False
        assert "center" in result.error.lower()

    def test_circle_missing_radius(self):
        """Test that circle without radius is rejected."""
        geometry = {
            "type": "Circle",
            "coordinates": [[-73.97, 40.77]],
            "center": [-73.97, 40.77],
            # radius_meters is missing
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is False
        assert "radius" in result.error.lower()

    def test_circle_invalid_center_longitude(self):
        """Test that circle with invalid center longitude is rejected."""
        geometry = {
            "type": "Circle",
            "coordinates": [[-200.0, 40.77]],
            "radius_meters": 1000,
            "center": [-200.0, 40.77],  # Invalid longitude
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is False
        assert "longitude" in result.error.lower() or "out of range" in result.error.lower()

    def test_circle_invalid_center_latitude(self):
        """Test that circle with invalid center latitude is rejected."""
        geometry = {
            "type": "Circle",
            "coordinates": [[-73.97, 100.0]],
            "radius_meters": 1000,
            "center": [-73.97, 100.0],  # Invalid latitude
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is False
        assert "latitude" in result.error.lower() or "out of range" in result.error.lower()

    # ==========================================================================
    # Test: Point Validation
    # ==========================================================================

    def test_valid_point(self):
        """Test that a valid point passes validation."""
        geometry = {
            "type": "Point",
            "coordinates": [-73.97, 40.77],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is True
        assert result.sanitized_geometry is not None
        assert result.sanitized_geometry["type"] == "Point"

    def test_point_with_invalid_coordinates(self):
        """Test that point with invalid coordinates is rejected."""
        geometry = {
            "type": "Point",
            "coordinates": [-200.0, 40.77],  # Invalid longitude
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is False

    def test_point_with_missing_coordinates(self):
        """Test that point without coordinates is rejected."""
        geometry = {
            "type": "Point",
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is False
        assert "coordinates" in result.error.lower()

    # ==========================================================================
    # Test: Selected Features Validation
    # ==========================================================================

    def test_valid_selected_features(self):
        """Test that valid selected features pass validation."""
        features = [
            {
                "layer_name": "geo_parks",
                "feature_id": 1,
                "geometry": {"type": "Point", "coordinates": [-73.97, 40.77]},
            },
            {
                "layer_name": "geo_restaurants",
                "feature_id": 2,
                "geometry": {"type": "Point", "coordinates": [-73.98, 40.76]},
            },
        ]

        result = self.validator.validate_selected_features(features)

        assert result.is_valid is True

    def test_empty_selected_features(self):
        """Test that empty features list is valid."""
        result = self.validator.validate_selected_features([])

        assert result.is_valid is True

    def test_selected_features_exceeds_max(self):
        """Test that too many selected features is rejected."""
        features = [
            {
                "layer_name": "geo_parks",
                "feature_id": i,
            }
            for i in range(150)  # Exceeds max of 100
        ]

        result = self.validator.validate_selected_features(features)

        assert result.is_valid is False
        assert "100" in result.error
        assert "150" in result.error or "features" in result.error.lower()

    def test_selected_feature_invalid_layer_name(self):
        """Test that selected feature with invalid layer name is rejected."""
        features = [
            {
                "layer_name": "invalid; DROP TABLE users;--",  # SQL injection attempt
                "feature_id": 1,
            },
        ]

        result = self.validator.validate_selected_features(features)

        assert result.is_valid is False
        assert "layer" in result.error.lower()

    def test_selected_feature_empty_layer_name(self):
        """Test that selected feature with empty layer name is rejected."""
        features = [
            {
                "layer_name": "",
                "feature_id": 1,
            },
        ]

        result = self.validator.validate_selected_features(features)

        assert result.is_valid is False
        assert "layer" in result.error.lower()

    def test_selected_feature_layer_name_missing_geo_prefix(self):
        """Test that layer name without geo_ prefix is rejected."""
        features = [
            {
                "layer_name": "parks",  # Missing geo_ prefix
                "feature_id": 1,
            },
        ]

        result = self.validator.validate_selected_features(features)

        assert result.is_valid is False

    def test_selected_feature_with_invalid_geometry_type(self):
        """Test that feature with invalid geometry type is rejected."""
        features = [
            {
                "layer_name": "geo_parks",
                "feature_id": 1,
                "geometry": {"type": "InvalidType", "coordinates": [0, 0]},
            },
        ]

        result = self.validator.validate_selected_features(features)

        assert result.is_valid is False
        assert "geometry type" in result.error.lower()

    def test_selected_feature_without_geometry(self):
        """Test that feature without geometry is valid (geometry is optional)."""
        features = [
            {
                "layer_name": "geo_parks",
                "feature_id": 1,
                # No geometry
            },
        ]

        result = self.validator.validate_selected_features(features)

        assert result.is_valid is True

    # ==========================================================================
    # Test: GeoJSON Conversion
    # ==========================================================================

    def test_polygon_to_geojson(self):
        """Test converting polygon to GeoJSON format."""
        sanitized_geometry = {
            "type": "Polygon",
            "coordinates": [
                [
                    [-73.97, 40.77],
                    [-73.98, 40.77],
                    [-73.98, 40.76],
                    [-73.97, 40.76],
                    [-73.97, 40.77],
                ]
            ],
        }

        geojson_str = self.validator.to_geojson(sanitized_geometry)

        import json
        geojson = json.loads(geojson_str)
        assert geojson["type"] == "Polygon"
        assert geojson["coordinates"] == sanitized_geometry["coordinates"]

    def test_circle_to_geojson_point(self):
        """Test converting circle to GeoJSON Point format."""
        sanitized_geometry = {
            "type": "Circle",
            "center": [-73.97, 40.77],
            "radius_meters": 1000,
        }

        geojson_str = self.validator.to_geojson(sanitized_geometry)

        import json
        geojson = json.loads(geojson_str)
        # Circle is converted to Point for GeoJSON
        assert geojson["type"] == "Point"
        assert geojson["coordinates"] == [-73.97, 40.77]

    def test_point_to_geojson(self):
        """Test converting point to GeoJSON format."""
        sanitized_geometry = {
            "type": "Point",
            "coordinates": [-73.97, 40.77],
        }

        geojson_str = self.validator.to_geojson(sanitized_geometry)

        import json
        geojson = json.loads(geojson_str)
        assert geojson["type"] == "Point"
        assert geojson["coordinates"] == [-73.97, 40.77]

    # ==========================================================================
    # Test: Unsupported Types
    # ==========================================================================

    def test_unsupported_geometry_type(self):
        """Test that unsupported geometry type is rejected."""
        geometry = {
            "type": "LineString",  # Not supported in drawn geometry
            "coordinates": [[-73.97, 40.77], [-73.98, 40.76]],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is False
        assert "unsupported" in result.error.lower()

    def test_invalid_geometry_format(self):
        """Test that non-dict geometry is rejected."""
        result = self.validator.validate_drawn_geometry("not a geometry")

        assert result.is_valid is False
        assert "format" in result.error.lower()


class TestSpatialContextValidatorEdgeCases:
    """Edge case tests for SpatialContextValidator."""

    def setup_method(self):
        """Set up test fixtures."""
        self.validator = SpatialContextValidator()

    def test_polygon_at_boundary_coordinates(self):
        """Test polygon at valid boundary coordinates."""
        geometry = {
            "type": "Polygon",
            "coordinates": [
                [
                    [180.0, 90.0],
                    [-180.0, 90.0],
                    [-180.0, -90.0],
                    [180.0, -90.0],
                    [180.0, 90.0],
                ]
            ],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is True

    def test_polygon_just_over_boundary_longitude(self):
        """Test polygon slightly over longitude boundary."""
        geometry = {
            "type": "Polygon",
            "coordinates": [
                [
                    [180.01, 40.0],  # Just over boundary
                    [-73.0, 40.0],
                    [-73.0, 41.0],
                    [-73.5, 41.0],
                    [180.01, 40.0],
                ]
            ],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is False

    def test_circle_at_exact_max_radius(self):
        """Test circle at exactly the maximum radius."""
        geometry = {
            "type": "Circle",
            "coordinates": [[-73.97, 40.77]],
            "radius_meters": 100000,  # Exactly 100km
            "center": [-73.97, 40.77],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is True

    def test_circle_just_over_max_radius(self):
        """Test circle just over the maximum radius."""
        geometry = {
            "type": "Circle",
            "coordinates": [[-73.97, 40.77]],
            "radius_meters": 100001,  # Just over 100km
            "center": [-73.97, 40.77],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is False

    def test_selected_features_at_max_count(self):
        """Test exactly the maximum number of selected features."""
        features = [
            {
                "layer_name": "geo_parks",
                "feature_id": i,
            }
            for i in range(100)  # Exactly at limit
        ]

        result = self.validator.validate_selected_features(features)

        assert result.is_valid is True

    def test_layer_name_with_underscore(self):
        """Test that layer names with underscores are valid."""
        features = [
            {
                "layer_name": "geo_user_abc12345_my_stores",
                "feature_id": 1,
            },
        ]

        result = self.validator.validate_selected_features(features)

        assert result.is_valid is True

    def test_layer_name_with_numbers(self):
        """Test that layer names with numbers are valid."""
        features = [
            {
                "layer_name": "geo_layer123",
                "feature_id": 1,
            },
        ]

        result = self.validator.validate_selected_features(features)

        assert result.is_valid is True

    def test_coordinate_precision_sanitization(self):
        """Test that coordinates are rounded to max precision."""
        geometry = {
            "type": "Point",
            "coordinates": [-73.9712345678901234, 40.7712345678901234],  # Too many decimals
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is True
        # Should be rounded to 8 decimal places
        lng, lat = result.sanitized_geometry["coordinates"]
        assert len(str(lng).split(".")[-1]) <= 8
        assert len(str(lat).split(".")[-1]) <= 8

    def test_polygon_ring_not_closed(self):
        """Test polygon where first and last coordinates differ (still valid if 4+ points)."""
        geometry = {
            "type": "Polygon",
            "coordinates": [
                [
                    [-73.97, 40.77],
                    [-73.98, 40.77],
                    [-73.98, 40.76],
                    [-73.97, 40.76],
                    # Not explicitly closed, but that's ok for the validator
                ]
            ],
        }

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is True


class TestSpatialContextValidatorWithPydanticModels:
    """Tests for validation with Pydantic model inputs."""

    def setup_method(self):
        """Set up test fixtures."""
        self.validator = SpatialContextValidator()

    def test_validate_pydantic_drawn_geometry(self):
        """Test validation accepts Pydantic DrawnGeometry model."""
        from app.schemas.query import DrawnGeometry

        geometry = DrawnGeometry(
            type="Polygon",
            coordinates=[
                [
                    [-73.97, 40.77],
                    [-73.98, 40.77],
                    [-73.98, 40.76],
                    [-73.97, 40.76],
                    [-73.97, 40.77],
                ]
            ],
        )

        result = self.validator.validate_drawn_geometry(geometry)

        assert result.is_valid is True

    def test_validate_pydantic_selected_feature(self):
        """Test validation accepts Pydantic SelectedFeature model."""
        from app.schemas.query import SelectedFeature

        features = [
            SelectedFeature(
                layer_name="geo_parks",
                feature_id=1,
                geometry={"type": "Point", "coordinates": [-73.97, 40.77]},
            ),
        ]

        result = self.validator.validate_selected_features(features)

        assert result.is_valid is True
