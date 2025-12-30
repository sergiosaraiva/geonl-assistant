---
name: working-with-postgis
description: Designs PostGIS schemas and writes spatial queries for GeoNL. Covers table creation, geometry types, spatial indexes, and query predicates (ST_DWithin, ST_Within, ST_Intersects). Use for any GIS database work.
---

# Working with PostGIS

## Quick Reference

- Prefix GIS tables with `geo_`
- Use SRID 4326 (WGS84) for storage
- Create GiST index on every geometry column
- Use `::geography` cast for distance in meters
- Common predicates: `ST_DWithin`, `ST_Within`, `ST_Intersects`
- Always include `LIMIT` clause

## When to Use

- Creating new geographic layer tables
- Writing spatial queries (distance, containment, intersection)
- Adding spatial columns to existing tables
- Building query templates for QueryBuilder

## When NOT to Use

- For non-spatial tables (use standard PostgreSQL)
- For raw SQL in endpoints (use QueryBuilder service)
- For user-uploaded data (validate first, then apply schema)

## Implementation Guide

```
Schema Design:
├─ Points (restaurants, hospitals) → POINT
├─ Lines (roads, bike lanes) → LINESTRING
├─ Areas (parks, districts) → POLYGON/MULTIPOLYGON
└─ Mixed → GEOMETRY (avoid if possible)

Query Selection:
├─ Distance-based → ST_DWithin(a::geography, b::geography, meters)
├─ Containment → ST_Within(point, polygon)
├─ Intersection → ST_Intersects(a, b)
└─ Nearest → ORDER BY geom <-> point LIMIT 1
```

## Examples

**Example 1: Parks Layer Table (Schema)**

```sql
-- From: database/migrations/001_create_geo_tables.sql
CREATE TABLE geo_parks (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    park_type VARCHAR(100),
    area_acres NUMERIC(12, 2),
    city VARCHAR(100),
    state VARCHAR(50),
    geom GEOMETRY(MultiPolygon, 4326) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_parks_geom_valid CHECK (ST_IsValid(geom))
);

-- Spatial index (REQUIRED)
CREATE INDEX idx_parks_geom ON geo_parks USING GIST (geom);

-- Full-text search on name
CREATE INDEX idx_parks_name ON geo_parks
    USING GIN (to_tsvector('english', name));
```

**Example 2: Restaurants Layer (Points)**

```sql
CREATE TABLE geo_restaurants (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    cuisine VARCHAR(100),
    rating NUMERIC(2, 1),
    geom GEOMETRY(Point, 4326) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_restaurants_geom_valid CHECK (ST_IsValid(geom))
);

CREATE INDEX idx_restaurants_geom ON geo_restaurants USING GIST (geom);

-- Covering index for filtered queries
CREATE INDEX idx_restaurants_cuisine ON geo_restaurants (cuisine)
    INCLUDE (name, rating, geom);
```

**Example 3: SQLAlchemy Model with GeoAlchemy2**

```python
# From: backend/app/models/layer.py
from geoalchemy2 import Geometry
from sqlalchemy import Column, Integer, String, Numeric


class Park(Base):
    __tablename__ = "geo_parks"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    park_type = Column(String(100))
    area_acres = Column(Numeric(12, 2))
    geom = Column(Geometry("MULTIPOLYGON", srid=4326), nullable=False)
```

**Example 4: Distance Query (ST_DWithin)**

```sql
-- Find restaurants within 500 meters of Central Park
SELECT
    r.id, r.name, r.cuisine, r.rating,
    ST_AsGeoJSON(r.geom) as geometry,
    ST_Distance(r.geom::geography, p.geom::geography) as distance_meters
FROM geo_restaurants r, geo_parks p
WHERE p.name ILIKE '%Central Park%'
AND ST_DWithin(r.geom::geography, p.geom::geography, 500)
ORDER BY distance_meters
LIMIT 1000;
```

**Example 5: Containment Query (ST_Within)**

```sql
-- Find hospitals within Manhattan district
SELECT
    h.id, h.name, h.beds,
    ST_AsGeoJSON(h.geom) as geometry
FROM geo_hospitals h
JOIN geo_districts d ON ST_Within(h.geom, d.geom)
WHERE d.name = 'Manhattan'
LIMIT 1000;
```

**Example 6: Intersection Query**

```sql
-- Find schools in flood zones
SELECT
    s.id, s.name, s.enrollment,
    ST_AsGeoJSON(s.geom) as geometry,
    fz.flood_risk_level
FROM geo_schools s
JOIN geo_flood_zones fz ON ST_Intersects(s.geom, fz.geom)
WHERE fz.flood_risk_level IN ('High', 'Moderate')
LIMIT 1000;
```

**Example 7: Nearest Feature (K-NN)**

```sql
-- Find 5 nearest pharmacies
SELECT
    p.id, p.name, p.address,
    ST_AsGeoJSON(p.geom) as geometry,
    ST_Distance(p.geom::geography, ST_SetSRID(ST_MakePoint(-73.98, 40.75), 4326)::geography) as distance_meters
FROM geo_pharmacies p
ORDER BY p.geom <-> ST_SetSRID(ST_MakePoint(-73.98, 40.75), 4326)
LIMIT 5;
```

**Example 8: QueryBuilder Implementation**

```python
# From: backend/app/services/gis/query_builder.py
class QueryBuilder:
    SPATIAL_PREDICATES = {
        "within": "ST_Within({target}, {reference})",
        "contains": "ST_Contains({target}, {reference})",
        "intersects": "ST_Intersects({target}, {reference})",
        "dwithin": "ST_DWithin({target}::geography, {reference}::geography, :distance)",
    }

    DISTANCE_TO_METERS = {
        "meters": 1,
        "kilometers": 1000,
        "miles": 1609.34,
        "feet": 0.3048,
    }

    def build(self, intent: QueryIntent) -> tuple[str, dict]:
        params = {}
        from_clause = f"geo_{intent.target_layer} t"
        where_clauses = ["1=1"]

        if intent.spatial_relation:
            rel = intent.spatial_relation
            predicate = self.SPATIAL_PREDICATES[rel.predicate.lower()]
            from_clause += f", geo_{rel.reference_layer} r"
            spatial_sql = predicate.format(target="t.geom", reference="r.geom")
            where_clauses.append(spatial_sql)

            if rel.distance:
                params["distance"] = rel.distance.value * self.DISTANCE_TO_METERS[rel.distance.unit]

        sql = f"""
        SELECT t.*, ST_AsGeoJSON(t.geom) as geometry
        FROM {from_clause}
        WHERE {' AND '.join(where_clauses)}
        LIMIT :limit
        """
        params["limit"] = intent.limit or 1000
        return sql, params
```

**Example 9: Alembic Migration**

```python
# From: database/migrations/versions/001_create_geo_tables.py
from alembic import op
from geoalchemy2 import Geometry


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table(
        "geo_parks",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("geom", Geometry("MULTIPOLYGON", srid=4326), nullable=False),
    )

    op.create_index("idx_parks_geom", "geo_parks", ["geom"], postgresql_using="gist")

    op.execute("""
        ALTER TABLE geo_parks
        ADD CONSTRAINT chk_parks_geom_valid CHECK (ST_IsValid(geom))
    """)
```

## Quality Checklist

- [ ] Table name prefixed with `geo_`
- [ ] SRID 4326 specified for geometry
- [ ] GiST index created on geometry column
- [ ] ST_IsValid constraint added
- [ ] Geometry type matches data (Point vs MultiPolygon)
- [ ] Uses `::geography` for distance calculations
- [ ] Includes LIMIT clause
- [ ] Returns ST_AsGeoJSON for frontend

## Common Mistakes

- **Wrong SRID**: Using 3857 for storage -> Always use 4326
- **Missing spatial index**: O(n) queries -> Always create GiST index
- **Forgetting ::geography**: Distance in degrees -> Cast for meters
- **Using ST_Distance for filtering**: Full table scan -> Use ST_DWithin
- **Wrong predicate direction**: ST_Within vs ST_Contains are directional
- **Missing LIMIT**: Returns millions of rows -> Always include LIMIT

## Validation

- [ ] Spatial index exists (`\di` in psql)
- [ ] EXPLAIN shows index usage (not Seq Scan)
- [ ] Sample INSERT succeeds/fails correctly
- [ ] Distance values are in meters
- [ ] GeoJSON output is valid

## Related Skills

- [validating-llm-sql](../backend/validating-llm-sql.md) - SQL security
- [implementing-service-layer](../backend/implementing-service-layer.md) - Service integration
