-- NYC Districts/Neighborhoods Sample Data
-- Major neighborhoods across NYC

INSERT INTO geo_districts (name, district_type, population, city, state, geom) VALUES
-- Manhattan
('Upper East Side', 'Neighborhood', 217140, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9700 40.7900, -73.9400 40.7900, -73.9400 40.7600, -73.9700 40.7600, -73.9700 40.7900)))'), 4326)),
('Upper West Side', 'Neighborhood', 209084, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9900 40.8000, -73.9700 40.8000, -73.9700 40.7700, -73.9900 40.7700, -73.9900 40.8000)))'), 4326)),
('Midtown', 'Neighborhood', 28630, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0000 40.7700, -73.9700 40.7700, -73.9700 40.7500, -74.0000 40.7500, -74.0000 40.7700)))'), 4326)),
('Chelsea', 'Neighborhood', 47153, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0100 40.7500, -73.9900 40.7500, -73.9900 40.7350, -74.0100 40.7350, -74.0100 40.7500)))'), 4326)),
('Greenwich Village', 'Neighborhood', 44403, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0100 40.7400, -73.9900 40.7400, -73.9900 40.7250, -74.0100 40.7250, -74.0100 40.7400)))'), 4326)),
('East Village', 'Neighborhood', 44136, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9950 40.7350, -73.9750 40.7350, -73.9750 40.7200, -73.9950 40.7200, -73.9950 40.7350)))'), 4326)),
('SoHo', 'Neighborhood', 14428, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0050 40.7300, -73.9950 40.7300, -73.9950 40.7200, -74.0050 40.7200, -74.0050 40.7300)))'), 4326)),
('Tribeca', 'Neighborhood', 17362, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0150 40.7200, -74.0000 40.7200, -74.0000 40.7100, -74.0150 40.7100, -74.0150 40.7200)))'), 4326)),
('Financial District', 'Neighborhood', 61000, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0200 40.7100, -74.0000 40.7100, -74.0000 40.7000, -74.0200 40.7000, -74.0200 40.7100)))'), 4326)),
('Chinatown', 'Neighborhood', 95000, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0020 40.7200, -73.9950 40.7200, -73.9950 40.7130, -74.0020 40.7130, -74.0020 40.7200)))'), 4326)),
('Harlem', 'Neighborhood', 200000, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9700 40.8300, -73.9300 40.8300, -73.9300 40.7900, -73.9700 40.7900, -73.9700 40.8300)))'), 4326)),

-- Brooklyn
('Williamsburg', 'Neighborhood', 78676, 'Brooklyn', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9700 40.7200, -73.9400 40.7200, -73.9400 40.7000, -73.9700 40.7000, -73.9700 40.7200)))'), 4326)),
('DUMBO', 'Neighborhood', 5000, 'Brooklyn', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9970 40.7050, -73.9870 40.7050, -73.9870 40.6980, -73.9970 40.6980, -73.9970 40.7050)))'), 4326)),
('Brooklyn Heights', 'Neighborhood', 22866, 'Brooklyn', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0000 40.7000, -73.9900 40.7000, -73.9900 40.6900, -74.0000 40.6900, -74.0000 40.7000)))'), 4326)),
('Park Slope', 'Neighborhood', 62200, 'Brooklyn', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9900 40.6800, -73.9700 40.6800, -73.9700 40.6600, -73.9900 40.6600, -73.9900 40.6800)))'), 4326)),
('Prospect Heights', 'Neighborhood', 20000, 'Brooklyn', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9750 40.6850, -73.9600 40.6850, -73.9600 40.6700, -73.9750 40.6700, -73.9750 40.6850)))'), 4326)),

-- Queens
('Long Island City', 'Neighborhood', 65000, 'Queens', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9600 40.7600, -73.9300 40.7600, -73.9300 40.7350, -73.9600 40.7350, -73.9600 40.7600)))'), 4326)),
('Astoria', 'Neighborhood', 78793, 'Queens', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9400 40.7800, -73.9100 40.7800, -73.9100 40.7550, -73.9400 40.7550, -73.9400 40.7800)))'), 4326)),
('Flushing', 'Neighborhood', 176142, 'Queens', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.8400 40.7700, -73.8000 40.7700, -73.8000 40.7500, -73.8400 40.7500, -73.8400 40.7700)))'), 4326)),

-- Bronx
('South Bronx', 'Neighborhood', 125000, 'Bronx', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9400 40.8300, -73.9000 40.8300, -73.9000 40.8000, -73.9400 40.8000, -73.9400 40.8300)))'), 4326)),
('Riverdale', 'Neighborhood', 47850, 'Bronx', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9200 40.9100, -73.8900 40.9100, -73.8900 40.8800, -73.9200 40.8800, -73.9200 40.9100)))'), 4326))
;
