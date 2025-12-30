-- NYC Flood Zones Sample Data
-- Based on FEMA flood zone designations for NYC coastal areas

INSERT INTO geo_flood_zones (zone_id, flood_zone, zone_subtype, risk_level, geom) VALUES
-- Manhattan Coastal Areas
('NYC-FZ-001', 'AE', 'Coastal', 'High',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0250 40.7100, -74.0150 40.7100, -74.0150 40.6980, -74.0250 40.6980, -74.0250 40.7100)))'), 4326)),
('NYC-FZ-002', 'VE', 'Coastal', 'High',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0200 40.7050, -74.0100 40.7050, -74.0100 40.7000, -74.0200 40.7000, -74.0200 40.7050)))'), 4326)),
('NYC-FZ-003', 'AE', 'Riverine', 'High',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9500 40.7700, -73.9400 40.7700, -73.9400 40.7600, -73.9500 40.7600, -73.9500 40.7700)))'), 4326)),

-- Brooklyn Coastal Areas
('NYC-FZ-004', 'AE', 'Coastal', 'High',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0100 40.7000, -73.9900 40.7000, -73.9900 40.6850, -74.0100 40.6850, -74.0100 40.7000)))'), 4326)),
('NYC-FZ-005', 'VE', 'Coastal', 'High',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0000 40.5900, -73.9700 40.5900, -73.9700 40.5700, -74.0000 40.5700, -74.0000 40.5900)))'), 4326)),
('NYC-FZ-006', 'AE', 'Coastal', 'High',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.8800 40.5900, -73.8500 40.5900, -73.8500 40.5700, -73.8800 40.5700, -73.8800 40.5900)))'), 4326)),
('NYC-FZ-007', 'X', 'Moderate', 'Moderate',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9500 40.6400, -73.9200 40.6400, -73.9200 40.6200, -73.9500 40.6200, -73.9500 40.6400)))'), 4326)),

-- Queens Coastal Areas
('NYC-FZ-008', 'AE', 'Coastal', 'High',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.8400 40.7900, -73.8100 40.7900, -73.8100 40.7700, -73.8400 40.7700, -73.8400 40.7900)))'), 4326)),
('NYC-FZ-009', 'VE', 'Coastal', 'High',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.7800 40.6200, -73.7500 40.6200, -73.7500 40.5900, -73.7800 40.5900, -73.7800 40.6200)))'), 4326)),
('NYC-FZ-010', 'AE', 'Coastal', 'High',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.8600 40.6100, -73.8200 40.6100, -73.8200 40.5800, -73.8600 40.5800, -73.8600 40.6100)))'), 4326)),

-- Bronx Coastal Areas
('NYC-FZ-011', 'AE', 'Coastal', 'High',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.8200 40.8700, -73.7900 40.8700, -73.7900 40.8500, -73.8200 40.8500, -73.8200 40.8700)))'), 4326)),
('NYC-FZ-012', 'VE', 'Coastal', 'High',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.8100 40.8100, -73.7800 40.8100, -73.7800 40.7900, -73.8100 40.7900, -73.8100 40.8100)))'), 4326)),

-- Staten Island Coastal Areas
('NYC-FZ-013', 'AE', 'Coastal', 'High',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.1500 40.5800, -74.1200 40.5800, -74.1200 40.5500, -74.1500 40.5500, -74.1500 40.5800)))'), 4326)),
('NYC-FZ-014', 'VE', 'Coastal', 'High',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.2000 40.5200, -74.1700 40.5200, -74.1700 40.5000, -74.2000 40.5000, -74.2000 40.5200)))'), 4326)),
('NYC-FZ-015', 'X', 'Moderate', 'Moderate',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.1300 40.6200, -74.1000 40.6200, -74.1000 40.6000, -74.1300 40.6000, -74.1300 40.6200)))'), 4326))
;
