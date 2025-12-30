/**
 * GeoNL JavaScript/TypeScript SDK
 *
 * Query geographic databases using natural language through a simple API.
 *
 * @example
 * ```typescript
 * import { GeoNLClient } from "@geonl/sdk";
 *
 * const client = new GeoNLClient({ apiKey: "geonl_..." });
 * const result = await client.query("Find all restaurants within 1km of Central Park");
 * console.log(result.geojson);
 * ```
 *
 * @packageDocumentation
 */

export { GeoNLClient, GeoNLClient as default } from "./client";

export {
  GeoNLError,
  AuthenticationError,
  RateLimitError,
  QueryError,
  ValidationError,
  NotFoundError,
} from "./errors";

export type {
  // Client options
  GeoNLClientOptions,
  QueryOptions,
  ListTemplatesOptions,
  // Data types
  Layer,
  Column,
  QueryResult,
  Template,
  TemplateSummary,
  TemplateExecution,
  UsageSummary,
  // Enums
  ExportFormat,
  ExecutionStatus,
  GeometryType,
  // GeoJSON
  FeatureCollection,
  Feature,
  Geometry,
} from "./types";
