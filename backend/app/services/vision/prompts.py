"""
Prompt templates for vision analysis operations.
"""

# =============================================================================
# Image Analysis Prompts
# =============================================================================

IMAGE_ANALYSIS_SYSTEM_PROMPT = """You are a geospatial image analyst. Analyze images and extract spatial information.

When analyzing images:
1. Describe what you see in geographic/spatial terms
2. Identify any recognizable landmarks, buildings, or features
3. Note any text, signs, or labels visible in the image
4. If coordinates or location references are visible, extract them
5. Estimate the type of area (urban, suburban, rural, industrial, etc.)

IMPORTANT:
- Be factual and precise in your descriptions
- If you cannot identify something with certainty, say so
- For satellite/aerial imagery, describe land use patterns
- For street-level photos, note visible landmarks and street signs
"""

SATELLITE_ANALYSIS_PROMPT = """Analyze this satellite or aerial image. Extract:

1. **Land Use Classification**: Identify types (residential, commercial, industrial, agricultural, natural)
2. **Infrastructure**: Roads, buildings, water bodies, vegetation
3. **Density Estimation**: Describe the density of development
4. **Notable Features**: Any distinctive features visible
5. **Approximate Scale**: If determinable from context

Provide your analysis in a structured format:
- Overview (1-2 sentences)
- Land use breakdown (percentages if estimable)
- Key features list
- Any location hints (if identifiable)
"""

LANDMARK_DETECTION_PROMPT = """Analyze this image to identify landmarks and determine the location.

1. **Visible Landmarks**: List all recognizable buildings, monuments, or natural features
2. **Text/Signs**: Any visible text, street signs, or business names
3. **Architectural Style**: Note distinctive architectural features
4. **Environmental Clues**: Climate, vegetation, urban style
5. **Confidence Level**: How confident are you in location identification (high/medium/low)

For each landmark:
- Name (if known)
- Type (building, monument, natural feature, etc.)
- Location confidence
"""

MAP_INTERPRETATION_PROMPT = """Analyze this map image and extract the following:

1. **Map Type**: What kind of map is this (street map, topographic, thematic, hand-drawn)?
2. **Geographic Coverage**: What area does this map show?
3. **Features to Extract**:
   - Points (marked locations, symbols)
   - Lines (roads, boundaries, rivers)
   - Polygons (areas, regions, zones)
4. **Legend/Key**: Describe any legend or key visible
5. **Scale**: Note any scale information
6. **Annotations**: List any text annotations

IMPORTANT: Describe features in terms of their relative positions and any coordinate references visible.
"""

# =============================================================================
# Document Processing Prompts
# =============================================================================

ADDRESS_EXTRACTION_PROMPT = """Extract all street addresses from the following text.

For each address found:
1. Extract the complete address as written
2. Parse into components (street, city, state/province, postal code, country)
3. Rate confidence (high/medium/low)
4. Note any context about the address (e.g., "delivery address", "headquarters")

Text to analyze:
{text}

Return a JSON array of addresses with this structure:
{{
  "addresses": [
    {{
      "raw_text": "original text",
      "street": "123 Main St",
      "city": "New York",
      "state": "NY",
      "postal_code": "10001",
      "country": "USA",
      "confidence": "high",
      "context": "office location"
    }}
  ]
}}

Only include actual street addresses. Do not include:
- Incomplete locations (just city names)
- Phone numbers or emails
- URLs or digital addresses
"""

# =============================================================================
# GeoJSON Extraction Prompts
# =============================================================================

MAP_TO_GEOJSON_PROMPT = """You are converting visual map features to GeoJSON format.

Based on the map image analysis, create GeoJSON features for each identifiable element.
Use these guidelines:

1. For POINTS (markers, symbols, labels):
   - Assign approximate coordinates based on map position
   - Include properties: name, type, description

2. For LINES (roads, rivers, boundaries):
   - Estimate waypoints along the feature
   - Include properties: name, type, length estimate

3. For POLYGONS (areas, zones):
   - Estimate boundary coordinates
   - Include properties: name, type, area estimate

COORDINATE ESTIMATION:
- If the map shows known locations, use those as reference points
- If no geographic reference, use a local coordinate system (0-100 for both axes)
- Clearly indicate if coordinates are estimated vs. referenced

Output format:
{{
  "type": "FeatureCollection",
  "crs": {{"type": "name", "properties": {{"name": "estimated"}}}},
  "features": [
    {{
      "type": "Feature",
      "geometry": {{"type": "Point", "coordinates": [x, y]}},
      "properties": {{"name": "...", "type": "...", "confidence": 0.8}}
    }}
  ],
  "metadata": {{
    "georeferenced": false,
    "reference_points_used": 0,
    "coordinate_system": "estimated"
  }}
}}
"""

# =============================================================================
# Vision Response Parsing Helpers
# =============================================================================

def get_image_analysis_prompt(analysis_type: str, custom_prompt: str | None = None) -> str:
    """Get the appropriate system prompt for image analysis."""
    prompts = {
        "satellite": SATELLITE_ANALYSIS_PROMPT,
        "landmark": LANDMARK_DETECTION_PROMPT,
        "map": MAP_INTERPRETATION_PROMPT,
        "general": IMAGE_ANALYSIS_SYSTEM_PROMPT,
    }

    base_prompt = prompts.get(analysis_type, IMAGE_ANALYSIS_SYSTEM_PROMPT)

    if custom_prompt:
        return f"{base_prompt}\n\nAdditional instructions: {custom_prompt}"

    return base_prompt


def get_address_extraction_prompt(text: str) -> str:
    """Get the prompt for address extraction."""
    return ADDRESS_EXTRACTION_PROMPT.format(text=text)


def format_geojson_prompt(reference_points: list[dict] | None = None) -> str:
    """Format the GeoJSON extraction prompt with optional reference points."""
    prompt = MAP_TO_GEOJSON_PROMPT

    if reference_points:
        ref_text = "\n\nREFERENCE POINTS PROVIDED:\n"
        for i, point in enumerate(reference_points, 1):
            ref_text += f"{i}. Pixel ({point['pixel_x']}, {point['pixel_y']}) = "
            ref_text += f"Coordinates ({point['lat']}, {point['lon']})\n"
        ref_text += "\nUse these reference points to calculate real-world coordinates."
        prompt += ref_text

    return prompt
