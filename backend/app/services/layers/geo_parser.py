"""
GeoParser - Parse various geospatial file formats using GeoPandas.

Supports:
- GeoJSON (.geojson, .json)
- Shapefile (.shp)
- KML (.kml, .kmz)
- CSV with coordinates (.csv)
- GeoPackage (.gpkg)
"""
import logging
import tempfile
import zipfile
from functools import lru_cache
from pathlib import Path
from typing import BinaryIO

import geopandas as gpd
import pandas as pd
from shapely import make_valid
from shapely.validation import explain_validity

logger = logging.getLogger(__name__)

# Supported file formats and their MIME types
SUPPORTED_FORMATS = {
    ".geojson": "GeoJSON",
    ".json": "GeoJSON",
    ".shp": "Shapefile",
    ".kml": "KML",
    ".kmz": "KMZ",
    ".csv": "CSV",
    ".gpkg": "GeoPackage",
}

MIME_TYPES = {
    "application/geo+json": ".geojson",
    "application/json": ".json",
    "application/vnd.google-earth.kml+xml": ".kml",
    "application/vnd.google-earth.kmz": ".kmz",
    "text/csv": ".csv",
    "application/csv": ".csv",
    "application/x-esri-shape": ".shp",
    "application/geopackage+sqlite3": ".gpkg",
    "application/octet-stream": None,  # Need to detect from extension
}

# Coordinate column patterns (case-insensitive)
LATITUDE_PATTERNS = ["lat", "latitude", "y", "lat_", "_lat", "y_coord", "ycoord"]
LONGITUDE_PATTERNS = ["lon", "lng", "long", "longitude", "x", "lon_", "_lon", "x_coord", "xcoord"]
GEOMETRY_PATTERNS = ["geometry", "geom", "wkt", "the_geom", "shape"]


class GeoParserError(Exception):
    """Base exception for GeoParser errors."""

    pass


class UnsupportedFormatError(GeoParserError):
    """Raised when file format is not supported."""

    pass


class ParseError(GeoParserError):
    """Raised when file cannot be parsed."""

    pass


class InvalidGeometryError(GeoParserError):
    """Raised when geometries are invalid."""

    pass


class GeoParser:
    """
    Parse various geospatial file formats using GeoPandas.

    Handles format detection, coordinate detection for CSV,
    CRS transformation, and geometry validation.
    """

    def __init__(self, target_srid: int = 4326):
        """
        Initialize GeoParser.

        Args:
            target_srid: Target SRID for all output (default WGS84)
        """
        self.target_srid = target_srid

    def parse(
        self,
        file: BinaryIO,
        filename: str,
        content_type: str | None = None,
    ) -> gpd.GeoDataFrame:
        """
        Parse a geospatial file into a GeoDataFrame.

        Args:
            file: File-like object with the data
            filename: Original filename (for extension detection)
            content_type: MIME type if known

        Returns:
            GeoDataFrame with geometries in target SRID

        Raises:
            UnsupportedFormatError: If format is not supported
            ParseError: If file cannot be parsed
        """
        ext = self._detect_format(filename, content_type)
        logger.info(f"Parsing file '{filename}' as {SUPPORTED_FORMATS.get(ext, ext)}")

        # Write to temp file for formats that need file path
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            tmp.write(file.read())
            tmp_path = Path(tmp.name)

        try:
            if ext == ".csv":
                gdf = self._parse_csv(tmp_path)
            elif ext == ".kmz":
                gdf = self._parse_kmz(tmp_path)
            elif ext == ".shp":
                gdf = self._parse_shapefile(tmp_path)
            else:
                gdf = self._parse_standard(tmp_path)

            # Transform CRS if needed
            gdf = self._transform_crs(gdf)

            return gdf

        except GeoParserError:
            raise
        except Exception as e:
            logger.error(f"Error parsing {filename}: {e}")
            raise ParseError(f"Failed to parse {filename}: {e}") from e
        finally:
            # Clean up temp file
            tmp_path.unlink(missing_ok=True)

    def parse_from_path(self, path: Path) -> gpd.GeoDataFrame:
        """
        Parse a geospatial file from a path.

        Args:
            path: Path to the file

        Returns:
            GeoDataFrame with geometries in target SRID
        """
        ext = path.suffix.lower()
        if ext not in SUPPORTED_FORMATS:
            raise UnsupportedFormatError(f"Unsupported format: {ext}")

        if ext == ".csv":
            gdf = self._parse_csv(path)
        elif ext == ".kmz":
            gdf = self._parse_kmz(path)
        elif ext == ".shp":
            gdf = self._parse_shapefile(path)
        else:
            gdf = self._parse_standard(path)

        return self._transform_crs(gdf)

    def validate_geometries(
        self,
        gdf: gpd.GeoDataFrame,
        fix_invalid: bool = True,
    ) -> tuple[gpd.GeoDataFrame, list[str]]:
        """
        Validate and optionally fix geometries.

        Args:
            gdf: GeoDataFrame to validate
            fix_invalid: Whether to attempt fixing invalid geometries

        Returns:
            Tuple of (cleaned GeoDataFrame, list of warnings)
        """
        warnings = []
        original_count = len(gdf)

        # Remove null geometries
        null_count = gdf.geometry.isna().sum()
        if null_count > 0:
            warnings.append(f"{null_count} rows have null geometries and will be skipped")
            gdf = gdf[gdf.geometry.notna()].copy()

        # Remove empty geometries
        empty_count = gdf.geometry.is_empty.sum()
        if empty_count > 0:
            warnings.append(f"{empty_count} rows have empty geometries and will be skipped")
            gdf = gdf[~gdf.geometry.is_empty].copy()

        # Check validity
        invalid_mask = ~gdf.geometry.is_valid
        invalid_count = invalid_mask.sum()

        if invalid_count > 0:
            if fix_invalid:
                logger.info(f"Attempting to fix {invalid_count} invalid geometries")
                gdf.loc[invalid_mask, "geometry"] = gdf.loc[invalid_mask, "geometry"].apply(
                    lambda g: make_valid(g) if g is not None else None
                )

                # Check how many are still invalid after fixing
                still_invalid = ~gdf.geometry.is_valid
                still_invalid_count = still_invalid.sum()

                if still_invalid_count > 0:
                    # Log some examples of still-invalid geometries
                    for idx in gdf[still_invalid].head(3).index:
                        reason = explain_validity(gdf.loc[idx, "geometry"])
                        logger.warning(f"Could not fix geometry at index {idx}: {reason}")

                    warnings.append(
                        f"{still_invalid_count} geometries could not be fixed and will be skipped"
                    )
                    gdf = gdf[~still_invalid].copy()
                else:
                    warnings.append(f"{invalid_count} invalid geometries were automatically fixed")
            else:
                warnings.append(f"{invalid_count} invalid geometries will be skipped")
                gdf = gdf[~invalid_mask].copy()

        final_count = len(gdf)
        if final_count < original_count:
            removed = original_count - final_count
            warnings.append(f"Total: {removed} rows removed due to geometry issues")

        return gdf, warnings

    def _detect_format(self, filename: str, content_type: str | None) -> str:
        """Detect file format from filename or content type."""
        ext = Path(filename).suffix.lower()

        # First try extension
        if ext in SUPPORTED_FORMATS:
            return ext

        # Try MIME type
        if content_type and content_type in MIME_TYPES:
            detected = MIME_TYPES[content_type]
            if detected:
                return detected

        raise UnsupportedFormatError(
            f"Unsupported format: {ext}. Supported: {list(SUPPORTED_FORMATS.keys())}"
        )

    def _parse_standard(self, path: Path) -> gpd.GeoDataFrame:
        """Parse standard formats (GeoJSON, GeoPackage, KML) with GeoPandas."""
        try:
            gdf = gpd.read_file(path)
            if len(gdf) == 0:
                raise ParseError("File contains no features")
            return gdf
        except Exception as e:
            raise ParseError(f"Failed to parse file: {e}") from e

    def _parse_shapefile(self, path: Path) -> gpd.GeoDataFrame:
        """Parse Shapefile (may be in a zip)."""
        # Check if it's a zip file containing shapefile components
        if zipfile.is_zipfile(path):
            with tempfile.TemporaryDirectory() as tmpdir:
                with zipfile.ZipFile(path, "r") as zf:
                    zf.extractall(tmpdir)

                # Find .shp file
                shp_files = list(Path(tmpdir).rglob("*.shp"))
                if not shp_files:
                    raise ParseError("No .shp file found in archive")
                return gpd.read_file(shp_files[0])

        return gpd.read_file(path)

    def _parse_kmz(self, path: Path) -> gpd.GeoDataFrame:
        """Parse KMZ (zipped KML)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            with zipfile.ZipFile(path, "r") as zf:
                zf.extractall(tmpdir)

            # Find .kml file
            kml_files = list(Path(tmpdir).rglob("*.kml"))
            if not kml_files:
                raise ParseError("No .kml file found in KMZ archive")

            return gpd.read_file(kml_files[0], driver="KML")

    def _parse_csv(self, path: Path) -> gpd.GeoDataFrame:
        """
        Parse CSV with coordinate columns or WKT geometry.

        Auto-detects:
        - lat/lon column pairs
        - WKT geometry columns
        """
        df = pd.read_csv(path)
        if len(df) == 0:
            raise ParseError("CSV file is empty")

        columns_lower = {c.lower(): c for c in df.columns}

        # Try to find WKT geometry column first
        geom_col = self._find_geometry_column(df, columns_lower)
        if geom_col:
            logger.info(f"Found WKT geometry column: {geom_col}")
            return gpd.GeoDataFrame(
                df,
                geometry=gpd.GeoSeries.from_wkt(df[geom_col]),
                crs=f"EPSG:{self.target_srid}",
            )

        # Try to find lat/lon columns
        lat_col, lon_col = self._find_coordinate_columns(columns_lower)
        if lat_col and lon_col:
            logger.info(f"Found coordinate columns: lat={lat_col}, lon={lon_col}")
            geometry = gpd.points_from_xy(df[lon_col], df[lat_col])
            return gpd.GeoDataFrame(
                df,
                geometry=geometry,
                crs=f"EPSG:{self.target_srid}",
            )

        raise ParseError(
            "Could not detect geometry or coordinate columns. "
            "CSV must have lat/lon columns or a WKT geometry column."
        )

    def _find_geometry_column(
        self,
        df: pd.DataFrame,
        columns_lower: dict[str, str],
    ) -> str | None:
        """Find a WKT geometry column."""
        for pattern in GEOMETRY_PATTERNS:
            for col_lower, col_original in columns_lower.items():
                if pattern in col_lower:
                    # Verify it looks like WKT
                    sample = df[col_original].dropna().head(5)
                    if len(sample) > 0:
                        first_val = str(sample.iloc[0]).strip().upper()
                        wkt_prefixes = (
                            "POINT",
                            "LINESTRING",
                            "POLYGON",
                            "MULTIPOINT",
                            "MULTILINESTRING",
                            "MULTIPOLYGON",
                            "GEOMETRYCOLLECTION",
                        )
                        if any(first_val.startswith(p) for p in wkt_prefixes):
                            return col_original
        return None

    def _find_coordinate_columns(
        self,
        columns_lower: dict[str, str],
    ) -> tuple[str | None, str | None]:
        """Find latitude and longitude columns."""
        lat_col = None
        lon_col = None

        # Search for latitude
        for pattern in LATITUDE_PATTERNS:
            for col_lower, col_original in columns_lower.items():
                if col_lower == pattern or col_lower.startswith(pattern) or col_lower.endswith(pattern):
                    lat_col = col_original
                    break
            if lat_col:
                break

        # Search for longitude
        for pattern in LONGITUDE_PATTERNS:
            for col_lower, col_original in columns_lower.items():
                if col_lower == pattern or col_lower.startswith(pattern) or col_lower.endswith(pattern):
                    lon_col = col_original
                    break
            if lon_col:
                break

        return lat_col, lon_col

    def _transform_crs(self, gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """Transform CRS to target SRID if needed."""
        if gdf.crs is None:
            logger.warning("No CRS defined, assuming WGS84")
            gdf = gdf.set_crs(f"EPSG:{self.target_srid}")
        elif gdf.crs.to_epsg() != self.target_srid:
            logger.info(f"Transforming from {gdf.crs} to EPSG:{self.target_srid}")
            gdf = gdf.to_crs(f"EPSG:{self.target_srid}")

        return gdf


@lru_cache(maxsize=1)
def get_geo_parser() -> GeoParser:
    """Get or create the GeoParser singleton."""
    return GeoParser()
