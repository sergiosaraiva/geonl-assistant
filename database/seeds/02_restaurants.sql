-- NYC Restaurants Sample Data
-- Mix of cuisines across Manhattan and Brooklyn

INSERT INTO geo_restaurants (name, cuisine, rating, price_range, address, city, state, geom) VALUES
-- Near Central Park
('Le Bernardin', 'French', 4.8, '$$$', '155 W 51st St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9819, 40.7615), 4326)),
('The Modern', 'American', 4.6, '$$$', '9 W 53rd St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9775, 40.7614), 4326)),
('Jean-Georges', 'French', 4.7, '$$$', '1 Central Park W', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9810, 40.7690), 4326)),
('Per Se', 'French', 4.9, '$$$', '10 Columbus Cir', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9834, 40.7682), 4326)),

-- Times Square Area
('Joe''s Pizza', 'Pizza', 4.5, '$', '7 Carmine St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-74.0027, 40.7308), 4326)),
('Shake Shack Times Square', 'American', 4.3, '$$', '691 8th Ave', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9893, 40.7568), 4326)),
('Carmine''s', 'Italian', 4.4, '$$', '200 W 44th St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9876, 40.7570), 4326)),
('Junior''s Restaurant', 'American', 4.2, '$$', '1515 Broadway', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9861, 40.7580), 4326)),

-- East Village / Lower East Side
('Katz''s Delicatessen', 'Deli', 4.6, '$$', '205 E Houston St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9874, 40.7223), 4326)),
('Russ & Daughters Cafe', 'Deli', 4.5, '$$', '127 Orchard St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9892, 40.7197), 4326)),
('Momofuku Noodle Bar', 'Asian', 4.4, '$$', '171 1st Ave', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9844, 40.7294), 4326)),
('Xi''an Famous Foods', 'Chinese', 4.5, '$', '81 St Marks Pl', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9862, 40.7274), 4326)),

-- SoHo / Tribeca
('Balthazar', 'French', 4.4, '$$$', '80 Spring St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9970, 40.7229), 4326)),
('Nobu', 'Japanese', 4.6, '$$$', '195 Broadway', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-74.0070, 40.7114), 4326)),
('Blue Ribbon Sushi', 'Japanese', 4.5, '$$$', '119 Sullivan St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-74.0028, 40.7261), 4326)),
('The Dutch', 'American', 4.3, '$$$', '131 Sullivan St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-74.0026, 40.7254), 4326)),

-- Midtown
('Eataly NYC Flatiron', 'Italian', 4.3, '$$', '200 5th Ave', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9896, 40.7420), 4326)),
('Gramercy Tavern', 'American', 4.7, '$$$', '42 E 20th St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9883, 40.7387), 4326)),
('Eleven Madison Park', 'American', 4.8, '$$$', '11 Madison Ave', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9872, 40.7417), 4326)),
('ABC Kitchen', 'American', 4.5, '$$$', '35 E 18th St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9897, 40.7380), 4326)),

-- Chinatown / Little Italy
('Lombardi''s Pizza', 'Pizza', 4.3, '$$', '32 Spring St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9955, 40.7216), 4326)),
('Nom Wah Tea Parlor', 'Chinese', 4.4, '$$', '13 Doyers St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9980, 40.7138), 4326)),
('Wo Hop', 'Chinese', 4.2, '$', '17 Mott St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9977, 40.7145), 4326)),
('Ferrara Bakery & Cafe', 'Italian', 4.3, '$$', '195 Grand St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9967, 40.7186), 4326)),

-- Upper West Side
('Barney Greengrass', 'Deli', 4.5, '$$', '541 Amsterdam Ave', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9747, 40.7891), 4326)),
('Absolute Bagels', 'Deli', 4.6, '$', '2788 Broadway', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9686, 40.8040), 4326)),
('Jacob''s Pickles', 'American', 4.4, '$$', '509 Amsterdam Ave', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9751, 40.7871), 4326)),

-- Brooklyn - Williamsburg
('Peter Luger Steak House', 'Steakhouse', 4.7, '$$$', '178 Broadway', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9625, 40.7098), 4326)),
('Diner', 'American', 4.3, '$$', '85 Broadway', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9640, 40.7108), 4326)),
('Smorgasburg', 'Food Market', 4.4, '$$', '90 Kent Ave', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9618, 40.7218), 4326)),

-- Brooklyn - DUMBO / Downtown
('Juliana''s Pizza', 'Pizza', 4.7, '$$', '19 Old Fulton St', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9933, 40.7026), 4326)),
('Grimaldi''s Pizzeria', 'Pizza', 4.4, '$$', '1 Front St', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9936, 40.7027), 4326)),
('River Cafe', 'American', 4.6, '$$$', '1 Water St', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9943, 40.7034), 4326)),

-- Brooklyn - Park Slope / Prospect Heights
('Al di La Trattoria', 'Italian', 4.5, '$$', '248 5th Ave', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9821, 40.6754), 4326)),
('Olmsted', 'American', 4.6, '$$$', '659 Vanderbilt Ave', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9688, 40.6768), 4326)),
('Tom''s Restaurant', 'Diner', 4.5, '$', '782 Washington Ave', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9640, 40.6738), 4326)),

-- Various Pizza Places (for "pizza" searches)
('Di Fara Pizza', 'Pizza', 4.6, '$$', '1424 Avenue J', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9615, 40.6252), 4326)),
('L&B Spumoni Gardens', 'Pizza', 4.5, '$$', '2725 86th St', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9815, 40.5943), 4326)),
('Totonno''s Pizzeria Napolitano', 'Pizza', 4.4, '$$', '1524 Neptune Ave', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9838, 40.5782), 4326)),
('Prince Street Pizza', 'Pizza', 4.5, '$', '27 Prince St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9946, 40.7229), 4326)),
('Patsy''s Pizzeria', 'Pizza', 4.3, '$$', '2287 1st Ave', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9407, 40.7819), 4326)),

-- Various Sushi/Japanese
('Sushi Nakazawa', 'Japanese', 4.8, '$$$', '23 Commerce St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-74.0034, 40.7318), 4326)),
('Sushi Yasuda', 'Japanese', 4.7, '$$$', '204 E 43rd St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9749, 40.7517), 4326)),
('Tanoshi Sushi', 'Japanese', 4.6, '$$', '1372 York Ave', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9507, 40.7711), 4326)),

-- Coffee/Cafe
('Stumptown Coffee Roasters', 'Coffee', 4.4, '$', '18 W 29th St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9890, 40.7455), 4326)),
('Blue Bottle Coffee', 'Coffee', 4.3, '$', '450 W 15th St', 'New York', 'NY',
 ST_SetSRID(ST_MakePoint(-74.0056, 40.7424), 4326)),
('Devocion Coffee', 'Coffee', 4.5, '$', '69 Grand St', 'Brooklyn', 'NY',
 ST_SetSRID(ST_MakePoint(-73.9636, 40.7148), 4326))
;
