-- Initialize PostGIS extensions
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_topology;
CREATE EXTENSION IF NOT EXISTS fuzzystrmatch;
CREATE EXTENSION IF NOT EXISTS postgis_tiger_geocoder;

-- Create schema for geographic data
CREATE SCHEMA IF NOT EXISTS geo;

-- Grant permissions
GRANT ALL ON SCHEMA geo TO postgres;
GRANT ALL ON SCHEMA public TO postgres;

-- Create sample tables (will be populated by seed script)

-- Parks table
CREATE TABLE IF NOT EXISTS geo_parks (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    park_type VARCHAR(100),
    area_acres NUMERIC(12, 2),
    address VARCHAR(500),
    city VARCHAR(100),
    state VARCHAR(50),
    zip_code VARCHAR(20),
    geom GEOMETRY(MultiPolygon, 4326),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Restaurants table
CREATE TABLE IF NOT EXISTS geo_restaurants (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    cuisine VARCHAR(100),
    price_range VARCHAR(10),
    rating NUMERIC(2, 1),
    address VARCHAR(500),
    city VARCHAR(100),
    state VARCHAR(50),
    zip_code VARCHAR(20),
    phone VARCHAR(20),
    geom GEOMETRY(Point, 4326),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Hospitals table
CREATE TABLE IF NOT EXISTS geo_hospitals (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    hospital_type VARCHAR(100),
    beds INTEGER,
    emergency_services BOOLEAN DEFAULT FALSE,
    address VARCHAR(500),
    city VARCHAR(100),
    state VARCHAR(50),
    zip_code VARCHAR(20),
    phone VARCHAR(20),
    geom GEOMETRY(Point, 4326),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Districts/Neighborhoods table
CREATE TABLE IF NOT EXISTS geo_districts (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    district_type VARCHAR(100),
    population INTEGER,
    area_sq_miles NUMERIC(10, 2),
    city VARCHAR(100),
    state VARCHAR(50),
    geom GEOMETRY(MultiPolygon, 4326),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Flood zones table
CREATE TABLE IF NOT EXISTS geo_flood_zones (
    id SERIAL PRIMARY KEY,
    zone_id VARCHAR(50) NOT NULL,
    flood_zone VARCHAR(20),
    zone_subtype VARCHAR(50),
    risk_level VARCHAR(50),
    source VARCHAR(100),
    geom GEOMETRY(MultiPolygon, 4326),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Users table (for authentication)
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    hashed_password VARCHAR(255),  -- NULL for OAuth users
    name VARCHAR(255),
    provider VARCHAR(50) DEFAULT 'credentials',  -- 'credentials' or 'google'
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Query log table
CREATE TABLE IF NOT EXISTS query_logs (
    id SERIAL PRIMARY KEY,
    user_id UUID REFERENCES users(id),
    session_id UUID,
    user_query TEXT NOT NULL,
    parsed_intent JSONB,
    generated_sql TEXT,
    execution_time_ms INTEGER,
    result_count INTEGER,
    success BOOLEAN DEFAULT TRUE,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create spatial indexes
CREATE INDEX IF NOT EXISTS idx_parks_geom ON geo_parks USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_restaurants_geom ON geo_restaurants USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_hospitals_geom ON geo_hospitals USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_districts_geom ON geo_districts USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_flood_zones_geom ON geo_flood_zones USING GIST (geom);

-- Create text search indexes
CREATE INDEX IF NOT EXISTS idx_parks_name ON geo_parks USING GIN (to_tsvector('english', name));
CREATE INDEX IF NOT EXISTS idx_restaurants_name ON geo_restaurants USING GIN (to_tsvector('english', name));
CREATE INDEX IF NOT EXISTS idx_hospitals_name ON geo_hospitals USING GIN (to_tsvector('english', name));
CREATE INDEX IF NOT EXISTS idx_districts_name ON geo_districts USING GIN (to_tsvector('english', name));

-- User indexes
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_query_logs_user ON query_logs(user_id);
CREATE INDEX IF NOT EXISTS idx_query_logs_session ON query_logs(session_id);

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Create triggers for updated_at
CREATE TRIGGER update_parks_updated_at BEFORE UPDATE ON geo_parks
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_restaurants_updated_at BEFORE UPDATE ON geo_restaurants
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_hospitals_updated_at BEFORE UPDATE ON geo_hospitals
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_districts_updated_at BEFORE UPDATE ON geo_districts
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_flood_zones_updated_at BEFORE UPDATE ON geo_flood_zones
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Helpful views
CREATE OR REPLACE VIEW v_layer_summary AS
SELECT
    'parks' as layer_name,
    COUNT(*) as feature_count,
    'MultiPolygon' as geometry_type
FROM geo_parks
UNION ALL
SELECT
    'restaurants',
    COUNT(*),
    'Point'
FROM geo_restaurants
UNION ALL
SELECT
    'hospitals',
    COUNT(*),
    'Point'
FROM geo_hospitals
UNION ALL
SELECT
    'districts',
    COUNT(*),
    'MultiPolygon'
FROM geo_districts
UNION ALL
SELECT
    'flood_zones',
    COUNT(*),
    'MultiPolygon'
FROM geo_flood_zones;

COMMENT ON VIEW v_layer_summary IS 'Summary of all geographic layers and their feature counts';
