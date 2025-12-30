# GeoNL JavaScript/TypeScript SDK

Official JavaScript/TypeScript SDK for the GeoNL Assistant API - Query geographic databases using natural language.

## Installation

```bash
npm install @geonl/sdk
# or
yarn add @geonl/sdk
# or
pnpm add @geonl/sdk
```

## Quick Start

```typescript
import { GeoNLClient } from "@geonl/sdk";

// Initialize the client
const client = new GeoNLClient({ apiKey: "geonl_your_api_key" });

// Execute a natural language query
const result = await client.query("Find all restaurants within 500m of Central Park");

// Access the results
console.log(`Found ${result.result_count} restaurants`);
result.geojson.features.forEach((feature) => {
  console.log(`  - ${feature.properties?.name}`);
});

// Export to different formats
const geojsonBlob = await client.export(result.geojson, "geojson");
const shapefileBlob = await client.export(result.geojson, "shapefile");
```

## Features

- **Natural Language Queries**: Query geographic data using plain English
- **Multiple Export Formats**: Export to GeoJSON, Shapefile, CSV, or KML
- **Analysis Templates**: Use pre-built templates for common GIS workflows
- **TypeScript First**: Full type definitions for excellent IDE support
- **Browser & Node.js**: Works in any JavaScript environment

## Usage Examples

### Natural Language Queries

```typescript
import { GeoNLClient } from "@geonl/sdk";

const client = new GeoNLClient({ apiKey: "geonl_..." });

// Simple spatial query
const result = await client.query("Show parks larger than 10 acres");

// Proximity query
const result = await client.query("Find hospitals within 5 miles of downtown Seattle");

// Complex query
const result = await client.query("Show restaurants that are in flood zones");

// Access the generated SQL (for debugging)
console.log(result.generated_sql);

// Get suggestions for follow-up queries
result.suggestions.forEach((suggestion) => {
  console.log(`  Try: ${suggestion}`);
});
```

### Working with Layers

```typescript
// List available layers
const layers = await client.listLayers();
layers.forEach((layer) => {
  console.log(`${layer.name}: ${layer.record_count} records (${layer.geometry_type})`);
});

// Get layer details
const layer = await client.getLayer("geo_parks");
layer.columns.forEach((col) => {
  console.log(`  ${col.name}: ${col.type}`);
});
```

### Using Templates

```typescript
// List available templates
const { templates, total } = await client.listTemplates({
  category: "retail_real_estate",
});
templates.forEach((template) => {
  console.log(`${template.name}: ${template.short_description}`);
});

// Get template details
const template = await client.getTemplate("site-selection");

// Execute a template
const execution = await client.executeTemplate("site-selection", {
  business_type: "restaurant",
  search_area: {
    type: "Polygon",
    coordinates: [
      [
        [-73.99, 40.73],
        [-73.98, 40.73],
        [-73.98, 40.74],
        [-73.99, 40.74],
        [-73.99, 40.73],
      ],
    ],
  },
  priorities: ["foot_traffic", "low_competition"],
});

// Check execution status
const status = await client.getExecution(execution.id);
if (status.status === "completed") {
  console.log("Analysis complete!");
}
```

### Exporting Data

```typescript
import type { ExportFormat } from "@geonl/sdk";

const result = await client.query("Find all parks in Seattle");

// Export to various formats
const geojson = await client.export(result.geojson, "geojson");
const shapefile = await client.export(result.geojson, "shapefile");
const csv = await client.export(result.geojson, "csv");
const kml = await client.export(result.geojson, "kml");

// Download in browser
const url = URL.createObjectURL(shapefile);
const a = document.createElement("a");
a.href = url;
a.download = "parks.zip";
a.click();
URL.revokeObjectURL(url);

// Save in Node.js
import { writeFileSync } from "fs";
const buffer = await shapefile.arrayBuffer();
writeFileSync("parks.zip", Buffer.from(buffer));
```

### Error Handling

```typescript
import {
  GeoNLClient,
  AuthenticationError,
  RateLimitError,
  QueryError,
  ValidationError,
} from "@geonl/sdk";

try {
  const result = await client.query("Invalid query that will fail");
} catch (error) {
  if (error instanceof AuthenticationError) {
    console.error("Check your API key");
  } else if (error instanceof RateLimitError) {
    console.error(`Rate limited. Retry in ${error.retryAfter} seconds`);
  } else if (error instanceof ValidationError) {
    console.error(`Invalid request: ${error.message}`);
  } else if (error instanceof QueryError) {
    console.error(`Query failed: ${error.message}`);
  }
}
```

### Usage Statistics

```typescript
// Get usage for the last 30 days
const usage = await client.getUsage(30);
console.log(`Total requests: ${usage.total_requests}`);
console.log(`Errors: ${usage.total_errors}`);

// Breakdown by endpoint
Object.entries(usage.requests_by_endpoint).forEach(([endpoint, count]) => {
  console.log(`  ${endpoint}: ${count}`);
});
```

## Configuration

### Custom Base URL

```typescript
// For self-hosted or development
const client = new GeoNLClient({
  apiKey: "geonl_...",
  baseUrl: "https://your-instance.example.com",
});
```

### Timeout

```typescript
// Set custom timeout (default: 60000ms)
const client = new GeoNLClient({
  apiKey: "geonl_...",
  timeout: 120000, // 2 minutes
});
```

## TypeScript Support

The SDK is written in TypeScript and provides full type definitions:

```typescript
import type {
  Layer,
  QueryResult,
  Template,
  TemplateExecution,
  FeatureCollection,
} from "@geonl/sdk";

// Full type inference
const result: QueryResult = await client.query("...");
const features: FeatureCollection = result.geojson;
```

## Browser Usage

The SDK works in modern browsers:

```html
<script type="module">
  import { GeoNLClient } from "https://esm.sh/@geonl/sdk";

  const client = new GeoNLClient({ apiKey: "geonl_..." });
  const result = await client.query("Find parks in Seattle");
  console.log(result);
</script>
```

## API Reference

See the [full API documentation](https://docs.geonl.io/javascript-sdk) for complete details.

## License

MIT License - see [LICENSE](LICENSE) for details.
