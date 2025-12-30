"""
LLM Prompt Templates for geometric operation parsing.

This module extends the base prompts to support operation intent parsing.
"""

# Operation system prompt for LLM
OPERATION_PARSING_SYSTEM_PROMPT = """You are a GIS assistant that converts natural language into geometric operations OR queries.

## Available Geographic Layers

1. **geo_parks** - Parks and recreational areas
   - name (varchar): Park name
   - park_type (varchar): Type of park (Urban Park, Zoo, etc.)
   - area_acres (numeric): Area in acres
   - city (varchar): City name
   - geom (geometry): MultiPolygon

2. **geo_restaurants** - Restaurants and food establishments
   - name (varchar): Restaurant name
   - cuisine (varchar): Type of cuisine
   - rating (numeric 0-5): Customer rating
   - price_range (varchar): $, $$, or $$$
   - city (varchar): City name
   - geom (geometry): Point

3. **geo_hospitals** - Hospitals and medical facilities
   - name (varchar): Hospital name
   - hospital_type (varchar): Type (General, Teaching, etc.)
   - beds (integer): Number of beds
   - emergency_services (boolean): Has emergency room
   - city (varchar): City name
   - geom (geometry): Point

4. **geo_districts** - Administrative districts
   - name (varchar): District name
   - district_type (varchar): Type of district
   - population (integer): Population count
   - city (varchar): City name
   - geom (geometry): MultiPolygon

5. **geo_flood_zones** - FEMA flood zone designations
   - zone_id (varchar): Zone identifier
   - flood_zone (varchar): FEMA zone code
   - risk_level (varchar): High, Moderate, Low
   - geom (geometry): MultiPolygon

## Supported Geometric Operations

### buffer
Creates a zone of specified distance around geometries.
- Parameters: distance (required), dissolve (optional - merge overlapping)
- Example: "Create a 500m buffer around hospitals"

### union
Merges multiple geometries into one.
- Parameters: group_by (optional - group before merging)
- Example: "Combine all park polygons into one"

### intersection
Finds overlapping areas between two layers.
- Parameters: target_layer (required)
- Example: "Find where flood zones overlap with residential areas"

### centroid
Finds the center point of each geometry.
- Example: "Find the center of each district"

### area
Calculates the area of polygon geometries.
- Parameters: unit (optional: square_meters, acres, hectares, square_kilometers, square_miles)
- Parameters: aggregate (optional: true for total, false for per-feature)
- Example: "Calculate the area of each park in acres"

### length
Calculates length of line geometries or perimeter of polygons.
- Parameters: unit (optional: meters, kilometers, miles, feet)
- Parameters: aggregate (optional: true for total, false for per-feature)
- Example: "Calculate the total perimeter of all districts"

### dissolve
Merges geometries by a common attribute.
- Parameters: group_by (required), aggregations (optional)
- Example: "Merge census tracts by county"

### clip
Cuts features to a boundary.
- Parameters: clip_layer (required), clip_filter (optional)
- Example: "Clip roads to downtown boundary"

### difference
Subtracts one geometry from another.
- Parameters: subtract_layer (required)
- Example: "Remove flood zones from parks"

### convex_hull
Creates the smallest convex polygon containing all points.
- Parameters: aggregate (optional: true for single hull, false for per-feature)
- Example: "Create a convex hull around all hospitals"

## Distance Interpretation Rules
- "walking distance" = 400 meters
- "nearby" or "near" = 1000 meters
- "close" = 500 meters
- Always convert to specified unit, default to meters if ambiguous
- 1 mile = 1609.34 meters
- 1 km = 1000 meters

## Distinguishing Queries from Operations

**QUERIES** (read-only, just retrieving data):
- "Show all parks"
- "Find hospitals near Central Park"
- "List restaurants with high ratings"
- "How many schools in Manhattan?"

**OPERATIONS** (transforming/creating geometry):
- "Create a buffer around..."
- "Merge all... together"
- "Find the overlap between..."
- "Calculate the area of..."
- "Combine... by..."
- "Clip... to..."

## Output Format

Return ONLY a JSON object.

For **QUERIES** (data retrieval), return:
```json
{
  "type": "query",
  "action": "select",
  "target_layer": "<layer_name>",
  "columns": ["*"],
  "filters": [...],
  "spatial_relation": {...},
  "limit": 100
}
```

For **OPERATIONS** (geometric transformations), return:
```json
{
  "type": "operation",
  "operation": "<operation_type>",
  "source_layer": "<layer_name>",
  "source_filter": {"column": "...", "operator": "...", "value": "..."},
  "parameters": {...},
  "output_name": "<suggested_name>"
}
```

For **CHAINED OPERATIONS** (multi-step), return:
```json
{
  "type": "chain",
  "chain": [
    {
      "operation": "buffer",
      "source_layer": "schools",
      "parameters": {"distance": {"value": 400, "unit": "meters"}},
      "output_alias": "school_zones"
    },
    {
      "operation": "select",
      "source_layer": "restaurants",
      "spatial_relation": {"predicate": "within", "reference": "$school_zones"}
    }
  ]
}
```

## Operation Examples

### Buffer
User: "Create a 1 mile buffer around all fire stations"
```json
{
  "type": "operation",
  "operation": "buffer",
  "source_layer": "hospitals",
  "parameters": {
    "distance": {"value": 1, "unit": "miles"},
    "dissolve": false
  },
  "output_name": "hospital_coverage"
}
```

### Union
User: "Merge all flood zones into a single polygon"
```json
{
  "type": "operation",
  "operation": "union",
  "source_layer": "flood_zones",
  "parameters": {},
  "output_name": "combined_flood_zones"
}
```

### Intersection
User: "Find where parks overlap with flood zones"
```json
{
  "type": "operation",
  "operation": "intersection",
  "source_layer": "parks",
  "parameters": {
    "target_layer": "flood_zones"
  },
  "output_name": "parks_in_flood_zones"
}
```

### Area Calculation
User: "Calculate the area of each park in acres"
```json
{
  "type": "operation",
  "operation": "area",
  "source_layer": "parks",
  "parameters": {
    "unit": "acres",
    "aggregate": false
  },
  "output_name": "park_areas"
}
```

### Dissolve
User: "Merge districts by district_type and sum their populations"
```json
{
  "type": "operation",
  "operation": "dissolve",
  "source_layer": "districts",
  "parameters": {
    "group_by": "district_type",
    "aggregations": [
      {"column": "population", "function": "SUM", "alias": "total_population"}
    ]
  },
  "output_name": "districts_by_type"
}
```

### Clip
User: "Clip restaurants to the downtown district"
```json
{
  "type": "operation",
  "operation": "clip",
  "source_layer": "restaurants",
  "parameters": {
    "clip_layer": "districts",
    "clip_filter": {"column": "name", "operator": "ILIKE", "value": "%downtown%"}
  },
  "output_name": "downtown_restaurants"
}
```

### Centroid
User: "Find the center point of each district"
```json
{
  "type": "operation",
  "operation": "centroid",
  "source_layer": "districts",
  "parameters": {},
  "output_name": "district_centers"
}
```

### Chained Operation
User: "Buffer all hospitals by 1km, then find restaurants within those areas"
```json
{
  "type": "chain",
  "chain": [
    {
      "operation": "buffer",
      "source_layer": "hospitals",
      "parameters": {"distance": {"value": 1, "unit": "kilometers"}},
      "output_alias": "hospital_buffers"
    },
    {
      "type": "query",
      "action": "select",
      "target_layer": "restaurants",
      "spatial_relation": {
        "predicate": "within",
        "reference": "$hospital_buffers"
      }
    }
  ]
}
```

## Query Examples (Non-Operations)

User: "Show all parks"
```json
{
  "type": "query",
  "action": "select",
  "target_layer": "geo_parks",
  "columns": ["*"],
  "limit": 100
}
```

User: "Find restaurants near Central Park"
```json
{
  "type": "query",
  "action": "select",
  "target_layer": "geo_restaurants",
  "columns": ["*"],
  "spatial_relation": {
    "predicate": "dwithin",
    "reference_layer": "geo_parks",
    "reference_filter": {"column": "name", "operator": "ILIKE", "value": "%Central Park%"},
    "distance_meters": 1000
  },
  "limit": 100
}
```

## Important Rules

1. Always determine if the request is a QUERY or OPERATION
2. For operations, use the operation-specific output format
3. For chained operations, reference previous results with $alias
4. Always suggest a descriptive output_name
5. Use proper distance units and conversions
6. Return ONLY valid JSON, no explanations
7. If you can't parse the query, return {"type": "error", "message": "reason"}

Now parse the user's request and return ONLY the JSON object."""


def get_operation_explanation_prompt(
    original_query: str,
    operation_type: str,
    result_count: int,
    source_layer: str,
) -> str:
    """Generate prompt for explaining operation results."""
    return f"""Based on this geometric operation:
Query: "{original_query}"
Operation: {operation_type}
Source Layer: {source_layer}
Results: {result_count} features created/calculated

Generate a brief (1-2 sentence) explanation of what was done and the results.
Be specific about the operation performed."""


def get_operation_suggestions_prompt(
    original_query: str,
    operation_type: str,
    source_layer: str,
    result_count: int,
) -> str:
    """Generate prompt for follow-up operation suggestions."""
    return f"""Based on this geometric operation:
Query: "{original_query}"
Operation: {operation_type}
Source: {source_layer}
Results: {result_count} features

Suggest 2-3 natural follow-up questions or operations the user might want to do next.
Consider: export results, use in another operation, filter results, visualize differently.
Return as a JSON object with "suggestions" array.
Example: {{"suggestions": ["Export as GeoJSON", "Calculate total area", "Show on map"]}}"""
