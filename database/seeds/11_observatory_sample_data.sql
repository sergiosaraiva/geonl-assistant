-- Observatory Sample Data Tables
-- Creates sample data for observatory datasets for development/testing

-- ============================================================================
-- NYC Census Tracts (Sample)
-- ============================================================================
DROP TABLE IF EXISTS observatory_demographics_nyc_census_tracts;
CREATE TABLE observatory_demographics_nyc_census_tracts (
    id SERIAL PRIMARY KEY,
    geom GEOMETRY(MultiPolygon, 4326) NOT NULL,
    tract_id VARCHAR(20) NOT NULL,
    population INTEGER,
    median_age DOUBLE PRECISION,
    median_income INTEGER,
    housing_units INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Sample Manhattan census tracts
INSERT INTO observatory_demographics_nyc_census_tracts (tract_id, population, median_age, median_income, housing_units, geom) VALUES
('36061000100', 3847, 35.2, 125000, 1823, ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0095 40.7070, -74.0050 40.7070, -74.0050 40.7105, -74.0095 40.7105, -74.0095 40.7070)))'), 4326)),
('36061000200', 5234, 38.7, 98000, 2456, ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0050 40.7070, -74.0005 40.7070, -74.0005 40.7105, -74.0050 40.7105, -74.0050 40.7070)))'), 4326)),
('36061000300', 4521, 42.1, 145000, 2012, ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0005 40.7070, -73.9960 40.7070, -73.9960 40.7105, -74.0005 40.7105, -74.0005 40.7070)))'), 4326)),
('36061000400', 6789, 32.5, 78000, 3245, ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9960 40.7070, -73.9915 40.7070, -73.9915 40.7105, -73.9960 40.7105, -73.9960 40.7070)))'), 4326)),
('36061000500', 4123, 41.8, 112000, 1987, ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0095 40.7105, -74.0050 40.7105, -74.0050 40.7140, -74.0095 40.7140, -74.0095 40.7105)))'), 4326)),
('36061000600', 3567, 36.4, 89000, 1678, ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0050 40.7105, -74.0005 40.7105, -74.0005 40.7140, -74.0050 40.7140, -74.0050 40.7105)))'), 4326)),
('36061000700', 5890, 29.3, 67000, 2890, ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0005 40.7105, -73.9960 40.7105, -73.9960 40.7140, -74.0005 40.7140, -74.0005 40.7105)))'), 4326)),
('36061000800', 4234, 44.2, 156000, 1923, ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9960 40.7105, -73.9915 40.7105, -73.9915 40.7140, -73.9960 40.7140, -73.9960 40.7105)))'), 4326)),
('36061000900', 7123, 33.1, 72000, 3456, ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9915 40.7070, -73.9870 40.7070, -73.9870 40.7105, -73.9915 40.7105, -73.9915 40.7070)))'), 4326)),
('36061001000', 5678, 37.9, 95000, 2678, ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9870 40.7070, -73.9825 40.7070, -73.9825 40.7105, -73.9870 40.7105, -73.9870 40.7070)))'), 4326));

CREATE INDEX idx_observatory_demographics_nyc_census_tracts_geom ON observatory_demographics_nyc_census_tracts USING GIST (geom);


-- ============================================================================
-- NYC Schools (Sample)
-- ============================================================================
DROP TABLE IF EXISTS observatory_points_of_interest_nyc_schools;
CREATE TABLE observatory_points_of_interest_nyc_schools (
    id SERIAL PRIMARY KEY,
    geom GEOMETRY(Point, 4326) NOT NULL,
    school_name VARCHAR(255) NOT NULL,
    school_type VARCHAR(50),
    address VARCHAR(255),
    borough VARCHAR(50),
    grades VARCHAR(50),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

INSERT INTO observatory_points_of_interest_nyc_schools (school_name, school_type, address, borough, grades, geom) VALUES
('PS 234 Independence School', 'Elementary', '292 Greenwich St', 'Manhattan', 'K-5', ST_SetSRID(ST_MakePoint(-74.0113, 40.7169), 4326)),
('IS 289', 'Middle', '201 Warren St', 'Manhattan', '6-8', ST_SetSRID(ST_MakePoint(-74.0098, 40.7145), 4326)),
('Stuyvesant High School', 'High', '345 Chambers St', 'Manhattan', '9-12', ST_SetSRID(ST_MakePoint(-74.0136, 40.7177), 4326)),
('PS 110 Florence Nightingale', 'Elementary', '285 Delancey St', 'Manhattan', 'K-5', ST_SetSRID(ST_MakePoint(-73.9865, 40.7163), 4326)),
('IS 131', 'Middle', '100 Hester St', 'Manhattan', '6-8', ST_SetSRID(ST_MakePoint(-73.9945, 40.7162), 4326)),
('Millennium High School', 'High', '75 Broad St', 'Manhattan', '9-12', ST_SetSRID(ST_MakePoint(-74.0112, 40.7052), 4326)),
('PS 276', 'Elementary', '1070 40th St', 'Brooklyn', 'K-5', ST_SetSRID(ST_MakePoint(-73.9945, 40.6452), 4326)),
('MS 51 William Alexander', 'Middle', '350 5th Ave', 'Brooklyn', '6-8', ST_SetSRID(ST_MakePoint(-73.9885, 40.6695), 4326)),
('Brooklyn Technical High School', 'High', '29 Fort Greene Pl', 'Brooklyn', '9-12', ST_SetSRID(ST_MakePoint(-73.9765, 40.6885), 4326)),
('PS 11', 'Elementary', '419 Waverly Ave', 'Brooklyn', 'K-5', ST_SetSRID(ST_MakePoint(-73.9725, 40.6892), 4326));

CREATE INDEX idx_observatory_points_of_interest_nyc_schools_geom ON observatory_points_of_interest_nyc_schools USING GIST (geom);


-- ============================================================================
-- NYC Subway Stations (Sample)
-- ============================================================================
DROP TABLE IF EXISTS observatory_infrastructure_nyc_subway_stations;
CREATE TABLE observatory_infrastructure_nyc_subway_stations (
    id SERIAL PRIMARY KEY,
    geom GEOMETRY(Point, 4326) NOT NULL,
    station_name VARCHAR(255) NOT NULL,
    lines VARCHAR(100),
    ada_accessible BOOLEAN DEFAULT false,
    borough VARCHAR(50),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

INSERT INTO observatory_infrastructure_nyc_subway_stations (station_name, lines, ada_accessible, borough, geom) VALUES
('Times Square - 42 St', '1,2,3,7,N,Q,R,W,S', true, 'Manhattan', ST_SetSRID(ST_MakePoint(-73.9871, 40.7559), 4326)),
('Grand Central - 42 St', '4,5,6,7,S', true, 'Manhattan', ST_SetSRID(ST_MakePoint(-73.9772, 40.7527), 4326)),
('34 St - Penn Station', '1,2,3,A,C,E', true, 'Manhattan', ST_SetSRID(ST_MakePoint(-73.9912, 40.7506), 4326)),
('14 St - Union Square', '4,5,6,L,N,Q,R,W', true, 'Manhattan', ST_SetSRID(ST_MakePoint(-73.9903, 40.7359), 4326)),
('Fulton St', '2,3,4,5,A,C,J,Z', true, 'Manhattan', ST_SetSRID(ST_MakePoint(-74.0065, 40.7101), 4326)),
('Wall St', '2,3', false, 'Manhattan', ST_SetSRID(ST_MakePoint(-74.0090, 40.7066), 4326)),
('Brooklyn Bridge - City Hall', '4,5,6,J,Z', false, 'Manhattan', ST_SetSRID(ST_MakePoint(-74.0037, 40.7128), 4326)),
('Atlantic Av - Barclays Ctr', '2,3,4,5,B,D,N,Q,R,W', true, 'Brooklyn', ST_SetSRID(ST_MakePoint(-73.9776, 40.6840), 4326)),
('Jay St - MetroTech', 'A,C,F,R', true, 'Brooklyn', ST_SetSRID(ST_MakePoint(-73.9857, 40.6923), 4326)),
('Court St', 'R,N,W', false, 'Brooklyn', ST_SetSRID(ST_MakePoint(-73.9916, 40.6941), 4326));

CREATE INDEX idx_observatory_infrastructure_nyc_subway_stations_geom ON observatory_infrastructure_nyc_subway_stations USING GIST (geom);


-- ============================================================================
-- NYC Parks and Green Spaces (Sample)
-- ============================================================================
DROP TABLE IF EXISTS observatory_environment_nyc_parks_greenspaces;
CREATE TABLE observatory_environment_nyc_parks_greenspaces (
    id SERIAL PRIMARY KEY,
    geom GEOMETRY(MultiPolygon, 4326) NOT NULL,
    park_name VARCHAR(255) NOT NULL,
    park_type VARCHAR(100),
    acres DOUBLE PRECISION,
    borough VARCHAR(50),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

INSERT INTO observatory_environment_nyc_parks_greenspaces (park_name, park_type, acres, borough, geom) VALUES
('Central Park', 'Park', 843.0, 'Manhattan', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9582 40.8005, -73.9495 40.7968, -73.9491 40.7648, -73.9812 40.7648, -73.9816 40.7968, -73.9582 40.8005)))'), 4326)),
('Prospect Park', 'Park', 585.0, 'Brooklyn', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9750 40.6710, -73.9600 40.6710, -73.9600 40.6550, -73.9750 40.6550, -73.9750 40.6710)))'), 4326)),
('Bryant Park', 'Park', 9.6, 'Manhattan', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9847 40.7545, -73.9823 40.7545, -73.9823 40.7533, -73.9847 40.7533, -73.9847 40.7545)))'), 4326)),
('Washington Square Park', 'Park', 9.75, 'Manhattan', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9988 40.7316, -73.9963 40.7316, -73.9963 40.7300, -73.9988 40.7300, -73.9988 40.7316)))'), 4326)),
('Battery Park', 'Park', 25.0, 'Manhattan', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0185 40.7033, -74.0135 40.7033, -74.0135 40.6990, -74.0185 40.6990, -74.0185 40.7033)))'), 4326)),
('Fort Greene Park', 'Park', 30.2, 'Brooklyn', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9770 40.6920, -73.9740 40.6920, -73.9740 40.6880, -73.9770 40.6880, -73.9770 40.6920)))'), 4326)),
('Union Square Park', 'Park', 6.5, 'Manhattan', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9917 40.7368, -73.9895 40.7368, -73.9895 40.7352, -73.9917 40.7352, -73.9917 40.7368)))'), 4326)),
('Madison Square Park', 'Park', 6.2, 'Manhattan', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9894 40.7425, -73.9871 40.7425, -73.9871 40.7411, -73.9894 40.7411, -73.9894 40.7425)))'), 4326)),
('Tompkins Square Park', 'Park', 10.5, 'Manhattan', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9836 40.7274, -73.9815 40.7274, -73.9815 40.7256, -73.9836 40.7256, -73.9836 40.7274)))'), 4326)),
('McCarren Park', 'Park', 35.0, 'Brooklyn', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9520 40.7210, -73.9480 40.7210, -73.9480 40.7180, -73.9520 40.7180, -73.9520 40.7210)))'), 4326));

CREATE INDEX idx_observatory_environment_nyc_parks_greenspaces_geom ON observatory_environment_nyc_parks_greenspaces USING GIST (geom);


-- ============================================================================
-- US County Boundaries (Sample - Northeast)
-- ============================================================================
DROP TABLE IF EXISTS observatory_administrative_us_county_boundaries;
CREATE TABLE observatory_administrative_us_county_boundaries (
    id SERIAL PRIMARY KEY,
    geom GEOMETRY(MultiPolygon, 4326) NOT NULL,
    county_fips VARCHAR(5) NOT NULL,
    county_name VARCHAR(100) NOT NULL,
    state_fips VARCHAR(2) NOT NULL,
    state_name VARCHAR(50) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

INSERT INTO observatory_administrative_us_county_boundaries (county_fips, county_name, state_fips, state_name, geom) VALUES
('36061', 'New York County', '36', 'New York', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0479 40.6829, -73.9068 40.7969, -73.9252 40.8776, -74.0200 40.8000, -74.0479 40.6829)))'), 4326)),
('36047', 'Kings County', '36', 'New York', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0420 40.5705, -73.8330 40.5705, -73.8330 40.7395, -74.0420 40.7395, -74.0420 40.5705)))'), 4326)),
('36081', 'Queens County', '36', 'New York', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9626 40.5421, -73.7004 40.5421, -73.7004 40.8013, -73.9626 40.8013, -73.9626 40.5421)))'), 4326)),
('36005', 'Bronx County', '36', 'New York', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9338 40.7855, -73.7654 40.7855, -73.7654 40.9176, -73.9338 40.9176, -73.9338 40.7855)))'), 4326)),
('36085', 'Richmond County', '36', 'New York', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.2557 40.4774, -74.0522 40.4774, -74.0522 40.6491, -74.2557 40.6491, -74.2557 40.4774)))'), 4326)),
('34017', 'Hudson County', '34', 'New Jersey', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.1557 40.6450, -74.0220 40.6450, -74.0220 40.7920, -74.1557 40.7920, -74.1557 40.6450)))'), 4326)),
('34013', 'Essex County', '34', 'New Jersey', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.3400 40.6577, -74.1200 40.6577, -74.1200 40.8600, -74.3400 40.8600, -74.3400 40.6577)))'), 4326)),
('34003', 'Bergen County', '34', 'New Jersey', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.2000 40.8000, -73.9000 40.8000, -73.9000 41.0900, -74.2000 41.0900, -74.2000 40.8000)))'), 4326)),
('09001', 'Fairfield County', '09', 'Connecticut', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.7280 41.0000, -73.0530 41.0000, -73.0530 41.3250, -73.7280 41.3250, -73.7280 41.0000)))'), 4326)),
('36119', 'Westchester County', '36', 'New York', ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9830 40.8855, -73.5830 40.8855, -73.5830 41.3655, -73.9830 41.3655, -73.9830 40.8855)))'), 4326));

CREATE INDEX idx_observatory_administrative_us_county_boundaries_geom ON observatory_administrative_us_county_boundaries USING GIST (geom);


-- Update row counts in catalog
UPDATE observatory_datasets SET row_count = 10 WHERE slug = 'nyc_census_tracts';
UPDATE observatory_datasets SET row_count = 10 WHERE slug = 'nyc_schools';
UPDATE observatory_datasets SET row_count = 10 WHERE slug = 'nyc_subway_stations';
UPDATE observatory_datasets SET row_count = 10 WHERE slug = 'nyc_parks_greenspaces';
UPDATE observatory_datasets SET row_count = 10 WHERE slug = 'us_county_boundaries';
