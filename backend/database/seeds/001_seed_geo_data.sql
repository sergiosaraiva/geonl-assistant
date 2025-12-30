-- ============================================================================
-- NLGIS Assistant - Seed Data for NYC GIS Tables
-- ============================================================================
-- This file populates sample data for all GIS tables in the NYC area
-- All geometries use SRID 4326 (WGS84)
-- Geographic bounds: -74.05 to -73.90 longitude, 40.70 to 40.85 latitude
-- ============================================================================

-- ============================================================================
-- DISTRICTS (Neighborhoods)
-- Columns: id, name, district_type, population, city, state, geom
-- ============================================================================
INSERT INTO geo_districts (id, name, district_type, population, city, state, geom, created_at, updated_at)
VALUES
  -- Manhattan neighborhoods
  (gen_random_uuid(), 'Upper West Side', 'neighborhood', 210000, 'New York', 'NY',
   ST_GeomFromText('POLYGON((-73.990 40.765, -73.958 40.765, -73.958 40.805, -73.990 40.805, -73.990 40.765))', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Upper East Side', 'neighborhood', 220000, 'New York', 'NY',
   ST_GeomFromText('POLYGON((-73.958 40.765, -73.945 40.765, -73.945 40.795, -73.958 40.795, -73.958 40.765))', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Midtown Manhattan', 'business', 28000, 'New York', 'NY',
   ST_GeomFromText('POLYGON((-73.995 40.745, -73.970 40.745, -73.970 40.765, -73.995 40.765, -73.995 40.745))', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Chelsea', 'neighborhood', 50000, 'New York', 'NY',
   ST_GeomFromText('POLYGON((-74.010 40.740, -73.990 40.740, -73.990 40.755, -74.010 40.755, -74.010 40.740))', 4326),
   NOW(), NOW()),

  -- Brooklyn neighborhoods
  (gen_random_uuid(), 'Williamsburg', 'neighborhood', 150000, 'Brooklyn', 'NY',
   ST_GeomFromText('POLYGON((-73.970 40.700, -73.940 40.700, -73.940 40.725, -73.970 40.725, -73.970 40.700))', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'DUMBO', 'business', 5000, 'Brooklyn', 'NY',
   ST_GeomFromText('POLYGON((-73.995 40.700, -73.985 40.700, -73.985 40.706, -73.995 40.706, -73.995 40.700))', 4326),
   NOW(), NOW());

-- ============================================================================
-- PARKS
-- Columns: id, name, park_type, area_acres, city, state, geom
-- ============================================================================
INSERT INTO geo_parks (id, name, park_type, area_acres, city, state, geom, created_at, updated_at)
VALUES
  -- Major parks
  (gen_random_uuid(), 'Central Park', 'city', 843.0, 'New York', 'NY',
   ST_GeomFromText('POLYGON((-73.973 40.764, -73.958 40.764, -73.958 40.800, -73.973 40.800, -73.973 40.764))', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Riverside Park', 'city', 330.0, 'New York', 'NY',
   ST_GeomFromText('POLYGON((-73.991 40.770, -73.988 40.770, -73.988 40.810, -73.991 40.810, -73.991 40.770))', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Brooklyn Bridge Park', 'waterfront', 85.0, 'Brooklyn', 'NY',
   ST_GeomFromText('POLYGON((-73.998 40.700, -73.996 40.700, -73.996 40.706, -73.998 40.706, -73.998 40.700))', 4326),
   NOW(), NOW()),

  -- Medium parks
  (gen_random_uuid(), 'Bryant Park', 'city', 9.6, 'New York', 'NY',
   ST_GeomFromText('POLYGON((-73.9845 40.7535, -73.9835 40.7535, -73.9835 40.7545, -73.9845 40.7545, -73.9845 40.7535))', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Madison Square Park', 'city', 6.2, 'New York', 'NY',
   ST_GeomFromText('POLYGON((-73.9890 40.7420, -73.9875 40.7420, -73.9875 40.7430, -73.9890 40.7430, -73.9890 40.7420))', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Washington Square Park', 'city', 9.75, 'New York', 'NY',
   ST_GeomFromText('POLYGON((-73.9985 40.7305, -73.9970 40.7305, -73.9970 40.7315, -73.9985 40.7315, -73.9985 40.7305))', 4326),
   NOW(), NOW()),

  -- Small neighborhood parks
  (gen_random_uuid(), 'Tompkins Square Park', 'neighborhood', 10.5, 'New York', 'NY',
   ST_GeomFromText('POLYGON((-73.9820 40.7265, -73.9805 40.7265, -73.9805 40.7275, -73.9820 40.7275, -73.9820 40.7265))', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Carl Schurz Park', 'neighborhood', 14.9, 'New York', 'NY',
   ST_GeomFromText('POLYGON((-73.9460 40.7735, -73.9445 40.7735, -73.9445 40.7755, -73.9460 40.7755, -73.9460 40.7735))', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Fort Greene Park', 'neighborhood', 30.2, 'Brooklyn', 'NY',
   ST_GeomFromText('POLYGON((-73.9770 40.6895, -73.9750 40.6895, -73.9750 40.6920, -73.9770 40.6920, -73.9770 40.6895))', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'McCarren Park', 'neighborhood', 35.0, 'Brooklyn', 'NY',
   ST_GeomFromText('POLYGON((-73.9530 40.7205, -73.9480 40.7205, -73.9480 40.7230, -73.9530 40.7230, -73.9530 40.7205))', 4326),
   NOW(), NOW());

-- ============================================================================
-- RESTAURANTS
-- Columns: id, name, cuisine, rating, price_range, address, city, state, geom
-- ============================================================================
INSERT INTO geo_restaurants (id, name, cuisine, rating, price_range, address, city, state, geom, created_at, updated_at)
VALUES
  -- Fine dining
  (gen_random_uuid(), 'Le Bernardin', 'French', 4.9, '$$$$', '155 W 51st St', 'New York', 'NY',
   ST_GeomFromText('POINT(-73.9819 40.7617)', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Eleven Madison Park', 'American', 4.8, '$$$$', '11 Madison Ave', 'New York', 'NY',
   ST_GeomFromText('POINT(-73.9871 40.7416)', 4326),
   NOW(), NOW()),

  -- Italian restaurants
  (gen_random_uuid(), 'Carbone', 'Italian', 4.7, '$$$', '181 Thompson St', 'New York', 'NY',
   ST_GeomFromText('POINT(-73.9995 40.7277)', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'L''Artusi', 'Italian', 4.5, '$$$', '228 W 10th St', 'New York', 'NY',
   ST_GeomFromText('POINT(-74.0030 40.7339)', 4326),
   NOW(), NOW()),

  -- Casual dining
  (gen_random_uuid(), 'Joe''s Pizza', 'Pizza', 4.6, '$', '7 Carmine St', 'New York', 'NY',
   ST_GeomFromText('POINT(-74.0007 40.7305)', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Katz''s Delicatessen', 'Deli', 4.5, '$$', '205 E Houston St', 'New York', 'NY',
   ST_GeomFromText('POINT(-73.9874 40.7223)', 4326),
   NOW(), NOW()),

  -- Asian restaurants
  (gen_random_uuid(), 'Momofuku Noodle Bar', 'Asian', 4.4, '$$', '171 1st Ave', 'New York', 'NY',
   ST_GeomFromText('POINT(-73.9840 40.7295)', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Xi''an Famous Foods', 'Chinese', 4.5, '$', '81 St Marks Pl', 'New York', 'NY',
   ST_GeomFromText('POINT(-73.9863 40.7278)', 4326),
   NOW(), NOW()),

  -- Mexican
  (gen_random_uuid(), 'Los Tacos No. 1', 'Mexican', 4.6, '$', '75 9th Ave', 'New York', 'NY',
   ST_GeomFromText('POINT(-74.0049 40.7424)', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Cosme', 'Mexican', 4.6, '$$$', '35 E 21st St', 'New York', 'NY',
   ST_GeomFromText('POINT(-73.9888 40.7394)', 4326),
   NOW(), NOW()),

  -- Vegan/Vegetarian
  (gen_random_uuid(), 'Dirt Candy', 'Vegan', 4.4, '$$$', '86 Allen St', 'New York', 'NY',
   ST_GeomFromText('POINT(-73.9910 40.7183)', 4326),
   NOW(), NOW()),

  -- Steakhouse
  (gen_random_uuid(), 'Peter Luger', 'Steakhouse', 4.3, '$$$$', '178 Broadway', 'Brooklyn', 'NY',
   ST_GeomFromText('POINT(-73.9627 40.7099)', 4326),
   NOW(), NOW()),

  -- Seafood
  (gen_random_uuid(), 'Grand Central Oyster Bar', 'Seafood', 4.2, '$$$', '89 E 42nd St', 'New York', 'NY',
   ST_GeomFromText('POINT(-73.9772 40.7527)', 4326),
   NOW(), NOW()),

  -- Brooklyn spots
  (gen_random_uuid(), 'Juliana''s Pizza', 'Pizza', 4.7, '$$', '19 Old Fulton St', 'Brooklyn', 'NY',
   ST_GeomFromText('POINT(-73.9934 40.7027)', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Roberta''s', 'Pizza', 4.5, '$$', '261 Moore St', 'Brooklyn', 'NY',
   ST_GeomFromText('POINT(-73.9336 40.7050)', 4326),
   NOW(), NOW());

-- ============================================================================
-- HOSPITALS
-- Columns: id, name, hospital_type, beds, emergency_services, address, city, state, geom
-- ============================================================================
INSERT INTO geo_hospitals (id, name, hospital_type, beds, emergency_services, address, city, state, geom, created_at, updated_at)
VALUES
  -- Major hospitals
  (gen_random_uuid(), 'NewYork-Presbyterian Hospital', 'general', 2478, true, '525 E 68th St', 'New York', 'NY',
   ST_GeomFromText('POINT(-73.9537 40.7649)', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Mount Sinai Hospital', 'general', 1134, true, '1 Gustave L Levy Pl', 'New York', 'NY',
   ST_GeomFromText('POINT(-73.9526 40.7899)', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'NYU Langone Medical Center', 'general', 1200, true, '550 1st Ave', 'New York', 'NY',
   ST_GeomFromText('POINT(-73.9741 40.7420)', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Bellevue Hospital', 'general', 827, true, '462 1st Ave', 'New York', 'NY',
   ST_GeomFromText('POINT(-73.9754 40.7390)', 4326),
   NOW(), NOW()),

  -- Specialty hospitals
  (gen_random_uuid(), 'Memorial Sloan Kettering Cancer Center', 'cancer', 514, false, '1275 York Ave', 'New York', 'NY',
   ST_GeomFromText('POINT(-73.9562 40.7644)', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Hospital for Special Surgery', 'orthopedic', 215, false, '535 E 70th St', 'New York', 'NY',
   ST_GeomFromText('POINT(-73.9534 40.7656)', 4326),
   NOW(), NOW()),

  -- Brooklyn hospitals
  (gen_random_uuid(), 'Brooklyn Hospital Center', 'general', 464, true, '121 DeKalb Ave', 'Brooklyn', 'NY',
   ST_GeomFromText('POINT(-73.9780 40.6905)', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'Maimonides Medical Center', 'general', 711, true, '4802 10th Ave', 'Brooklyn', 'NY',
   ST_GeomFromText('POINT(-74.0030 40.6350)', 4326),
   NOW(), NOW());

-- ============================================================================
-- FLOOD ZONES
-- Columns: id, zone_id, flood_zone, zone_subtype, risk_level, geom
-- ============================================================================
INSERT INTO geo_flood_zones (id, zone_id, flood_zone, zone_subtype, risk_level, geom, created_at, updated_at)
VALUES
  -- High risk coastal areas
  (gen_random_uuid(), 'NYC-FZ-001', 'AE', 'coastal', 'high',
   ST_GeomFromText('POLYGON((-74.020 40.700, -74.000 40.700, -74.000 40.715, -74.020 40.715, -74.020 40.700))', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'NYC-FZ-002', 'VE', 'wave_action', 'high',
   ST_GeomFromText('POLYGON((-74.018 40.695, -74.000 40.695, -74.000 40.702, -74.018 40.702, -74.018 40.695))', 4326),
   NOW(), NOW()),

  -- Moderate risk areas
  (gen_random_uuid(), 'NYC-FZ-003', 'AE', 'riverine', 'moderate',
   ST_GeomFromText('POLYGON((-74.012 40.740, -74.002 40.740, -74.002 40.755, -74.012 40.755, -74.012 40.740))', 4326),
   NOW(), NOW()),

  (gen_random_uuid(), 'NYC-FZ-004', 'X', 'shaded', 'low',
   ST_GeomFromText('POLYGON((-73.970 40.700, -73.960 40.700, -73.960 40.715, -73.970 40.715, -73.970 40.700))', 4326),
   NOW(), NOW());

-- ============================================================================
-- Verification queries (run after seeding to verify data)
-- ============================================================================
-- SELECT 'Districts' as table_name, COUNT(*) as count FROM geo_districts
-- UNION ALL SELECT 'Parks', COUNT(*) FROM geo_parks
-- UNION ALL SELECT 'Restaurants', COUNT(*) FROM geo_restaurants
-- UNION ALL SELECT 'Hospitals', COUNT(*) FROM geo_hospitals
-- UNION ALL SELECT 'Flood Zones', COUNT(*) FROM geo_flood_zones;
--
-- Expected: Districts=6, Parks=10, Restaurants=15, Hospitals=8, Flood Zones=4
-- Total: 43 records
