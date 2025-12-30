"""
Geometric Operations Tools - Buffer, Intersection, Union, Difference.
"""
import json
import logging
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import quoted_name

from app.services.agents.tools.base import BaseTool
from app.services.gis.validators import get_sql_validator
from app.services.layers.layer_service import get_layer_service

logger = logging.getLogger(__name__)


class BufferTool(BaseTool):
    """
    Tool for creating buffer zones around features.
    """

    @property
    def name(self) -> str:
        return "buffer"

    @property
    def description(self) -> str:
        return "Create buffer zones around features"

    def __init__(self):
        self.layer_service = get_layer_service()
        self.sql_validator = get_sql_validator()

    async def execute(
        self,
        db: AsyncSession,
        user_id: UUID,
        parameters: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Create buffers around features.

        Parameters:
            source: Source layer name or GeoJSON from previous step
            distance_meters: Buffer distance in meters
            dissolve: Whether to dissolve overlapping buffers (default: False)
        """
        source = parameters.get("source")
        distance = parameters.get("distance_meters", 1000)
        dissolve = parameters.get("dissolve", False)

        if not source:
            raise ValueError("Missing required parameter: source")

        # Check if source is a layer name or GeoJSON
        if isinstance(source, str):
            # Source is a layer name
            allowed_tables = await self.layer_service.get_allowed_tables(db, user_id)
            if source not in allowed_tables:
                raise ValueError(f"Layer '{source}' not found or not accessible")

            # Use quoted_name for safe identifier handling after validation
            safe_table = quoted_name(source, quote=True)

            if dissolve:
                sql = text(f"""
                    SELECT
                        ST_AsGeoJSON(ST_Union(ST_Buffer(geom::geography, :distance)::geometry)) as geojson
                    FROM {safe_table}
                """)
            else:
                sql = text(f"""
                    SELECT
                        id,
                        ST_AsGeoJSON(ST_Buffer(geom::geography, :distance)::geometry) as geojson
                    FROM {safe_table}
                    LIMIT 1000
                """)

            result = await db.execute(sql, {"distance": distance})
        else:
            # Source is GeoJSON from previous step
            features = source.get("features", [])
            if not features:
                return {"geojson": {"type": "FeatureCollection", "features": []}, "count": 0}

            # Process each feature
            buffered_features = []
            for i, feature in enumerate(features[:1000]):  # Limit
                geom = feature.get("geometry")
                if not geom:
                    continue

                geom_json = json.dumps(geom)
                sql = """
                    SELECT ST_AsGeoJSON(
                        ST_Buffer(
                            ST_SetSRID(ST_GeomFromGeoJSON(:geom), 4326)::geography,
                            :distance
                        )::geometry
                    ) as geojson
                """
                result = await db.execute(text(sql), {"geom": geom_json, "distance": distance})
                row = result.fetchone()
                if row and row[0]:
                    buffered_features.append({
                        "type": "Feature",
                        "geometry": json.loads(row[0]),
                        "properties": {"buffer_distance_m": distance, "source_id": i},
                    })

            return {
                "geojson": {"type": "FeatureCollection", "features": buffered_features},
                "count": len(buffered_features),
                "summary": f"Created {len(buffered_features)} buffer zones ({distance}m)",
            }

        # Process layer query results
        rows = result.fetchall()
        features = []
        for row in rows:
            if dissolve:
                if row[0]:
                    features.append({
                        "type": "Feature",
                        "geometry": json.loads(row[0]),
                        "properties": {"buffer_distance_m": distance, "dissolved": True},
                    })
            else:
                if row[1]:  # geojson column
                    features.append({
                        "type": "Feature",
                        "geometry": json.loads(row[1]),
                        "properties": {"id": row[0], "buffer_distance_m": distance},
                    })

        return {
            "geojson": {"type": "FeatureCollection", "features": features},
            "count": len(features),
            "summary": f"Created {len(features)} buffer zones ({distance}m) from {source}",
        }


class IntersectionTool(BaseTool):
    """
    Tool for finding intersections between two layers.
    """

    @property
    def name(self) -> str:
        return "intersection"

    @property
    def description(self) -> str:
        return "Find overlapping areas between two layers"

    def __init__(self):
        self.layer_service = get_layer_service()

    async def execute(
        self,
        db: AsyncSession,
        user_id: UUID,
        parameters: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Find intersections.

        Parameters:
            layer_a: First layer name or GeoJSON
            layer_b: Second layer name or GeoJSON
        """
        layer_a = parameters.get("layer_a")
        layer_b = parameters.get("layer_b")

        if not layer_a or not layer_b:
            raise ValueError("Missing required parameters: layer_a, layer_b")

        allowed_tables = await self.layer_service.get_allowed_tables(db, user_id)

        # Handle case where both are layer names
        if isinstance(layer_a, str) and isinstance(layer_b, str):
            if layer_a not in allowed_tables:
                raise ValueError(f"Layer '{layer_a}' not found or not accessible")
            if layer_b not in allowed_tables:
                raise ValueError(f"Layer '{layer_b}' not found or not accessible")

            # Use quoted_name for safe identifier handling after validation
            safe_table_a = quoted_name(layer_a, quote=True)
            safe_table_b = quoted_name(layer_b, quote=True)

            sql = text(f"""
                SELECT
                    a.id as id_a,
                    b.id as id_b,
                    ST_AsGeoJSON(ST_Intersection(a.geom, b.geom)) as geojson
                FROM {safe_table_a} a, {safe_table_b} b
                WHERE ST_Intersects(a.geom, b.geom)
                AND NOT ST_IsEmpty(ST_Intersection(a.geom, b.geom))
                LIMIT 1000
            """)

            result = await db.execute(sql)
            rows = result.fetchall()

            features = []
            for row in rows:
                if row[2]:  # geojson
                    features.append({
                        "type": "Feature",
                        "geometry": json.loads(row[2]),
                        "properties": {"id_a": row[0], "id_b": row[1]},
                    })

            return {
                "geojson": {"type": "FeatureCollection", "features": features},
                "count": len(features),
                "summary": f"Found {len(features)} intersections between {layer_a} and {layer_b}",
            }

        # Handle GeoJSON inputs
        return await self._intersect_geojson(db, layer_a, layer_b, allowed_tables)

    async def _intersect_geojson(
        self,
        db: AsyncSession,
        source_a: Any,
        source_b: Any,
        allowed_tables: frozenset,
    ) -> dict[str, Any]:
        """Handle intersection with GeoJSON inputs."""
        # For simplicity, convert GeoJSON to temp geometry and intersect
        # This is a basic implementation - could be optimized

        features_a = []
        features_b = []

        # Get features from source_a
        if isinstance(source_a, str) and source_a in allowed_tables:
            # Use quoted_name for safe identifier handling after validation
            safe_table_a = quoted_name(source_a, quote=True)
            sql = text(f"SELECT id, ST_AsGeoJSON(geom) as geojson FROM {safe_table_a} LIMIT 1000")
            result = await db.execute(sql)
            for row in result.fetchall():
                if row[1]:
                    features_a.append({"id": row[0], "geom": json.loads(row[1])})
        elif isinstance(source_a, dict):
            for i, f in enumerate(source_a.get("features", [])[:1000]):
                if f.get("geometry"):
                    features_a.append({"id": i, "geom": f["geometry"]})

        # Get features from source_b
        if isinstance(source_b, str) and source_b in allowed_tables:
            # Use quoted_name for safe identifier handling after validation
            safe_table_b = quoted_name(source_b, quote=True)
            sql = text(f"SELECT id, ST_AsGeoJSON(geom) as geojson FROM {safe_table_b} LIMIT 1000")
            result = await db.execute(sql)
            for row in result.fetchall():
                if row[1]:
                    features_b.append({"id": row[0], "geom": json.loads(row[1])})
        elif isinstance(source_b, dict):
            for i, f in enumerate(source_b.get("features", [])[:1000]):
                if f.get("geometry"):
                    features_b.append({"id": i, "geom": f["geometry"]})

        # Find intersections
        intersections = []
        for fa in features_a:
            for fb in features_b:
                sql = """
                    SELECT ST_AsGeoJSON(
                        ST_Intersection(
                            ST_SetSRID(ST_GeomFromGeoJSON(:geom_a), 4326),
                            ST_SetSRID(ST_GeomFromGeoJSON(:geom_b), 4326)
                        )
                    ) as geojson
                    WHERE ST_Intersects(
                        ST_SetSRID(ST_GeomFromGeoJSON(:geom_a), 4326),
                        ST_SetSRID(ST_GeomFromGeoJSON(:geom_b), 4326)
                    )
                """
                result = await db.execute(text(sql), {
                    "geom_a": json.dumps(fa["geom"]),
                    "geom_b": json.dumps(fb["geom"]),
                })
                row = result.fetchone()
                if row and row[0]:
                    geom = json.loads(row[0])
                    if geom.get("type") != "GeometryCollection" or geom.get("geometries"):
                        intersections.append({
                            "type": "Feature",
                            "geometry": geom,
                            "properties": {"id_a": fa["id"], "id_b": fb["id"]},
                        })

        return {
            "geojson": {"type": "FeatureCollection", "features": intersections},
            "count": len(intersections),
            "summary": f"Found {len(intersections)} intersections",
        }


class UnionTool(BaseTool):
    """
    Tool for combining multiple layers into one.
    """

    @property
    def name(self) -> str:
        return "union"

    @property
    def description(self) -> str:
        return "Combine multiple layers into one"

    def __init__(self):
        self.layer_service = get_layer_service()

    async def execute(
        self,
        db: AsyncSession,
        user_id: UUID,
        parameters: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Union multiple layers.

        Parameters:
            layers: List of layer names or GeoJSON sources
            dissolve: Whether to dissolve boundaries (default: False)
        """
        layers = parameters.get("layers", [])
        dissolve = parameters.get("dissolve", False)

        if not layers:
            raise ValueError("Missing required parameter: layers")

        allowed_tables = await self.layer_service.get_allowed_tables(db, user_id)

        all_features = []

        for layer in layers:
            if isinstance(layer, str):
                if layer not in allowed_tables:
                    raise ValueError(f"Layer '{layer}' not found or not accessible")

                # Use quoted_name for safe identifier handling after validation
                safe_table = quoted_name(layer, quote=True)
                sql = text(f"SELECT id, ST_AsGeoJSON(geom) as geojson FROM {safe_table} LIMIT 1000")
                result = await db.execute(sql)

                for row in result.fetchall():
                    if row[1]:
                        all_features.append({
                            "type": "Feature",
                            "geometry": json.loads(row[1]),
                            "properties": {"source_layer": layer, "source_id": row[0]},
                        })
            elif isinstance(layer, dict):
                for f in layer.get("features", []):
                    all_features.append(f)

        if dissolve and all_features:
            # Dissolve all geometries into one
            geoms = [json.dumps(f["geometry"]) for f in all_features if f.get("geometry")]
            if geoms:
                # Build union query with parameterized placeholders (safe - no user input in structure)
                union_parts = [f"ST_SetSRID(ST_GeomFromGeoJSON(:g{i}), 4326)" for i in range(len(geoms))]
                sql = text(f"SELECT ST_AsGeoJSON(ST_Union(ARRAY[{', '.join(union_parts)}])) as geojson")
                params = {f"g{i}": g for i, g in enumerate(geoms)}

                result = await db.execute(sql, params)
                row = result.fetchone()
                if row and row[0]:
                    all_features = [{
                        "type": "Feature",
                        "geometry": json.loads(row[0]),
                        "properties": {"dissolved": True, "source_count": len(geoms)},
                    }]

        return {
            "geojson": {"type": "FeatureCollection", "features": all_features},
            "count": len(all_features),
            "summary": f"Combined {len(layers)} sources into {len(all_features)} features",
        }


class DifferenceTool(BaseTool):
    """
    Tool for subtracting one layer from another.
    """

    @property
    def name(self) -> str:
        return "difference"

    @property
    def description(self) -> str:
        return "Subtract one layer from another"

    def __init__(self):
        self.layer_service = get_layer_service()

    async def execute(
        self,
        db: AsyncSession,
        user_id: UUID,
        parameters: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Calculate difference.

        Parameters:
            layer_a: Layer to subtract from
            layer_b: Layer to subtract
        """
        layer_a = parameters.get("layer_a")
        layer_b = parameters.get("layer_b")

        if not layer_a or not layer_b:
            raise ValueError("Missing required parameters: layer_a, layer_b")

        allowed_tables = await self.layer_service.get_allowed_tables(db, user_id)

        # Handle case where both are layer names
        if isinstance(layer_a, str) and isinstance(layer_b, str):
            if layer_a not in allowed_tables:
                raise ValueError(f"Layer '{layer_a}' not found or not accessible")
            if layer_b not in allowed_tables:
                raise ValueError(f"Layer '{layer_b}' not found or not accessible")

            # Use quoted_name for safe identifier handling after validation
            safe_table_a = quoted_name(layer_a, quote=True)
            safe_table_b = quoted_name(layer_b, quote=True)

            # Calculate difference: A - B
            sql = text(f"""
                SELECT
                    a.id,
                    ST_AsGeoJSON(
                        ST_Difference(a.geom, COALESCE(
                            (SELECT ST_Union(b.geom) FROM {safe_table_b} b WHERE ST_Intersects(a.geom, b.geom)),
                            ST_GeomFromText('POLYGON EMPTY', 4326)
                        ))
                    ) as geojson
                FROM {safe_table_a} a
                LIMIT 1000
            """)

            result = await db.execute(sql)
            rows = result.fetchall()

            features = []
            for row in rows:
                if row[1]:
                    geom = json.loads(row[1])
                    # Skip empty geometries
                    if geom.get("type") != "GeometryCollection" or geom.get("geometries"):
                        features.append({
                            "type": "Feature",
                            "geometry": geom,
                            "properties": {"source_id": row[0]},
                        })

            return {
                "geojson": {"type": "FeatureCollection", "features": features},
                "count": len(features),
                "summary": f"Calculated difference: {layer_a} - {layer_b}, {len(features)} features",
            }

        raise ValueError("Difference with GeoJSON inputs not yet supported")
