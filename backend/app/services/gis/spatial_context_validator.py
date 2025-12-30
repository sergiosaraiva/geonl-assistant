"""
Spatial Context Validator - Security validation for user-drawn geometries.

SECURITY CRITICAL: This module validates geometry input from users to prevent:
- DoS attacks via overly complex geometries
- Invalid coordinate injection
- Malformed GeoJSON payloads
"""
import json
import logging
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class GeometryValidationResult:
    """Result of geometry validation."""
    is_valid: bool
    error: str | None = None
    sanitized_geometry: dict | None = None


class SpatialContextValidator:
    """
    Validates and sanitizes spatial context from frontend map interactions.

    Security Constraints:
    - Max 1000 vertices for polygons (DoS prevention)
    - Max 100km radius for circles
    - Valid coordinate bounds (-180 to 180 lng, -90 to 90 lat)
    - Max 100 selected features
    - Geometry must be valid GeoJSON structure
    """

    MAX_POLYGON_VERTICES = 1000
    MAX_CIRCLE_RADIUS_METERS = 100000  # 100km
    VALID_LNG_RANGE = (-180.0, 180.0)
    VALID_LAT_RANGE = (-90.0, 90.0)
    MAX_SELECTED_FEATURES = 100
    MAX_COORDINATE_PRECISION = 8  # Decimal places

    def validate_drawn_geometry(
        self,
        geometry: dict | Any,
    ) -> GeometryValidationResult:
        """
        Validate a drawn geometry from the frontend.

        Args:
            geometry: DrawnGeometry object or dict with type, coordinates, etc.

        Returns:
            GeometryValidationResult with validation status and sanitized geometry
        """
        try:
            # Handle Pydantic models or dicts
            if hasattr(geometry, "model_dump"):
                geom_dict = geometry.model_dump()
            elif hasattr(geometry, "dict"):
                geom_dict = geometry.dict()
            elif isinstance(geometry, dict):
                geom_dict = geometry
            else:
                return GeometryValidationResult(
                    is_valid=False,
                    error="Invalid geometry format"
                )

            geom_type = geom_dict.get("type")

            if geom_type == "Circle":
                return self._validate_circle(geom_dict)
            elif geom_type == "Polygon":
                return self._validate_polygon(geom_dict)
            elif geom_type == "Point":
                return self._validate_point(geom_dict)
            else:
                return GeometryValidationResult(
                    is_valid=False,
                    error=f"Unsupported geometry type: {geom_type}"
                )

        except Exception as e:
            logger.warning(f"Geometry validation error: {e}")
            return GeometryValidationResult(
                is_valid=False,
                error="Geometry validation failed"
            )

    def _validate_circle(self, geom: dict) -> GeometryValidationResult:
        """Validate a Circle geometry."""
        center = geom.get("center")
        radius = geom.get("radius_meters")

        if not center:
            return GeometryValidationResult(
                is_valid=False,
                error="Circle requires center coordinates"
            )

        if not isinstance(center, (list, tuple)) or len(center) != 2:
            return GeometryValidationResult(
                is_valid=False,
                error="Center must be [lng, lat] array"
            )

        lng, lat = center

        # Validate coordinate bounds
        if not self._is_valid_lng(lng):
            return GeometryValidationResult(
                is_valid=False,
                error=f"Longitude {lng} out of range [-180, 180]"
            )

        if not self._is_valid_lat(lat):
            return GeometryValidationResult(
                is_valid=False,
                error=f"Latitude {lat} out of range [-90, 90]"
            )

        # Validate radius
        if radius is None or radius <= 0:
            return GeometryValidationResult(
                is_valid=False,
                error="Circle requires positive radius_meters"
            )

        if radius > self.MAX_CIRCLE_RADIUS_METERS:
            return GeometryValidationResult(
                is_valid=False,
                error=f"Circle radius {radius}m exceeds maximum {self.MAX_CIRCLE_RADIUS_METERS}m"
            )

        # Return sanitized geometry
        return GeometryValidationResult(
            is_valid=True,
            sanitized_geometry={
                "type": "Circle",
                "center": [
                    round(lng, self.MAX_COORDINATE_PRECISION),
                    round(lat, self.MAX_COORDINATE_PRECISION),
                ],
                "radius_meters": float(radius),
            }
        )

    def _validate_polygon(self, geom: dict) -> GeometryValidationResult:
        """Validate a Polygon geometry."""
        coordinates = geom.get("coordinates")

        if not coordinates:
            return GeometryValidationResult(
                is_valid=False,
                error="Polygon requires coordinates"
            )

        if not isinstance(coordinates, list):
            return GeometryValidationResult(
                is_valid=False,
                error="Coordinates must be an array"
            )

        # GeoJSON polygon: [[ring1], [ring2], ...]
        # ring: [[lng, lat], [lng, lat], ...]
        if not coordinates or not isinstance(coordinates[0], list):
            return GeometryValidationResult(
                is_valid=False,
                error="Invalid polygon coordinate structure"
            )

        # Count total vertices
        total_vertices = sum(
            len(ring) if isinstance(ring, list) else 0
            for ring in coordinates
        )

        if total_vertices > self.MAX_POLYGON_VERTICES:
            return GeometryValidationResult(
                is_valid=False,
                error=f"Polygon has {total_vertices} vertices, max is {self.MAX_POLYGON_VERTICES}"
            )

        # Validate each ring
        sanitized_coordinates = []
        for ring_idx, ring in enumerate(coordinates):
            if not isinstance(ring, list):
                return GeometryValidationResult(
                    is_valid=False,
                    error=f"Ring {ring_idx} is not an array"
                )

            # Minimum 4 points for a valid polygon ring (closed)
            if len(ring) < 4:
                return GeometryValidationResult(
                    is_valid=False,
                    error=f"Ring {ring_idx} has too few vertices (min 4)"
                )

            sanitized_ring = []
            for coord_idx, coord in enumerate(ring):
                if not isinstance(coord, (list, tuple)) or len(coord) < 2:
                    return GeometryValidationResult(
                        is_valid=False,
                        error=f"Invalid coordinate at ring {ring_idx}, position {coord_idx}"
                    )

                lng, lat = coord[0], coord[1]

                if not self._is_valid_lng(lng):
                    return GeometryValidationResult(
                        is_valid=False,
                        error=f"Longitude {lng} out of range at ring {ring_idx}, position {coord_idx}"
                    )

                if not self._is_valid_lat(lat):
                    return GeometryValidationResult(
                        is_valid=False,
                        error=f"Latitude {lat} out of range at ring {ring_idx}, position {coord_idx}"
                    )

                sanitized_ring.append([
                    round(float(lng), self.MAX_COORDINATE_PRECISION),
                    round(float(lat), self.MAX_COORDINATE_PRECISION),
                ])

            sanitized_coordinates.append(sanitized_ring)

        return GeometryValidationResult(
            is_valid=True,
            sanitized_geometry={
                "type": "Polygon",
                "coordinates": sanitized_coordinates,
            }
        )

    def _validate_point(self, geom: dict) -> GeometryValidationResult:
        """Validate a Point geometry."""
        coordinates = geom.get("coordinates")

        if not coordinates:
            return GeometryValidationResult(
                is_valid=False,
                error="Point requires coordinates"
            )

        if not isinstance(coordinates, (list, tuple)) or len(coordinates) < 2:
            return GeometryValidationResult(
                is_valid=False,
                error="Point coordinates must be [lng, lat]"
            )

        lng, lat = coordinates[0], coordinates[1]

        if not self._is_valid_lng(lng):
            return GeometryValidationResult(
                is_valid=False,
                error=f"Longitude {lng} out of range [-180, 180]"
            )

        if not self._is_valid_lat(lat):
            return GeometryValidationResult(
                is_valid=False,
                error=f"Latitude {lat} out of range [-90, 90]"
            )

        return GeometryValidationResult(
            is_valid=True,
            sanitized_geometry={
                "type": "Point",
                "coordinates": [
                    round(float(lng), self.MAX_COORDINATE_PRECISION),
                    round(float(lat), self.MAX_COORDINATE_PRECISION),
                ],
            }
        )

    def validate_selected_features(
        self,
        features: list[Any],
    ) -> GeometryValidationResult:
        """
        Validate a list of selected features.

        Args:
            features: List of SelectedFeature objects or dicts

        Returns:
            GeometryValidationResult with validation status
        """
        if not features:
            return GeometryValidationResult(is_valid=True)

        if len(features) > self.MAX_SELECTED_FEATURES:
            return GeometryValidationResult(
                is_valid=False,
                error=f"Too many selected features ({len(features)}), max is {self.MAX_SELECTED_FEATURES}"
            )

        for i, feature in enumerate(features):
            # Handle Pydantic models
            if hasattr(feature, "model_dump"):
                feature = feature.model_dump()
            elif hasattr(feature, "dict"):
                feature = feature.dict()

            # Validate layer_name (prevent SQL injection via layer names)
            layer_name = feature.get("layer_name", "")
            if not self._is_valid_layer_name(layer_name):
                return GeometryValidationResult(
                    is_valid=False,
                    error=f"Invalid layer name at feature {i}: {layer_name}"
                )

            # Validate geometry if present
            geometry = feature.get("geometry")
            if geometry:
                geom_type = geometry.get("type")
                if geom_type not in ("Point", "MultiPoint", "LineString", "MultiLineString",
                                     "Polygon", "MultiPolygon", "GeometryCollection"):
                    return GeometryValidationResult(
                        is_valid=False,
                        error=f"Invalid geometry type at feature {i}: {geom_type}"
                    )

        return GeometryValidationResult(is_valid=True)

    def _is_valid_lng(self, lng: Any) -> bool:
        """Check if longitude is valid."""
        try:
            lng_float = float(lng)
            return self.VALID_LNG_RANGE[0] <= lng_float <= self.VALID_LNG_RANGE[1]
        except (TypeError, ValueError):
            return False

    def _is_valid_lat(self, lat: Any) -> bool:
        """Check if latitude is valid."""
        try:
            lat_float = float(lat)
            return self.VALID_LAT_RANGE[0] <= lat_float <= self.VALID_LAT_RANGE[1]
        except (TypeError, ValueError):
            return False

    def _is_valid_layer_name(self, name: str) -> bool:
        """
        Validate layer name to prevent SQL injection.
        Layer names should match pattern: geo_* (alphanumeric and underscore only)
        """
        if not name or not isinstance(name, str):
            return False

        if len(name) > 100:
            return False

        # Must start with geo_ and contain only alphanumeric + underscore
        import re
        return bool(re.match(r'^geo_[a-z0-9_]+$', name.lower()))

    def to_geojson(self, geometry: dict) -> str:
        """
        Convert validated geometry to GeoJSON string for PostGIS.

        For Circle type, this converts to a representation that can be
        used with ST_Buffer or ST_DWithin.

        Args:
            geometry: Sanitized geometry dict

        Returns:
            GeoJSON string
        """
        geom_type = geometry.get("type")

        if geom_type == "Circle":
            # Convert circle center to Point for use with ST_DWithin
            return json.dumps({
                "type": "Point",
                "coordinates": geometry["center"],
            })
        else:
            # Standard GeoJSON
            return json.dumps(geometry)


def get_spatial_context_validator() -> SpatialContextValidator:
    """Get or create the spatial context validator."""
    return SpatialContextValidator()
