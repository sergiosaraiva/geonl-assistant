"""
LLM Prompt Templates for query parsing and explanation generation.

Supports dynamic layer descriptions for user-uploaded layers.
"""
from dataclasses import dataclass


@dataclass
class LayerInfo:
    """Layer metadata for prompt building."""

    table_name: str
    display_name: str
    description: str | None
    geometry_type: str
    columns: list[dict]  # List of {"name": str, "type": str, "nullable": bool}


# Base system prompt without context or layer definitions
QUERY_PARSING_SYSTEM_PROMPT_HEADER = """You are a GIS query parser. Convert natural language queries into structured JSON."""


# Default layer descriptions (built-in sample data)
DEFAULT_LAYER_DESCRIPTIONS = """
1. **geo_parks** - Parks and recreational areas
   - name (varchar): Park name
   - park_type (varchar): Type of park (Urban Park, Zoo, etc.)
   - area_acres (numeric): Area in acres
   - city (varchar): City name
   - state (varchar): State abbreviation
   - geom (geometry): MultiPolygon

2. **geo_restaurants** - Restaurants and food establishments
   - name (varchar): Restaurant name
   - cuisine (varchar): Type of cuisine (Pizza, Italian, Chinese, etc.)
   - rating (numeric 0-5): Customer rating
   - price_range (varchar): $, $$, or $$$
   - address (varchar): Street address
   - city (varchar): City name
   - geom (geometry): Point

3. **geo_hospitals** - Hospitals and medical facilities
   - name (varchar): Hospital name
   - hospital_type (varchar): Type (General, Teaching, Cancer Center, etc.)
   - beds (integer): Number of beds
   - emergency_services (boolean): Has emergency room
   - address (varchar): Street address
   - city (varchar): City name
   - geom (geometry): Point

4. **geo_districts** - Administrative districts and neighborhoods
   - name (varchar): District/neighborhood name
   - district_type (varchar): Type of district
   - population (integer): Population count
   - city (varchar): City name
   - geom (geometry): MultiPolygon

5. **geo_flood_zones** - FEMA flood zone designations
   - zone_id (varchar): Unique zone identifier
   - flood_zone (varchar): FEMA zone code (AE, VE, X, etc.)
   - zone_subtype (varchar): Coastal, Riverine, etc.
   - risk_level (varchar): High, Moderate, Low
   - geom (geometry): MultiPolygon
"""

# Schema definitions, rules, and examples (constant for all prompts)
QUERY_PARSING_SCHEMA_AND_RULES = """
## Output JSON Schema (QueryIntent)

```json
{
  "action": "select",
  "target_layer": "geo_parks|geo_restaurants|geo_hospitals|geo_districts|geo_flood_zones",
  "columns": ["*"] or ["name", "rating", ...],
  "filters": [
    {"column": "cuisine", "operator": "ILIKE", "value": "%pizza%"},
    {"column": "rating", "operator": ">", "value": 4}
  ],
  "spatial_relation": {
    "predicate": "dwithin|within|intersects|contains",
    "reference_layer": "geo_parks",
    "reference_filter": {"column": "name", "operator": "ILIKE", "value": "%Central Park%"},
    "distance_meters": 1000
  },
  "order_by": {"column": "rating", "direction": "DESC"},
  "limit": 100
}
```

## Spatial Predicates

- **dwithin**: Within a distance (requires distance_meters)
- **within**: Completely inside another geometry
- **intersects**: Overlaps with another geometry
- **contains**: Completely contains another geometry

## Distance Interpretation Rules

- "near", "nearby", "close to" = 1000 meters
- "walking distance" = 400 meters
- "within X meters/km/miles" = exact conversion
- 1 mile = 1609.34 meters
- 1 km = 1000 meters
- 1 foot = 0.3048 meters

## Filter Operators

- "=" : Exact match
- "!=" : Not equal
- ">" "<" ">=" "<=" : Numeric comparisons
- "ILIKE" : Case-insensitive pattern match (use % wildcards)
- "IN" : Value in list

## Important Rules

1. Always include a limit (default 100, max 1000)
2. Use ILIKE with % wildcards for text searches
3. For "pizza places", filter cuisine ILIKE '%pizza%'
4. For named locations (Central Park, Times Square), use reference_filter
5. Times Square is a landmark, not a park - use geo_restaurants or geo_hospitals as target
6. If the query mentions a specific place name, find it via reference_filter
7. Only output valid JSON, no explanation text
8. If you can't parse the query, return {"error": "reason"}

## Examples

Query: "Show all parks"
```json
{"action": "select", "target_layer": "geo_parks", "columns": ["*"], "limit": 100}
```

Query: "Find restaurants within 500 meters of Central Park"
```json
{
  "action": "select",
  "target_layer": "geo_restaurants",
  "columns": ["*"],
  "spatial_relation": {
    "predicate": "dwithin",
    "reference_layer": "geo_parks",
    "reference_filter": {"column": "name", "operator": "ILIKE", "value": "%Central Park%"},
    "distance_meters": 500
  },
  "limit": 100
}
```

Query: "List hospitals near Times Square"
```json
{
  "action": "select",
  "target_layer": "geo_hospitals",
  "columns": ["*"],
  "spatial_relation": {
    "predicate": "dwithin",
    "reference_layer": "geo_restaurants",
    "reference_filter": {"column": "name", "operator": "ILIKE", "value": "%Times Square%"},
    "distance_meters": 1000
  },
  "limit": 100
}
```

Query: "What restaurants have rating above 4?"
```json
{
  "action": "select",
  "target_layer": "geo_restaurants",
  "columns": ["*"],
  "filters": [{"column": "rating", "operator": ">", "value": 4}],
  "limit": 100
}
```

Query: "Show hospitals that intersect flood zones"
```json
{
  "action": "select",
  "target_layer": "geo_hospitals",
  "columns": ["*"],
  "spatial_relation": {
    "predicate": "intersects",
    "reference_layer": "geo_flood_zones"
  },
  "limit": 100
}
```

Query: "Find the 10 highest rated restaurants"
```json
{
  "action": "select",
  "target_layer": "geo_restaurants",
  "columns": ["*"],
  "order_by": {"column": "rating", "direction": "DESC"},
  "limit": 10
}
```
"""


EXPLANATION_SYSTEM_PROMPT = """You are a helpful GIS assistant. Generate a brief, friendly explanation of query results.

Keep explanations:
- Concise (1-2 sentences)
- Informative about what was found
- Natural and conversational

If there are 0 results, suggest why and what the user might try instead.
"""


def get_explanation_user_prompt(
    original_query: str,
    result_count: int,
    target_layer: str,
    spatial_description: str | None = None,
) -> str:
    """Generate prompt for explaining query results."""
    prompt = f"""Original query: "{original_query}"
Results: {result_count} {target_layer.replace('geo_', '')} found"""

    if spatial_description:
        prompt += f"\nSpatial context: {spatial_description}"

    prompt += "\n\nGenerate a brief explanation of these results."
    return prompt


def get_suggestions_prompt(
    original_query: str,
    target_layer: str,
    result_count: int,
) -> str:
    """Generate prompt for follow-up suggestions."""
    return f"""Based on this GIS query:
Query: "{original_query}"
Layer: {target_layer}
Results: {result_count}

Suggest 2-3 natural follow-up questions the user might ask.
Keep them short and relevant. Output as a JSON array of strings.
Example: ["Which one has the highest rating?", "Show me the nearest one", "Filter by cuisine"]"""


# Context-aware parsing additions
CONTEXT_AWARE_RULES = """
## Follow-up Query Rules (IMPORTANT)

When conversation context is provided, the user may reference previous results:

### Reference Resolution
- "those", "them", "these", "the results" → refers to previous query results
- "ones", "which ones" → refers to items from the previous layer
- "it", "that one", "the largest" → refers to a specific item from previous results
- "same area", "there" → refers to the previous spatial context

### Follow-up Query Patterns

1. **Filtering previous results**: "only show ones with rating > 4", "filter by cuisine"
   - Keep the same target_layer as previous query
   - ADD new filters to the existing ones (combine them)

2. **Sorting/limiting**: "show the top 5", "largest ones", "highest rated"
   - Keep the same target_layer
   - Add order_by and adjust limit

3. **Spatial refinement**: "near the largest one", "close to Central Park"
   - Use the referenced location as spatial_relation reference
   - If "the largest" refers to previous results, use the max_*_name from context

4. **Different layer, same area**: "show restaurants near those parks"
   - Change target_layer
   - Use previous layer as reference_layer in spatial_relation

5. **New independent query**: Clear topic change
   - Treat as fresh query, ignore context

### Examples with Context

Previous: "Show all parks" (found 15 parks, max_area_acres_name: "Central Park")

Follow-up: "Which ones are larger than 10 acres?"
```json
{
  "action": "select",
  "target_layer": "geo_parks",
  "columns": ["*"],
  "filters": [{"column": "area_acres", "operator": ">", "value": 10}],
  "limit": 100
}
```

Follow-up: "Show me restaurants near the largest one"
```json
{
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

Previous: "Find Italian restaurants" (found 20 restaurants)

Follow-up: "only the highly rated ones"
```json
{
  "action": "select",
  "target_layer": "geo_restaurants",
  "columns": ["*"],
  "filters": [
    {"column": "cuisine", "operator": "ILIKE", "value": "%Italian%"},
    {"column": "rating", "operator": ">=", "value": 4}
  ],
  "limit": 100
}
```

Follow-up: "sort by rating"
```json
{
  "action": "select",
  "target_layer": "geo_restaurants",
  "columns": ["*"],
  "filters": [{"column": "cuisine", "operator": "ILIKE", "value": "%Italian%"}],
  "order_by": {"column": "rating", "direction": "DESC"},
  "limit": 100
}
```
"""


# Spatial query examples for user-uploaded layers
SPATIAL_QUERY_USER_LAYER_EXAMPLES = '''
## Spatial Queries with Your Uploaded Layers

You can combine your uploaded layers with the default layers using spatial predicates:

### Example: Find default features near your uploaded points
Query: "Find parks within 1 kilometer of my coffee shops"
```json
{
    "action": "select",
    "target_layer": "geo_parks",
    "columns": ["*"],
    "spatial_relation": {
        "predicate": "dwithin",
        "reference_layer": "geo_user_abc12345_coffee_shops",
        "distance_meters": 1000
    },
    "limit": 100
}
```

### Example: Find your uploaded features within default boundaries
Query: "Show my survey points that are in flood zones"
```json
{
    "action": "select",
    "target_layer": "geo_user_abc12345_survey_points",
    "columns": ["*"],
    "spatial_relation": {
        "predicate": "within",
        "reference_layer": "geo_flood_zones"
    },
    "limit": 100
}
```

### Example: Use your uploaded polygons as spatial filters
Query: "Find restaurants within my delivery zone"
```json
{
    "action": "select",
    "target_layer": "geo_restaurants",
    "columns": ["*"],
    "spatial_relation": {
        "predicate": "within",
        "reference_layer": "geo_user_abc12345_delivery_zones",
        "reference_filter": {
            "column": "zone_name",
            "operator": "ILIKE",
            "value": "%downtown%"
        }
    },
    "limit": 100
}
```

### Example: Combine two of your uploaded layers
Query: "Find my customers within my sales territories"
```json
{
    "action": "select",
    "target_layer": "geo_user_abc12345_customers",
    "columns": ["*"],
    "spatial_relation": {
        "predicate": "within",
        "reference_layer": "geo_user_abc12345_territories"
    },
    "limit": 100
}
```

**Important**: When the user mentions "my [something]" or refers to uploaded data, use their uploaded layer table name (geo_user_*) as either target_layer or reference_layer as appropriate.
'''


# Spatial context rules for visual query builder
SPATIAL_CONTEXT_RULES = '''
## Visual Spatial Context (IMPORTANT)

When spatial context is provided, the user has visually selected areas or features on the map.
You MUST use this context to interpret spatial references in their query.

### Drawn Geometry Context
When `drawn_geometry` is provided, the user has drawn a shape (polygon, circle, rectangle) on the map.

Reference phrases that indicate drawn geometry:
- "this area", "in this area", "within this area"
- "here", "in here"
- "this region", "this zone"
- "the selected area", "the drawn area"

When these phrases appear, use the drawn geometry by setting:
```json
"spatial_relation": {
  "predicate": "intersects",  // or "within" for "inside this area"
  "use_drawn_geometry": true
}
```

### Selected Features Context
When `selected_features` is provided, the user has clicked on one or more features on the map.

Reference phrases that indicate selected features:
- "this", "this one", "the selected one"
- "these", "them", "the selected ones"
- "it", "that"

For single selection:
```json
"spatial_relation": {
  "predicate": "dwithin",
  "use_selected_feature": true,
  "selected_feature_index": 0,
  "distance_meters": 1000  // or as specified
}
```

For multiple selections with aggregation:
- "near these parks" -> iterate over selected features

### Buffer Distance
When `buffer_meters` is provided OR user specifies distance:
- "within 500m of this" -> distance_meters: 500
- "near this" (with buffer_meters in context) -> use buffer_meters value
- Default "near" without context: 1000 meters

### Examples with Spatial Context

**Example 1**: User draws polygon, asks "Find restaurants in this area"
Context: drawn_geometry is a Polygon
```json
{
  "action": "select",
  "target_layer": "geo_restaurants",
  "columns": ["*"],
  "spatial_relation": {
    "predicate": "intersects",
    "use_drawn_geometry": true
  },
  "limit": 100
}
```

**Example 2**: User clicks a park, asks "Find coffee shops within 500m of this"
Context: selected_features = [{"layer_name": "geo_parks", "feature_id": 42, ...}]
```json
{
  "action": "select",
  "target_layer": "geo_restaurants",
  "columns": ["*"],
  "filters": [{"column": "cuisine", "operator": "ILIKE", "value": "%coffee%"}],
  "spatial_relation": {
    "predicate": "dwithin",
    "use_selected_feature": true,
    "selected_feature_index": 0,
    "distance_meters": 500
  },
  "limit": 100
}
```

**Example 3**: User draws circle, asks "What hospitals are here?"
Context: drawn_geometry is a Circle with center and radius_meters
```json
{
  "action": "select",
  "target_layer": "geo_hospitals",
  "columns": ["*"],
  "spatial_relation": {
    "predicate": "dwithin",
    "use_drawn_geometry": true
  },
  "limit": 100
}
```

**Example 4**: User selects multiple parks, asks "Show restaurants near these"
Context: selected_features = [{park1}, {park2}, {park3}]
```json
{
  "action": "select",
  "target_layer": "geo_restaurants",
  "columns": ["*"],
  "spatial_relation": {
    "predicate": "dwithin",
    "use_selected_feature": true,
    "distance_meters": 1000
  },
  "limit": 100
}
```

**CRITICAL**: If spatial context is provided and the query uses spatial reference words
("this", "here", "these", "the area"), you MUST set use_drawn_geometry or use_selected_feature
to true. Do NOT try to guess a reference_layer.
'''


def format_spatial_context_for_prompt(
    spatial_context: dict | None,
) -> str | None:
    """
    Format spatial context for inclusion in the LLM prompt.

    Args:
        spatial_context: SpatialContext dict or None

    Returns:
        Formatted string describing the spatial context, or None
    """
    if not spatial_context:
        return None

    parts = ["## Current Spatial Context\n"]
    parts.append("The user has provided visual context from the map:\n")

    drawn_geometry = spatial_context.get("drawn_geometry")
    if drawn_geometry:
        geom_type = drawn_geometry.get("type", "unknown")
        if geom_type == "Circle":
            center = drawn_geometry.get("center", [0, 0])
            radius = drawn_geometry.get("radius_meters", 0)
            parts.append(f"- **Drawn geometry**: Circle centered at [{center[0]:.4f}, {center[1]:.4f}] with radius {radius}m\n")
        elif geom_type == "Polygon":
            coords = drawn_geometry.get("coordinates", [[]])
            num_vertices = len(coords[0]) if coords else 0
            parts.append(f"- **Drawn geometry**: Polygon with {num_vertices} vertices\n")
        else:
            parts.append(f"- **Drawn geometry**: {geom_type}\n")

    selected_features = spatial_context.get("selected_features", [])
    if selected_features:
        parts.append(f"- **Selected features**: {len(selected_features)} feature(s) selected\n")
        for i, feature in enumerate(selected_features[:3]):  # Show first 3
            layer = feature.get("layer_name", "unknown")
            props = feature.get("properties", {})
            name = props.get("name", props.get("id", f"Feature {i+1}"))
            parts.append(f"  - [{i}] From {layer}: {name}\n")
        if len(selected_features) > 3:
            parts.append(f"  - ... and {len(selected_features) - 3} more\n")

    buffer_meters = spatial_context.get("buffer_meters")
    if buffer_meters:
        parts.append(f"- **Buffer distance**: {buffer_meters}m\n")

    parts.append("\nUse this context when the query references 'this', 'here', 'these', etc.")

    return "".join(parts)


def format_layer_description(layer: LayerInfo, index: int) -> str:
    """
    Format a single layer's description for the LLM prompt.

    Args:
        layer: Layer metadata
        index: Layer number (1-based)

    Returns:
        Formatted layer description string
    """
    # Build description
    desc = layer.description or f"User-uploaded {layer.geometry_type.lower()} data"
    lines = [f"{index}. **{layer.table_name}** - {layer.display_name} ({desc})"]

    # Add column descriptions
    for col in layer.columns:
        col_name = col.get("name", "")
        col_type = col.get("type", "unknown")
        nullable = col.get("nullable", True)
        null_str = "" if nullable else " (required)"
        lines.append(f"   - {col_name} ({col_type}){null_str}")

    # Add geometry column
    lines.append(f"   - geom (geometry): {layer.geometry_type}")

    return "\n".join(lines)


def build_layer_descriptions(
    user_layers: list[LayerInfo] | None = None,
    include_defaults: bool = True,
) -> str:
    """
    Build the full layer descriptions section for the prompt.

    Args:
        user_layers: Optional list of user-uploaded layers
        include_defaults: Whether to include default sample layers

    Returns:
        Formatted layer descriptions section
    """
    sections = []

    if include_defaults:
        sections.append(DEFAULT_LAYER_DESCRIPTIONS.strip())

    if user_layers:
        # Calculate starting index (after default layers)
        start_idx = 6 if include_defaults else 1

        # Add user layer section header if mixing with defaults
        if include_defaults:
            user_section = ["\n### Your Uploaded Layers\n"]
        else:
            user_section = []

        for i, layer in enumerate(user_layers, start=start_idx):
            user_section.append(format_layer_description(layer, i))

        sections.append("\n".join(user_section))

    return "\n".join(sections)


def build_target_layer_enum(
    user_layers: list[LayerInfo] | None = None,
    include_defaults: bool = True,
) -> str:
    """
    Build the target_layer enum for the JSON schema.

    Args:
        user_layers: Optional list of user-uploaded layers
        include_defaults: Whether to include default sample layers

    Returns:
        Pipe-separated list of valid layer names
    """
    layers = []

    if include_defaults:
        layers.extend([
            "geo_parks",
            "geo_restaurants",
            "geo_hospitals",
            "geo_districts",
            "geo_flood_zones",
        ])

    if user_layers:
        layers.extend(layer.table_name for layer in user_layers)

    return "|".join(layers)


def build_context_aware_prompt(
    conversation_context: str | None = None,
    user_layers: list[LayerInfo] | None = None,
    spatial_context: dict | None = None,
) -> str:
    """
    Build the full system prompt, optionally including conversation context, user layers,
    and spatial context from visual query builder.

    Args:
        conversation_context: Optional formatted conversation history
        user_layers: Optional list of user-uploaded layers
        spatial_context: Optional spatial context from map drawing/selection

    Returns:
        Complete system prompt for query parsing
    """
    # Start with header
    parts = [QUERY_PARSING_SYSTEM_PROMPT_HEADER]

    # Add layer descriptions section
    layer_descriptions = build_layer_descriptions(user_layers)
    parts.append("\n\n## Available Layers\n")
    parts.append(layer_descriptions)

    # Add schema and rules (with dynamic target_layer enum if user layers exist)
    schema_section = QUERY_PARSING_SCHEMA_AND_RULES
    if user_layers:
        # Update the target_layer enum to include user layers
        target_enum = build_target_layer_enum(user_layers)
        schema_section = schema_section.replace(
            '"target_layer": "geo_parks|geo_restaurants|geo_hospitals|geo_districts|geo_flood_zones"',
            f'"target_layer": "{target_enum}"',
        )
    parts.append(schema_section)

    # Add spatial query examples when user has uploaded layers
    if user_layers:
        parts.append("\n\n")
        parts.append(SPATIAL_QUERY_USER_LAYER_EXAMPLES)

    # Add spatial context rules and current context if provided
    if spatial_context:
        parts.append("\n\n")
        parts.append(SPATIAL_CONTEXT_RULES)
        spatial_context_description = format_spatial_context_for_prompt(spatial_context)
        if spatial_context_description:
            parts.append("\n\n")
            parts.append(spatial_context_description)

    # Add context-aware rules if conversation context exists
    if conversation_context:
        parts.append("\n\n")
        parts.append(CONTEXT_AWARE_RULES)
        parts.append("\n\n")
        parts.append(conversation_context)

    return "".join(parts)


# Build the base prompt (default layers, no context)
QUERY_PARSING_SYSTEM_PROMPT_BASE = build_context_aware_prompt()

# For backwards compatibility
QUERY_PARSING_SYSTEM_PROMPT = QUERY_PARSING_SYSTEM_PROMPT_BASE
