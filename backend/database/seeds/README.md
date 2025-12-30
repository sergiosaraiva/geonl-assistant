# GIS Database Seed Data

This directory contains SQL seed files for populating the NLGIS Assistant database with realistic sample data for testing and development.

## Overview

All seed data is located in **New York City** with realistic landmarks, restaurants, hospitals, parks, and neighborhoods. The data is designed to support natural language queries about geographic relationships.

### Included Data

- **6 Districts/Neighborhoods**: Upper West Side, Upper East Side, Midtown, Chelsea, Williamsburg, DUMBO
- **10 Parks**: Major (Central Park, Riverside Park, Brooklyn Bridge Park), medium, and small neighborhood parks
- **15 Restaurants**: Various cuisines, price levels, and ratings across Manhattan and Brooklyn
- **8 Hospitals**: Major medical centers and specialty hospitals with realistic bed counts
- **4 Flood Zones**: High-risk areas along Hudson River and East River waterfronts

### Geographic Coordinates

- **Longitude**: -74.05 to -73.90 (NYC area)
- **Latitude**: 40.70 to 40.85 (NYC area)
- **SRID**: 4326 (WGS84 standard for lat/lon)

## Running the Seeds

### Prerequisites

1. PostgreSQL 15+ with PostGIS 3.3+ extension installed
2. Database created with name `geonl` (or your configured database name)
3. GIS tables already created (run migrations first)

### Method 1: Using psql Command Line

```bash
# From the backend directory
psql -U postgres -d geonl -f database/seeds/001_seed_geo_data.sql

# Or with a connection string
psql postgresql://user:password@localhost:5432/geonl -f database/seeds/001_seed_geo_data.sql
```

### Method 2: Using Docker (if using containerized PostgreSQL)

```bash
# Copy seed file into container
docker cp database/seeds/001_seed_geo_data.sql geonl-db:/tmp/

# Execute inside container
docker exec -it geonl-db psql -U postgres -d geonl -f /tmp/001_seed_geo_data.sql
```

### Method 3: Using Python Script

```python
# Create a file: scripts/seed_database.py
import os
from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/geonl")

engine = create_engine(DATABASE_URL)

with open("database/seeds/001_seed_geo_data.sql", "r") as f:
    sql = f.read()

with engine.connect() as conn:
    conn.execute(text(sql))
    conn.commit()

print("✓ Seed data loaded successfully")
```

Then run:
```bash
cd backend
python scripts/seed_database.py
```

### Method 4: Using DBeaver or pgAdmin

1. Open DBeaver or pgAdmin
2. Connect to your `geonl` database
3. Open the SQL editor
4. Copy/paste contents of `001_seed_geo_data.sql`
5. Execute the script

## Verifying Data

After running the seeds, verify the data was inserted correctly:

```sql
-- Check row counts
SELECT 'Districts' as table_name, COUNT(*) as row_count FROM geo_districts
UNION ALL
SELECT 'Parks', COUNT(*) FROM geo_parks
UNION ALL
SELECT 'Restaurants', COUNT(*) FROM geo_restaurants
UNION ALL
SELECT 'Hospitals', COUNT(*) FROM geo_hospitals
UNION ALL
SELECT 'Flood Zones', COUNT(*) FROM geo_flood_zones;
```

Expected output:
```
table_name   | row_count
-------------|----------
Districts    | 6
Parks        | 10
Restaurants  | 15
Hospitals    | 8
Flood Zones  | 4
```

## Testing Natural Language Queries

The seed data supports these example queries:

### Spatial Proximity Queries

```sql
-- Find restaurants near Central Park (within 1km)
SELECT r.name, r.cuisine, r.rating,
       ST_Distance(r.geom::geography, p.geom::geography) as distance_m
FROM geo_restaurants r, geo_parks p
WHERE p.name = 'Central Park'
AND ST_DWithin(r.geom::geography, p.geom::geography, 1000)
ORDER BY distance_m;
```

**Natural language**: "Find restaurants near Central Park"

### Distance from Point Queries

```sql
-- Show hospitals within 5km of Times Square
SELECT name, hospital_type, bed_count,
       ST_Distance(geom::geography,
                   ST_SetSRID(ST_MakePoint(-73.9855, 40.7580), 4326)::geography) as distance_m
FROM geo_hospitals
WHERE ST_DWithin(geom::geography,
                 ST_SetSRID(ST_MakePoint(-73.9855, 40.7580), 4326)::geography,
                 5000)
ORDER BY distance_m;
```

**Natural language**: "Show hospitals within 5km of Times Square"

### Attribute Filter Queries

```sql
-- Which parks are larger than 50 acres
SELECT name, park_type, area_acres
FROM geo_parks
WHERE area_acres > 50
ORDER BY area_acres DESC;
```

**Natural language**: "Which parks are larger than 50 acres?"

### Combined Spatial + Attribute Queries

```sql
-- Find restaurants in Manhattan with rating above 4
SELECT r.name, r.cuisine, r.rating, d.name as district
FROM geo_restaurants r
JOIN geo_districts d ON ST_Within(r.geom, d.geom)
WHERE d.borough = 'Manhattan' AND r.rating > 4.0
ORDER BY r.rating DESC;
```

**Natural language**: "Find restaurants in Manhattan with rating above 4"

### Spatial Intersection Queries

```sql
-- Show flood zones that intersect with districts
SELECT d.name as district, f.zone_code, f.flood_risk, f.risk_level
FROM geo_districts d
JOIN geo_flood_zones f ON ST_Intersects(d.geom, f.geom)
ORDER BY d.name;
```

**Natural language**: "Show flood zones that intersect residential districts"

## Clearing Seed Data

If you need to remove all seed data and start fresh:

```sql
-- WARNING: This will delete ALL data from these tables
TRUNCATE TABLE geo_parks, geo_restaurants, geo_hospitals, geo_districts, geo_flood_zones CASCADE;
```

Then re-run the seed file.

## Adding More Seed Data

To add additional seed data:

1. Create a new file: `002_additional_data.sql`
2. Follow the same format and PostGIS function usage
3. Keep data within NYC bounds for consistency
4. Update this README with new data descriptions

### Seed File Naming Convention

```
001_seed_geo_data.sql       # Initial core data
002_additional_parks.sql    # Additional data files (run in order)
003_transit_data.sql        # More specialized data
```

## Troubleshooting

### Error: "relation does not exist"

**Problem**: Tables haven't been created yet.

**Solution**: Run migrations first:
```bash
cd backend
alembic upgrade head
```

### Error: "function st_geomfromtext does not exist"

**Problem**: PostGIS extension not installed.

**Solution**: Install PostGIS:
```sql
CREATE EXTENSION IF NOT EXISTS postgis;
```

### Error: "duplicate key value violates unique constraint"

**Problem**: Seed data already exists.

**Solution**: Either:
- Truncate tables first (see "Clearing Seed Data" above)
- Or comment out the TRUNCATE line in the seed file if you want to keep existing data

### Geometries Not Displaying on Map

**Problem**: SRID mismatch or invalid geometries.

**Solution**: Verify geometries are valid:
```sql
-- Check for invalid geometries
SELECT 'parks' as table_name, COUNT(*) as invalid_count
FROM geo_parks WHERE NOT ST_IsValid(geom)
UNION ALL
SELECT 'restaurants', COUNT(*) FROM geo_restaurants WHERE NOT ST_IsValid(geom);
```

All seed geometries should be valid (count = 0).

## Data Sources

This seed data was created using:
- Realistic NYC landmark locations (Central Park, Times Square, etc.)
- Actual restaurant and hospital names (as of 2024)
- FEMA flood zone designations for coastal NYC areas
- NYC Parks Department data for park sizes and facilities

**Note**: This is sample data for testing only. For production use, import real datasets from NYC Open Data or other authoritative sources.

## Next Steps

After loading seed data:

1. Test the natural language query endpoint with sample queries
2. Verify results appear correctly on the Mapbox frontend
3. Test export functionality (GeoJSON, CSV, Shapefile)
4. Run integration tests against seeded data

## Contact

If you encounter issues with seed data or have questions, refer to:
- Main documentation: `/CLAUDE.md`
- Technical design: `/docs/TECHNICAL_DESIGN.md`
- Database schema: `/backend/app/models/`
