# GeoNL Python SDK

Official Python SDK for the GeoNL Assistant API - Query geographic databases using natural language.

## Installation

```bash
pip install geonl
```

## Quick Start

```python
from geonl import GeoNLClient

# Initialize the client
client = GeoNLClient(api_key="geonl_your_api_key")

# Execute a natural language query
result = client.query("Find all restaurants within 500m of Central Park")

# Access the results
print(f"Found {result.result_count} restaurants")
for feature in result.features:
    print(f"  - {feature['properties'].get('name', 'Unknown')}")

# Export to different formats
geojson_bytes = client.export(result.geojson, format="geojson")
shapefile_bytes = client.export(result.geojson, format="shapefile")
```

## Features

- **Natural Language Queries**: Query geographic data using plain English
- **Multiple Export Formats**: Export to GeoJSON, Shapefile, CSV, or KML
- **Analysis Templates**: Use pre-built templates for common GIS workflows
- **Async Support**: Full async/await support for high-performance applications
- **Type Hints**: Full type annotations for IDE support and safety

## Usage Examples

### Natural Language Queries

```python
from geonl import GeoNLClient

client = GeoNLClient(api_key="geonl_...")

# Simple spatial query
result = client.query("Show parks larger than 10 acres")

# Proximity query
result = client.query("Find hospitals within 5 miles of downtown Seattle")

# Complex query
result = client.query("Show restaurants that are in flood zones")

# Access the generated SQL (for debugging)
print(result.generated_sql)

# Get suggestions for follow-up queries
for suggestion in result.suggestions:
    print(f"  Try: {suggestion}")
```

### Working with Layers

```python
# List available layers
layers = client.list_layers()
for layer in layers:
    print(f"{layer.name}: {layer.record_count} records ({layer.geometry_type})")

# Get layer details
layer = client.get_layer("geo_parks")
for col in layer.columns:
    print(f"  {col.name}: {col.type}")
```

### Using Templates

```python
# List available templates
templates, total = client.list_templates(category="retail_real_estate")
for template in templates:
    print(f"{template.name}: {template.short_description}")

# Get template details
template = client.get_template("site-selection")

# Execute a template
execution = client.execute_template(
    slug="site-selection",
    inputs={
        "business_type": "restaurant",
        "search_area": {"type": "Polygon", "coordinates": [...]},
        "priorities": ["foot_traffic", "low_competition"],
    }
)

# Check execution status
execution = client.get_execution(execution.id)
if execution.is_successful:
    print("Analysis complete!")
```

### Exporting Data

```python
from geonl import ExportFormat

result = client.query("Find all parks in Seattle")

# Export to various formats
geojson = client.export(result.geojson, ExportFormat.GEOJSON)
shapefile = client.export(result.geojson, ExportFormat.SHAPEFILE)
csv = client.export(result.geojson, ExportFormat.CSV)
kml = client.export(result.geojson, ExportFormat.KML)

# Save to file
with open("parks.zip", "wb") as f:  # Shapefile exports as zip
    f.write(shapefile)
```

### Async Usage

```python
import asyncio
from geonl import AsyncGeoNLClient

async def main():
    async with AsyncGeoNLClient(api_key="geonl_...") as client:
        # Execute queries concurrently
        results = await asyncio.gather(
            client.query("Find parks in Seattle"),
            client.query("Find restaurants in Seattle"),
            client.query("Find hospitals in Seattle"),
        )

        for result in results:
            print(f"Found {result.result_count} features")

asyncio.run(main())
```

### Error Handling

```python
from geonl import GeoNLClient
from geonl.exceptions import (
    AuthenticationError,
    RateLimitError,
    QueryError,
    ValidationError,
)

try:
    result = client.query("Invalid query that will fail")
except AuthenticationError:
    print("Check your API key")
except RateLimitError as e:
    print(f"Rate limited. Retry in {e.retry_after} seconds")
except ValidationError as e:
    print(f"Invalid request: {e.message}")
except QueryError as e:
    print(f"Query failed: {e.message}")
```

### Usage Statistics

```python
# Get usage for the last 30 days
usage = client.get_usage(days=30)
print(f"Total requests: {usage.total_requests}")
print(f"Errors: {usage.total_errors}")

# Breakdown by endpoint
for endpoint, count in usage.requests_by_endpoint.items():
    print(f"  {endpoint}: {count}")
```

## Configuration

### Custom Base URL

```python
# For self-hosted or development
client = GeoNLClient(
    api_key="geonl_...",
    base_url="https://your-instance.example.com",
)
```

### Timeout

```python
# Set custom timeout (default: 60 seconds)
client = GeoNLClient(
    api_key="geonl_...",
    timeout=120.0,  # 2 minutes
)
```

## API Reference

See the [full API documentation](https://docs.geonl.io/python-sdk) for complete details.

## License

MIT License - see [LICENSE](LICENSE) for details.
