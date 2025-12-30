"""
Default system templates for common GIS analysis workflows.

These templates are seeded into the database and marked as system templates.
They provide out-of-the-box value for users to get started quickly.
"""

DEFAULT_TEMPLATES = [
    # ==========================================================================
    # RETAIL & REAL ESTATE
    # ==========================================================================
    {
        "name": "Site Selection Analysis",
        "slug": "site-selection",
        "short_description": "Find the best location for your new business based on multiple factors",
        "description": """
Analyze potential locations for a new business using comprehensive site scoring.
This template evaluates locations based on:
- Foot traffic and visibility
- Competition proximity
- Demographics and target market fit
- Accessibility (transit, parking)
- Complementary businesses nearby

The result is a ranked list of locations with scores and detailed breakdowns.
        """.strip(),
        "category": "retail_real_estate",
        "tags": ["retail", "real estate", "site selection", "scoring", "location intelligence"],
        "icon": "map-pin",
        "color": "#3B82F6",
        "featured_order": 1,
        "definition": {
            "steps": [
                {
                    "id": "business_type",
                    "type": "select",
                    "title": "Business Type",
                    "description": "What type of business are you opening?",
                    "field": "business_type",
                    "options": [
                        {"value": "restaurant", "label": "Restaurant", "description": "Full-service or fast-casual dining"},
                        {"value": "coffee_shop", "label": "Coffee Shop", "description": "Cafe or coffee house"},
                        {"value": "retail", "label": "Retail Store", "description": "General retail or specialty shop"},
                        {"value": "gym", "label": "Gym/Fitness", "description": "Fitness center or gym"},
                        {"value": "office", "label": "Office Space", "description": "Professional services office"},
                    ],
                    "validation": {"required": True},
                },
                {
                    "id": "search_area",
                    "type": "map_select",
                    "title": "Search Area",
                    "description": "Draw the area where you're looking for locations",
                    "field": "search_area",
                    "geometry_type": "polygon",
                    "validation": {"required": True},
                },
                {
                    "id": "priorities",
                    "type": "multi_select",
                    "title": "Key Priorities",
                    "description": "What matters most for your business?",
                    "field": "priorities",
                    "options": [
                        {"value": "foot_traffic", "label": "High Foot Traffic", "description": "Busy pedestrian areas"},
                        {"value": "low_competition", "label": "Low Competition", "description": "Few similar businesses"},
                        {"value": "parking", "label": "Parking Available", "description": "Customer parking access"},
                        {"value": "transit", "label": "Transit Access", "description": "Near public transportation"},
                        {"value": "demographics", "label": "Target Demographics", "description": "Match your customer profile"},
                    ],
                    "validation": {"required": False},
                },
            ],
            "workflow": {
                "goal_template": "Find the best {business_type} locations in the selected area",
                "required_layers": ["geo_restaurants", "geo_parks"],
                "operations": [
                    {"type": "site_selection", "params": {"business_type": "{business_type}"}},
                ],
            },
            "outputs": {
                "primary": "map",
                "include_table": True,
                "include_export": True,
                "visualization_type": "graduated",
            },
        },
    },
    {
        "name": "Competitor Mapping",
        "slug": "competitor-mapping",
        "short_description": "Map and analyze your competitors in any area",
        "description": """
Identify and visualize competitors in your target market.
This analysis helps you understand:
- Where competitors are located
- Market saturation by area
- Gaps in the market
- Distance between competitors
        """.strip(),
        "category": "retail_real_estate",
        "tags": ["competition", "market analysis", "retail", "mapping"],
        "icon": "users",
        "color": "#EF4444",
        "featured_order": 2,
        "definition": {
            "steps": [
                {
                    "id": "business_category",
                    "type": "select",
                    "title": "Business Category",
                    "description": "What type of competitors are you analyzing?",
                    "field": "business_category",
                    "options": [
                        {"value": "restaurant", "label": "Restaurants"},
                        {"value": "coffee", "label": "Coffee Shops"},
                        {"value": "retail", "label": "Retail Stores"},
                        {"value": "fitness", "label": "Gyms & Fitness"},
                        {"value": "healthcare", "label": "Healthcare"},
                    ],
                    "validation": {"required": True},
                },
                {
                    "id": "analysis_area",
                    "type": "map_select",
                    "title": "Analysis Area",
                    "description": "Draw the area to analyze",
                    "field": "analysis_area",
                    "geometry_type": "polygon",
                    "validation": {"required": True},
                },
                {
                    "id": "your_location",
                    "type": "location_select",
                    "title": "Your Location (Optional)",
                    "description": "Click on the map to mark your existing or planned location",
                    "field": "your_location",
                    "validation": {"required": False},
                },
            ],
            "workflow": {
                "goal_template": "Map all {business_category} competitors in the selected area",
                "required_layers": ["geo_restaurants"],
                "operations": [],
            },
            "outputs": {
                "primary": "map",
                "include_table": True,
                "include_export": True,
                "visualization_type": "cluster",
            },
        },
    },
    {
        "name": "Trade Area Analysis",
        "slug": "trade-area-analysis",
        "short_description": "Define and analyze your store's catchment area",
        "description": """
Understand who can reach your location and what the local market looks like.
This template creates drive-time or distance-based trade areas and analyzes:
- Population within catchment
- Demographics breakdown
- Points of interest
- Market potential
        """.strip(),
        "category": "retail_real_estate",
        "tags": ["trade area", "catchment", "demographics", "market analysis"],
        "icon": "circle",
        "color": "#8B5CF6",
        "featured_order": 3,
        "definition": {
            "steps": [
                {
                    "id": "location",
                    "type": "location_select",
                    "title": "Store Location",
                    "description": "Click on the map to select your store location",
                    "field": "location",
                    "validation": {"required": True},
                },
                {
                    "id": "travel_mode",
                    "type": "select",
                    "title": "Travel Mode",
                    "description": "How do your customers typically travel?",
                    "field": "travel_mode",
                    "options": [
                        {"value": "drive", "label": "Driving", "description": "Car or vehicle"},
                        {"value": "walk", "label": "Walking", "description": "Pedestrian"},
                        {"value": "bike", "label": "Cycling", "description": "Bicycle"},
                        {"value": "transit", "label": "Public Transit", "description": "Bus, subway, etc."},
                    ],
                    "validation": {"required": True},
                },
                {
                    "id": "travel_time",
                    "type": "number",
                    "title": "Travel Time (minutes)",
                    "description": "Maximum travel time to your location",
                    "field": "travel_time",
                    "default_value": 10,
                    "validation": {"required": True, "min_value": 1, "max_value": 60},
                },
            ],
            "workflow": {
                "goal_template": "Create {travel_time} minute {travel_mode} catchment for the selected location",
                "required_layers": [],
                "operations": [
                    {"type": "catchment", "params": {"mode": "{travel_mode}", "minutes": "{travel_time}"}},
                ],
            },
            "outputs": {
                "primary": "map",
                "include_table": True,
                "include_export": True,
                "visualization_type": "choropleth",
            },
        },
    },

    # ==========================================================================
    # LOGISTICS & OPERATIONS
    # ==========================================================================
    {
        "name": "Delivery Zone Optimization",
        "slug": "delivery-zone-optimization",
        "short_description": "Optimize delivery zones based on travel time and demand",
        "description": """
Create and optimize delivery zones for your business.
This template helps you:
- Define service areas based on travel time
- Balance workload across zones
- Identify underserved areas
- Optimize for delivery efficiency
        """.strip(),
        "category": "logistics_operations",
        "tags": ["delivery", "logistics", "zones", "optimization"],
        "icon": "truck",
        "color": "#F59E0B",
        "featured_order": 4,
        "definition": {
            "steps": [
                {
                    "id": "hub_location",
                    "type": "location_select",
                    "title": "Delivery Hub",
                    "description": "Select your warehouse or delivery hub location",
                    "field": "hub_location",
                    "validation": {"required": True},
                },
                {
                    "id": "max_delivery_time",
                    "type": "number",
                    "title": "Maximum Delivery Time (minutes)",
                    "description": "What's your target delivery time?",
                    "field": "max_delivery_time",
                    "default_value": 30,
                    "validation": {"required": True, "min_value": 5, "max_value": 120},
                },
                {
                    "id": "zone_count",
                    "type": "number",
                    "title": "Number of Zones",
                    "description": "How many delivery zones do you need?",
                    "field": "zone_count",
                    "default_value": 4,
                    "validation": {"required": True, "min_value": 2, "max_value": 10},
                },
            ],
            "workflow": {
                "goal_template": "Create {zone_count} delivery zones with {max_delivery_time} minute max travel time",
                "required_layers": [],
                "operations": [],
            },
            "outputs": {
                "primary": "map",
                "include_table": True,
                "include_export": True,
                "visualization_type": "choropleth",
            },
        },
    },
    {
        "name": "Fleet Coverage Analysis",
        "slug": "fleet-coverage",
        "short_description": "Analyze how well your fleet covers your service area",
        "description": """
Understand your fleet's coverage and identify gaps.
This analysis shows:
- Areas covered by each vehicle/team
- Coverage overlap
- Service gaps
- Response time estimates
        """.strip(),
        "category": "logistics_operations",
        "tags": ["fleet", "coverage", "service area", "operations"],
        "icon": "map",
        "color": "#10B981",
        "definition": {
            "steps": [
                {
                    "id": "service_area",
                    "type": "map_select",
                    "title": "Service Area",
                    "description": "Draw your total service area",
                    "field": "service_area",
                    "geometry_type": "polygon",
                    "validation": {"required": True},
                },
                {
                    "id": "coverage_radius",
                    "type": "number",
                    "title": "Coverage Radius (km)",
                    "description": "How far can each unit service?",
                    "field": "coverage_radius",
                    "default_value": 5,
                    "validation": {"required": True, "min_value": 1, "max_value": 50},
                },
            ],
            "workflow": {
                "goal_template": "Analyze fleet coverage within the selected service area",
                "required_layers": [],
                "operations": [],
            },
            "outputs": {
                "primary": "map",
                "include_table": True,
                "include_export": True,
            },
        },
    },

    # ==========================================================================
    # MARKETING & SALES
    # ==========================================================================
    {
        "name": "Customer Density Map",
        "slug": "customer-density",
        "short_description": "Visualize where your customers are concentrated",
        "description": """
Create a heatmap showing customer concentration.
Upload your customer data or use your existing layers to:
- Identify customer hotspots
- Find underserved areas
- Plan marketing campaigns
- Optimize store locations
        """.strip(),
        "category": "marketing_sales",
        "tags": ["customers", "density", "heatmap", "marketing"],
        "icon": "users",
        "color": "#EC4899",
        "featured_order": 5,
        "definition": {
            "steps": [
                {
                    "id": "customer_layer",
                    "type": "layer_select",
                    "title": "Customer Data",
                    "description": "Select your customer locations layer",
                    "field": "customer_layer",
                    "validation": {"required": True},
                },
                {
                    "id": "analysis_area",
                    "type": "map_select",
                    "title": "Analysis Area",
                    "description": "Draw the area to analyze (optional - defaults to all data)",
                    "field": "analysis_area",
                    "geometry_type": "polygon",
                    "validation": {"required": False},
                },
            ],
            "workflow": {
                "goal_template": "Create customer density map from {customer_layer}",
                "required_layers": [],
                "operations": [],
            },
            "outputs": {
                "primary": "map",
                "include_table": False,
                "include_export": True,
                "visualization_type": "heatmap",
            },
        },
    },
    {
        "name": "Territory Planning",
        "slug": "territory-planning",
        "short_description": "Divide areas into balanced sales territories",
        "description": """
Create balanced sales territories based on your criteria.
This template helps you:
- Divide regions into territories
- Balance by population, businesses, or potential
- Visualize territory boundaries
- Export for sales team assignment
        """.strip(),
        "category": "marketing_sales",
        "tags": ["territory", "sales", "planning", "division"],
        "icon": "grid",
        "color": "#6366F1",
        "definition": {
            "steps": [
                {
                    "id": "region",
                    "type": "map_select",
                    "title": "Region to Divide",
                    "description": "Draw the region to divide into territories",
                    "field": "region",
                    "geometry_type": "polygon",
                    "validation": {"required": True},
                },
                {
                    "id": "territory_count",
                    "type": "number",
                    "title": "Number of Territories",
                    "description": "How many territories do you need?",
                    "field": "territory_count",
                    "default_value": 5,
                    "validation": {"required": True, "min_value": 2, "max_value": 20},
                },
                {
                    "id": "balance_by",
                    "type": "select",
                    "title": "Balance Criteria",
                    "description": "What should territories be balanced by?",
                    "field": "balance_by",
                    "options": [
                        {"value": "area", "label": "Equal Area", "description": "Same geographic size"},
                        {"value": "population", "label": "Population", "description": "Similar population counts"},
                        {"value": "businesses", "label": "Business Count", "description": "Similar number of businesses"},
                    ],
                    "validation": {"required": True},
                },
            ],
            "workflow": {
                "goal_template": "Create {territory_count} territories balanced by {balance_by}",
                "required_layers": [],
                "operations": [],
            },
            "outputs": {
                "primary": "map",
                "include_table": True,
                "include_export": True,
                "visualization_type": "choropleth",
            },
        },
    },

    # ==========================================================================
    # PUBLIC SECTOR
    # ==========================================================================
    {
        "name": "Emergency Response Planning",
        "slug": "emergency-response",
        "short_description": "Plan emergency response coverage and identify gaps",
        "description": """
Analyze emergency service coverage in your jurisdiction.
This template helps emergency planners:
- Map response time zones
- Identify coverage gaps
- Analyze population coverage
- Plan facility locations
        """.strip(),
        "category": "public_sector",
        "tags": ["emergency", "response", "public safety", "planning"],
        "icon": "alert-triangle",
        "color": "#DC2626",
        "definition": {
            "steps": [
                {
                    "id": "service_type",
                    "type": "select",
                    "title": "Service Type",
                    "description": "What type of emergency service?",
                    "field": "service_type",
                    "options": [
                        {"value": "fire", "label": "Fire Department"},
                        {"value": "ems", "label": "EMS/Ambulance"},
                        {"value": "police", "label": "Police"},
                        {"value": "hospital", "label": "Hospital"},
                    ],
                    "validation": {"required": True},
                },
                {
                    "id": "jurisdiction",
                    "type": "map_select",
                    "title": "Jurisdiction",
                    "description": "Draw your jurisdiction boundary",
                    "field": "jurisdiction",
                    "geometry_type": "polygon",
                    "validation": {"required": True},
                },
                {
                    "id": "response_target",
                    "type": "number",
                    "title": "Target Response Time (minutes)",
                    "description": "What's your target response time?",
                    "field": "response_target",
                    "default_value": 5,
                    "validation": {"required": True, "min_value": 1, "max_value": 30},
                },
            ],
            "workflow": {
                "goal_template": "Analyze {service_type} response coverage with {response_target} minute target",
                "required_layers": ["geo_hospitals"],
                "operations": [],
            },
            "outputs": {
                "primary": "map",
                "include_table": True,
                "include_export": True,
                "visualization_type": "choropleth",
            },
        },
    },
    {
        "name": "Risk Assessment Map",
        "slug": "risk-assessment",
        "short_description": "Create a comprehensive risk assessment for any location",
        "description": """
Evaluate multiple risk factors for locations.
This template assesses:
- Flood risk from flood zones
- Crime risk from incident data
- Competition/market risk
- Economic indicators
        """.strip(),
        "category": "public_sector",
        "tags": ["risk", "assessment", "hazard", "planning"],
        "icon": "shield",
        "color": "#7C3AED",
        "featured_order": 6,
        "definition": {
            "steps": [
                {
                    "id": "assessment_area",
                    "type": "map_select",
                    "title": "Assessment Area",
                    "description": "Draw the area to assess",
                    "field": "assessment_area",
                    "geometry_type": "polygon",
                    "validation": {"required": True},
                },
                {
                    "id": "risk_types",
                    "type": "multi_select",
                    "title": "Risk Types to Assess",
                    "description": "Select which risks to evaluate",
                    "field": "risk_types",
                    "options": [
                        {"value": "flood", "label": "Flood Risk", "description": "Proximity to flood zones"},
                        {"value": "crime", "label": "Crime Risk", "description": "Crime incident density"},
                        {"value": "competition", "label": "Competition Risk", "description": "Market saturation"},
                        {"value": "economic", "label": "Economic Risk", "description": "Economic indicators"},
                    ],
                    "validation": {"required": True},
                },
            ],
            "workflow": {
                "goal_template": "Create risk assessment map for selected area",
                "required_layers": ["geo_flood_zones"],
                "operations": [
                    {"type": "risk_assessment", "params": {"risk_types": "{risk_types}"}},
                ],
            },
            "outputs": {
                "primary": "map",
                "include_table": True,
                "include_export": True,
                "visualization_type": "choropleth",
            },
        },
    },
    {
        "name": "Infrastructure Gap Analysis",
        "slug": "infrastructure-gaps",
        "short_description": "Find areas underserved by public infrastructure",
        "description": """
Identify gaps in public infrastructure coverage.
Analyze coverage of:
- Schools and education
- Healthcare facilities
- Parks and recreation
- Public transportation
        """.strip(),
        "category": "public_sector",
        "tags": ["infrastructure", "gaps", "public services", "coverage"],
        "icon": "building",
        "color": "#059669",
        "definition": {
            "steps": [
                {
                    "id": "infrastructure_type",
                    "type": "select",
                    "title": "Infrastructure Type",
                    "description": "What infrastructure to analyze?",
                    "field": "infrastructure_type",
                    "options": [
                        {"value": "schools", "label": "Schools"},
                        {"value": "hospitals", "label": "Healthcare Facilities"},
                        {"value": "parks", "label": "Parks & Recreation"},
                        {"value": "transit", "label": "Public Transit"},
                    ],
                    "validation": {"required": True},
                },
                {
                    "id": "study_area",
                    "type": "map_select",
                    "title": "Study Area",
                    "description": "Draw the area to analyze",
                    "field": "study_area",
                    "geometry_type": "polygon",
                    "validation": {"required": True},
                },
                {
                    "id": "access_distance",
                    "type": "number",
                    "title": "Access Distance (km)",
                    "description": "What distance is considered 'accessible'?",
                    "field": "access_distance",
                    "default_value": 2,
                    "validation": {"required": True, "min_value": 0.5, "max_value": 10},
                },
            ],
            "workflow": {
                "goal_template": "Find areas more than {access_distance}km from nearest {infrastructure_type}",
                "required_layers": ["geo_hospitals", "geo_parks"],
                "operations": [],
            },
            "outputs": {
                "primary": "map",
                "include_table": True,
                "include_export": True,
                "visualization_type": "choropleth",
            },
        },
    },

    # ==========================================================================
    # GENERAL ANALYSIS
    # ==========================================================================
    {
        "name": "Buffer Analysis",
        "slug": "buffer-analysis",
        "short_description": "Create buffers around features and analyze what's inside",
        "description": """
A flexible buffer analysis tool.
Create distance buffers around any features and analyze:
- What falls within the buffer
- Population counts
- Points of interest
- Other spatial features
        """.strip(),
        "category": "custom",
        "tags": ["buffer", "proximity", "analysis", "general"],
        "icon": "circle",
        "color": "#64748B",
        "definition": {
            "steps": [
                {
                    "id": "center_type",
                    "type": "select",
                    "title": "Buffer Center",
                    "description": "What to create buffers around?",
                    "field": "center_type",
                    "options": [
                        {"value": "point", "label": "A Point", "description": "Click on map to select"},
                        {"value": "layer", "label": "A Layer", "description": "All features in a layer"},
                        {"value": "selection", "label": "Selected Features", "description": "Features you select"},
                    ],
                    "validation": {"required": True},
                },
                {
                    "id": "center_point",
                    "type": "location_select",
                    "title": "Center Point",
                    "description": "Click to select the buffer center",
                    "field": "center_point",
                    "show_if": {"center_type": "point"},
                    "validation": {"required": False},
                },
                {
                    "id": "center_layer",
                    "type": "layer_select",
                    "title": "Source Layer",
                    "description": "Select layer to buffer",
                    "field": "center_layer",
                    "show_if": {"center_type": "layer"},
                    "validation": {"required": False},
                },
                {
                    "id": "buffer_distance",
                    "type": "number",
                    "title": "Buffer Distance (meters)",
                    "description": "How far should the buffer extend?",
                    "field": "buffer_distance",
                    "default_value": 500,
                    "validation": {"required": True, "min_value": 10, "max_value": 50000},
                },
            ],
            "workflow": {
                "goal_template": "Create {buffer_distance}m buffer and analyze contents",
                "required_layers": [],
                "operations": [
                    {"type": "buffer", "params": {"distance_meters": "{buffer_distance}"}},
                ],
            },
            "outputs": {
                "primary": "map",
                "include_table": True,
                "include_export": True,
            },
        },
    },
    {
        "name": "Proximity Search",
        "slug": "proximity-search",
        "short_description": "Find features within a distance of a location",
        "description": """
Simple proximity search tool.
Find all features of a type within a specified distance:
- Restaurants near a location
- Hospitals within radius
- Any layer features nearby
        """.strip(),
        "category": "custom",
        "tags": ["proximity", "search", "nearby", "distance"],
        "icon": "search",
        "color": "#0EA5E9",
        "definition": {
            "steps": [
                {
                    "id": "search_center",
                    "type": "location_select",
                    "title": "Search From",
                    "description": "Click on the map to select search center",
                    "field": "search_center",
                    "validation": {"required": True},
                },
                {
                    "id": "search_layer",
                    "type": "layer_select",
                    "title": "Search For",
                    "description": "What type of features are you looking for?",
                    "field": "search_layer",
                    "validation": {"required": True},
                },
                {
                    "id": "search_distance",
                    "type": "number",
                    "title": "Search Distance (meters)",
                    "description": "Maximum distance from center",
                    "field": "search_distance",
                    "default_value": 1000,
                    "validation": {"required": True, "min_value": 100, "max_value": 50000},
                },
            ],
            "workflow": {
                "goal_template": "Find all {search_layer} within {search_distance}m",
                "required_layers": [],
                "operations": [],
            },
            "outputs": {
                "primary": "map",
                "include_table": True,
                "include_export": True,
            },
        },
    },
]


def get_default_templates() -> list[dict]:
    """Get all default templates."""
    return DEFAULT_TEMPLATES
