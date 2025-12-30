"""
Export service - Convert GeoJSON to various formats.

Supports: GeoJSON, CSV, Shapefile, KML
"""
import io
import json
import logging
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import geopandas as gpd
from shapely.geometry import shape

from app.schemas.export import ExportFormat

logger = logging.getLogger(__name__)

# Maximum features to export (prevent DoS)
MAX_EXPORT_FEATURES = 10000


class ExportError(Exception):
    """Export operation failed."""

    pass


class ExportService:
    """Service for exporting GeoJSON to various formats."""

    def export(
        self,
        geojson: dict[str, Any],
        export_format: ExportFormat,
        filename: str = "export",
    ) -> tuple[bytes, str, int]:
        """
        Export GeoJSON to the specified format.

        Args:
            geojson: GeoJSON FeatureCollection
            export_format: Target format
            filename: Base filename (without extension)

        Returns:
            Tuple of (file_bytes, content_type, feature_count)

        Raises:
            ExportError: If export fails
        """
        features = geojson.get("features", [])
        feature_count = len(features)

        # Security check: limit feature count
        if feature_count > MAX_EXPORT_FEATURES:
            raise ExportError(
                f"Too many features ({feature_count}). "
                f"Maximum allowed is {MAX_EXPORT_FEATURES}."
            )

        logger.info(
            f"Exporting {feature_count} features to {export_format.value}"
        )

        # Handle empty exports
        if feature_count == 0:
            return self._export_empty(export_format)

        # Route to format-specific handler
        handlers = {
            ExportFormat.GEOJSON: self._export_geojson,
            ExportFormat.CSV: self._export_csv,
            ExportFormat.SHAPEFILE: self._export_shapefile,
            ExportFormat.KML: self._export_kml,
        }

        handler = handlers.get(export_format)
        if not handler:
            raise ExportError(f"Unsupported format: {export_format}")

        try:
            content_type, file_bytes = handler(geojson, filename)
            return file_bytes, content_type, feature_count
        except Exception as e:
            logger.exception(f"Export failed for format {export_format}")
            raise ExportError(f"Export failed: {e!s}") from e

    def _export_empty(self, export_format: ExportFormat) -> tuple[bytes, str, int]:
        """Handle empty export (no features)."""
        content_types = {
            ExportFormat.GEOJSON: "application/geo+json",
            ExportFormat.CSV: "text/csv",
            ExportFormat.SHAPEFILE: "application/zip",
            ExportFormat.KML: "application/vnd.google-earth.kml+xml",
        }

        empty_content = {
            ExportFormat.GEOJSON: b'{"type":"FeatureCollection","features":[]}',
            ExportFormat.CSV: b"",
            ExportFormat.SHAPEFILE: self._create_empty_shapefile(),
            ExportFormat.KML: b'<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2"><Document></Document></kml>',
        }

        return empty_content[export_format], content_types[export_format], 0

    def _create_empty_shapefile(self) -> bytes:
        """Create an empty shapefile zip."""
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as zf:
            # Create minimal empty shapefile components
            zf.writestr("empty.txt", "No features to export")
        buffer.seek(0)
        return buffer.read()

    def _export_geojson(
        self, geojson: dict[str, Any], filename: str
    ) -> tuple[str, bytes]:
        """Export to GeoJSON format."""
        content = json.dumps(geojson, ensure_ascii=False, separators=(",", ":"))
        return "application/geo+json", content.encode("utf-8")

    def _export_csv(
        self, geojson: dict[str, Any], filename: str
    ) -> tuple[str, bytes]:
        """Export to CSV format (properties only, no geometry)."""
        gdf = self._geojson_to_geodataframe(geojson)

        # Drop geometry column for CSV (keeps centroid coords)
        if "geometry" in gdf.columns and not gdf.geometry.isna().all():
            # For geographic CRS, get representative point coordinates directly
            # This avoids the warning about centroid in geographic CRS
            gdf["longitude"] = gdf.geometry.apply(
                lambda g: g.centroid.x if g is not None else None
            )
            gdf["latitude"] = gdf.geometry.apply(
                lambda g: g.centroid.y if g is not None else None
            )
            gdf = gdf.drop(columns=["geometry"])
        elif "geometry" in gdf.columns:
            gdf = gdf.drop(columns=["geometry"])

        buffer = io.StringIO()
        gdf.to_csv(buffer, index=False)
        return "text/csv", buffer.getvalue().encode("utf-8")

    def _export_shapefile(
        self, geojson: dict[str, Any], filename: str
    ) -> tuple[str, bytes]:
        """Export to Shapefile format (zipped)."""
        gdf = self._geojson_to_geodataframe(geojson)

        # Shapefile has 10-character field name limit
        # Truncate column names and handle duplicates
        gdf = self._prepare_shapefile_columns(gdf)

        # Create temporary directory for shapefile components
        with tempfile.TemporaryDirectory() as tmpdir:
            shp_path = Path(tmpdir) / f"{filename}.shp"
            gdf.to_file(shp_path, driver="ESRI Shapefile")

            # Create zip file with all shapefile components
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
                for ext in [".shp", ".shx", ".dbf", ".prj", ".cpg"]:
                    component = shp_path.with_suffix(ext)
                    if component.exists():
                        zf.write(component, f"{filename}{ext}")

            buffer.seek(0)
            return "application/zip", buffer.read()

    def _export_kml(
        self, geojson: dict[str, Any], filename: str
    ) -> tuple[str, bytes]:
        """Export to KML format (Google Earth)."""
        gdf = self._geojson_to_geodataframe(geojson)

        # Ensure WGS84 for KML
        if gdf.crs is None:
            gdf = gdf.set_crs("EPSG:4326")
        elif gdf.crs != "EPSG:4326":
            gdf = gdf.to_crs("EPSG:4326")

        # Create KML manually for better control
        kml_content = self._geodataframe_to_kml(gdf, filename)
        return "application/vnd.google-earth.kml+xml", kml_content.encode("utf-8")

    def _geojson_to_geodataframe(self, geojson: dict[str, Any]) -> gpd.GeoDataFrame:
        """Convert GeoJSON to GeoDataFrame with validation."""
        features = geojson.get("features", [])

        # Extract properties and geometries
        records = []
        geometries = []

        for feature in features:
            props = feature.get("properties", {}) or {}
            geom = feature.get("geometry")

            # Handle null geometries
            if geom is None:
                geometries.append(None)
            else:
                try:
                    geometries.append(shape(geom))
                except Exception:
                    geometries.append(None)

            records.append(props)

        gdf = gpd.GeoDataFrame(records, geometry=geometries, crs="EPSG:4326")
        return gdf

    def _prepare_shapefile_columns(self, gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """Prepare columns for shapefile (10-char limit, no special chars)."""
        import re

        new_columns = {}
        used_names = set()

        for col in gdf.columns:
            if col == "geometry":
                new_columns[col] = col
                continue

            # Sanitize: remove special chars, truncate to 10 chars
            clean = re.sub(r"[^a-zA-Z0-9_]", "", col)[:10]
            if not clean:
                clean = "col"

            # Handle duplicates
            base_name = clean
            counter = 1
            while clean in used_names:
                suffix = str(counter)
                clean = base_name[: 10 - len(suffix)] + suffix
                counter += 1

            used_names.add(clean)
            new_columns[col] = clean

        return gdf.rename(columns=new_columns)

    def _geodataframe_to_kml(self, gdf: gpd.GeoDataFrame, name: str) -> str:
        """Convert GeoDataFrame to KML string."""
        from xml.etree.ElementTree import Element, SubElement, tostring

        kml = Element("kml", xmlns="http://www.opengis.net/kml/2.2")
        doc = SubElement(kml, "Document")
        SubElement(doc, "name").text = name

        for _idx, row in gdf.iterrows():
            placemark = SubElement(doc, "Placemark")

            # Add name from common fields
            feature_name = None
            for name_field in ["name", "Name", "NAME", "title", "label", "id"]:
                if name_field in row and row[name_field]:
                    feature_name = str(row[name_field])
                    break
            if feature_name:
                SubElement(placemark, "name").text = feature_name

            # Add description with all properties
            desc_parts = []
            for col in gdf.columns:
                if col != "geometry" and row[col] is not None:
                    desc_parts.append(f"<b>{col}:</b> {row[col]}")
            if desc_parts:
                desc = SubElement(placemark, "description")
                desc.text = "<![CDATA[" + "<br/>".join(desc_parts) + "]]>"

            # Add geometry
            geom = row.geometry
            if geom is not None:
                geom_type = geom.geom_type
                if geom_type == "Point":
                    point = SubElement(placemark, "Point")
                    coords = SubElement(point, "coordinates")
                    coords.text = f"{geom.x},{geom.y},0"
                elif geom_type == "LineString":
                    line = SubElement(placemark, "LineString")
                    coords = SubElement(line, "coordinates")
                    coords.text = " ".join(
                        f"{x},{y},0" for x, y in geom.coords
                    )
                elif geom_type == "Polygon":
                    polygon = SubElement(placemark, "Polygon")
                    outer = SubElement(polygon, "outerBoundaryIs")
                    ring = SubElement(outer, "LinearRing")
                    coords = SubElement(ring, "coordinates")
                    coords.text = " ".join(
                        f"{x},{y},0" for x, y in geom.exterior.coords
                    )
                elif geom_type in ("MultiPoint", "MultiLineString", "MultiPolygon"):
                    # Use centroid for multi-geometries in KML
                    point = SubElement(placemark, "Point")
                    coords = SubElement(point, "coordinates")
                    centroid = geom.centroid
                    coords.text = f"{centroid.x},{centroid.y},0"

        return '<?xml version="1.0" encoding="UTF-8"?>\n' + tostring(
            kml, encoding="unicode"
        )


# Singleton instance
_export_service: ExportService | None = None


def get_export_service() -> ExportService:
    """Get the export service singleton."""
    global _export_service
    if _export_service is None:
        _export_service = ExportService()
    return _export_service
