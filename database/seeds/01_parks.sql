-- NYC Parks Sample Data
-- Real coordinates for major NYC parks

INSERT INTO geo_parks (name, park_type, area_acres, city, state, geom) VALUES
-- Manhattan Parks
('Central Park', 'Urban Park', 843.0, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9582 40.8005, -73.9495 40.7968, -73.9491 40.7648, -73.9812 40.7648, -73.9816 40.7968, -73.9582 40.8005)))'), 4326)),
('Bryant Park', 'Urban Park', 9.6, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9847 40.7545, -73.9823 40.7545, -73.9823 40.7533, -73.9847 40.7533, -73.9847 40.7545)))'), 4326)),
('Washington Square Park', 'Urban Park', 9.75, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9988 40.7316, -73.9963 40.7316, -73.9963 40.7300, -73.9988 40.7300, -73.9988 40.7316)))'), 4326)),
('Madison Square Park', 'Urban Park', 6.2, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9894 40.7425, -73.9871 40.7425, -73.9871 40.7411, -73.9894 40.7411, -73.9894 40.7425)))'), 4326)),
('Tompkins Square Park', 'Urban Park', 10.5, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9836 40.7274, -73.9815 40.7274, -73.9815 40.7256, -73.9836 40.7256, -73.9836 40.7274)))'), 4326)),
('Battery Park', 'Urban Park', 25.0, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.0185 40.7033, -74.0135 40.7033, -74.0135 40.6990, -74.0185 40.6990, -74.0185 40.7033)))'), 4326)),
('Union Square Park', 'Urban Park', 6.5, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9917 40.7368, -73.9895 40.7368, -73.9895 40.7352, -73.9917 40.7352, -73.9917 40.7368)))'), 4326)),
('Riverside Park', 'Urban Park', 330.0, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9850 40.8030, -73.9730 40.8030, -73.9700 40.7700, -73.9820 40.7700, -73.9850 40.8030)))'), 4326)),
('Carl Schurz Park', 'Urban Park', 14.9, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9447 40.7760, -73.9420 40.7760, -73.9420 40.7730, -73.9447 40.7730, -73.9447 40.7760)))'), 4326)),
('Morningside Park', 'Urban Park', 30.0, 'New York', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9590 40.8070, -73.9560 40.8070, -73.9560 40.7990, -73.9590 40.7990, -73.9590 40.8070)))'), 4326)),

-- Brooklyn Parks
('Prospect Park', 'Urban Park', 585.0, 'Brooklyn', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9750 40.6710, -73.9600 40.6710, -73.9600 40.6550, -73.9750 40.6550, -73.9750 40.6710)))'), 4326)),
('Brooklyn Bridge Park', 'Urban Park', 85.0, 'Brooklyn', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9970 40.7010, -73.9890 40.7010, -73.9890 40.6920, -73.9970 40.6920, -73.9970 40.7010)))'), 4326)),
('Fort Greene Park', 'Urban Park', 30.2, 'Brooklyn', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9770 40.6920, -73.9740 40.6920, -73.9740 40.6880, -73.9770 40.6880, -73.9770 40.6920)))'), 4326)),
('McCarren Park', 'Urban Park', 35.0, 'Brooklyn', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9520 40.7210, -73.9480 40.7210, -73.9480 40.7180, -73.9520 40.7180, -73.9520 40.7210)))'), 4326)),

-- Queens Parks
('Flushing Meadows Corona Park', 'Urban Park', 897.0, 'Queens', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.8500 40.7550, -73.8200 40.7550, -73.8200 40.7300, -73.8500 40.7300, -73.8500 40.7550)))'), 4326)),
('Astoria Park', 'Urban Park', 59.96, 'Queens', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.9280 40.7790, -73.9200 40.7790, -73.9200 40.7720, -73.9280 40.7720, -73.9280 40.7790)))'), 4326)),

-- Bronx Parks
('Van Cortlandt Park', 'Urban Park', 1146.0, 'Bronx', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.8950 40.9050, -73.8700 40.9050, -73.8700 40.8800, -73.8950 40.8800, -73.8950 40.9050)))'), 4326)),
('Pelham Bay Park', 'Urban Park', 2772.0, 'Bronx', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.8100 40.8700, -73.7800 40.8700, -73.7800 40.8400, -73.8100 40.8400, -73.8100 40.8700)))'), 4326)),
('Bronx Zoo', 'Zoo', 265.0, 'Bronx', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-73.8800 40.8550, -73.8600 40.8550, -73.8600 40.8450, -73.8800 40.8450, -73.8800 40.8550)))'), 4326)),

-- Staten Island
('Clove Lakes Park', 'Urban Park', 198.0, 'Staten Island', 'NY',
 ST_SetSRID(ST_GeomFromText('MULTIPOLYGON(((-74.1170 40.6210, -74.1080 40.6210, -74.1080 40.6120, -74.1170 40.6120, -74.1170 40.6210)))'), 4326))
;
