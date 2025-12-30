-- NYC Hospitals Sample Data
-- Major hospitals across NYC boroughs

INSERT INTO geo_hospitals (name, hospital_type, beds, emergency_services, address, city, state, geom) VALUES
-- Manhattan Hospitals
('NewYork-Presbyterian Hospital', 'General', 2478, true, '525 E 68th St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9535, 40.7649), 4326)),
('Mount Sinai Hospital', 'General', 1171, true, '1 Gustave L Levy Pl', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9527, 40.7905), 4326)),
('NYU Langone Health', 'General', 1069, true, '550 1st Ave', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9744, 40.7421), 4326)),
('Bellevue Hospital Center', 'General', 844, true, '462 1st Ave', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9757, 40.7390), 4326)),
('Memorial Sloan Kettering', 'Cancer Center', 471, false, '1275 York Ave', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9566, 40.7645), 4326)),
('Lenox Hill Hospital', 'General', 652, true, '100 E 77th St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9602, 40.7746), 4326)),
('Hospital for Special Surgery', 'Orthopedic', 205, false, '535 E 70th St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9530, 40.7656), 4326)),
('Mount Sinai Beth Israel', 'General', 799, true, '281 1st Ave', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9820, 40.7316), 4326)),
('Mount Sinai West', 'General', 514, true, '1000 10th Ave', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9931, 40.7690), 4326)),
('Harlem Hospital Center', 'General', 286, true, '506 Lenox Ave', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9403, 40.8142), 4326)),
('Metropolitan Hospital Center', 'General', 338, true, '1901 1st Ave', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9434, 40.7857), 4326)),

-- Brooklyn Hospitals
('NewYork-Presbyterian Brooklyn', 'General', 591, true, '506 6th St', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9797, 40.6717), 4326)),
('Maimonides Medical Center', 'General', 711, true, '4802 10th Ave', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9978, 40.6390), 4326)),
('Kings County Hospital Center', 'General', 627, true, '451 Clarkson Ave', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9436, 40.6556), 4326)),
('Brooklyn Hospital Center', 'General', 464, true, '121 DeKalb Ave', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9780, 40.6908), 4326)),
('Wyckoff Heights Medical Center', 'General', 324, true, '374 Stockholm St', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9163, 40.7027), 4326)),
('Woodhull Medical Center', 'General', 323, true, '760 Broadway', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9400, 40.6990), 4326)),
('SUNY Downstate Medical Center', 'Teaching', 376, true, '450 Clarkson Ave', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9440, 40.6555), 4326)),
('Coney Island Hospital', 'General', 371, true, '2601 Ocean Pkwy', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9682, 40.5782), 4326)),

-- Queens Hospitals
('NewYork-Presbyterian Queens', 'General', 535, true, '56-45 Main St', 'Queens', 'NY',
 ST_SetSRID(ST_MakePoint(-73.8298, 40.7552), 4326)),
('Queens Hospital Center', 'General', 219, true, '82-68 164th St', 'Queens', 'NY',
 ST_SetSRID(ST_MakePoint(-73.8014, 40.7148), 4326)),
('Elmhurst Hospital Center', 'General', 545, true, '79-01 Broadway', 'Queens', 'NY',
 ST_SetSRID(ST_MakePoint(-73.8856, 40.7446), 4326)),
('Jamaica Hospital Medical Center', 'General', 424, true, '8900 Van Wyck Expy', 'Queens', 'NY',
 ST_SetSRID(ST_MakePoint(-73.8107, 40.7008), 4326)),
('Long Island Jewish Medical Center', 'General', 583, true, '270-05 76th Ave', 'Queens', 'NY',
 ST_SetSRID(ST_MakePoint(-73.7146, 40.7376), 4326)),

-- Bronx Hospitals
('Montefiore Medical Center', 'General', 1491, true, '111 E 210th St', 'Bronx', 'NY',
 ST_SetSRID(ST_MakePoint(-73.8776, 40.8815), 4326)),
('Jacobi Medical Center', 'General', 457, true, '1400 Pelham Pkwy S', 'Bronx', 'NY',
 ST_SetSRID(ST_MakePoint(-73.8506, 40.8575), 4326)),
('Lincoln Medical Center', 'General', 362, true, '234 E 149th St', 'Bronx', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9240, 40.8166), 4326)),
('Bronx-Lebanon Hospital', 'General', 972, true, '1650 Grand Concourse', 'Bronx', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9110, 40.8400), 4326)),
('St. Barnabas Hospital', 'General', 422, true, '4422 3rd Ave', 'Bronx', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9018, 40.8546), 4326)),

-- Staten Island Hospitals
('Staten Island University Hospital', 'General', 714, true, '475 Seaview Ave', 'Staten Island', 'NY',
 ST_SetSRID(ST_MakePoint(-74.0860, 40.5810), 4326)),
('Richmond University Medical Center', 'General', 448, true, '355 Bard Ave', 'Staten Island', 'NY',
 ST_SetSRID(ST_MakePoint(-74.1090, 40.6360), 4326))
;
