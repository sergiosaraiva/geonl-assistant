/**
 * GeoNL SDK Client
 */

import {
  AuthenticationError,
  GeoNLError,
  NotFoundError,
  RateLimitError,
  ValidationError,
} from "./errors";
import type {
  ErrorResponse,
  ExportFormat,
  Layer,
  ListTemplatesOptions,
  GeoNLClientOptions,
  QueryOptions,
  QueryResult,
  Template,
  TemplateExecution,
  TemplateSummary,
  UsageSummary,
  FeatureCollection,
} from "./types";

const DEFAULT_BASE_URL = "https://api.geonl.io";
const DEFAULT_TIMEOUT = 60000; // 60 seconds

/**
 * GeoNL API Client
 *
 * @example
 * ```typescript
 * const client = new GeoNLClient({ apiKey: "geonl_..." });
 * const result = await client.query("Find all parks in Seattle");
 * console.log(result.geojson);
 * ```
 */
export class GeoNLClient {
  private apiKey: string;
  private baseUrl: string;
  private timeout: number;

  constructor(options: GeoNLClientOptions) {
    if (!options.apiKey || !options.apiKey.startsWith("geonl_")) {
      throw new AuthenticationError(
        "Invalid API key format. Key must start with 'geonl_'"
      );
    }

    this.apiKey = options.apiKey;
    this.baseUrl = options.baseUrl || DEFAULT_BASE_URL;
    this.timeout = options.timeout || DEFAULT_TIMEOUT;
  }

  private async fetch<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<T> {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), this.timeout);

    try {
      const response = await fetch(`${this.baseUrl}${endpoint}`, {
        ...options,
        signal: controller.signal,
        headers: {
          "X-API-Key": this.apiKey,
          "Content-Type": "application/json",
          "User-Agent": "geonl-js/0.1.0",
          ...options.headers,
        },
      });

      return this.handleResponse<T>(response);
    } finally {
      clearTimeout(timeoutId);
    }
  }

  private async handleResponse<T>(response: Response): Promise<T> {
    if (response.status === 401) {
      throw new AuthenticationError();
    }

    if (response.status === 403) {
      const data = (await response.json()) as ErrorResponse;
      throw new AuthenticationError(
        data.error?.message || "Access denied"
      );
    }

    if (response.status === 404) {
      throw new NotFoundError();
    }

    if (response.status === 429) {
      const retryAfter = response.headers.get("Retry-After");
      const limit = response.headers.get("X-RateLimit-Limit");
      const remaining = response.headers.get("X-RateLimit-Remaining");

      throw new RateLimitError(
        "Rate limit exceeded",
        retryAfter ? parseInt(retryAfter, 10) : undefined,
        limit ? parseInt(limit, 10) : undefined,
        remaining ? parseInt(remaining, 10) : undefined
      );
    }

    if (!response.ok) {
      try {
        const data = (await response.json()) as ErrorResponse;
        const { code, message, details } = data.error || {};

        if (response.status === 400) {
          throw new ValidationError(message || "Validation error", details);
        }

        throw new GeoNLError(
          message || `HTTP ${response.status}`,
          code,
          details
        );
      } catch (e) {
        if (e instanceof GeoNLError) throw e;
        throw new GeoNLError(`HTTP ${response.status}`);
      }
    }

    return response.json() as Promise<T>;
  }

  // =========================================================================
  // Query Methods
  // =========================================================================

  /**
   * Execute a natural language GIS query
   *
   * @param query - Natural language query (e.g., "Find restaurants near Central Park")
   * @param options - Optional query options
   * @returns Query result with GeoJSON, explanation, and suggestions
   *
   * @example
   * ```typescript
   * const result = await client.query("Show hospitals within 5km of downtown");
   * console.log(`Found ${result.result_count} hospitals`);
   * ```
   */
  async query(query: string, options: QueryOptions = {}): Promise<QueryResult> {
    const payload: Record<string, unknown> = { query };
    if (options.sessionId) {
      payload.session_id = options.sessionId;
    }

    return this.fetch<QueryResult>("/api/v1/query", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  // =========================================================================
  // Layer Methods
  // =========================================================================

  /**
   * List available data layers
   *
   * @returns Array of available layers with metadata
   */
  async listLayers(): Promise<Layer[]> {
    return this.fetch<Layer[]>("/api/v1/layers");
  }

  /**
   * Get details about a specific layer
   *
   * @param layerId - The layer ID or name
   * @returns Layer with full metadata
   */
  async getLayer(layerId: string): Promise<Layer> {
    return this.fetch<Layer>(`/api/v1/layers/${encodeURIComponent(layerId)}`);
  }

  // =========================================================================
  // Template Methods
  // =========================================================================

  /**
   * List available analysis templates
   *
   * @param options - Filtering options
   * @returns Object with templates array and total count
   */
  async listTemplates(
    options: ListTemplatesOptions = {}
  ): Promise<{ templates: TemplateSummary[]; total: number }> {
    const params = new URLSearchParams();
    if (options.category) params.append("category", options.category);
    if (options.search) params.append("search", options.search);
    if (options.limit) params.append("limit", options.limit.toString());
    if (options.offset) params.append("offset", options.offset.toString());

    const queryString = params.toString();
    const endpoint = queryString
      ? `/api/v1/templates?${queryString}`
      : "/api/v1/templates";

    return this.fetch<{ templates: TemplateSummary[]; total: number }>(endpoint);
  }

  /**
   * Get a template by slug
   *
   * @param slug - Template slug identifier
   * @returns Template with full definition
   */
  async getTemplate(slug: string): Promise<Template> {
    return this.fetch<Template>(
      `/api/v1/templates/${encodeURIComponent(slug)}`
    );
  }

  /**
   * Execute a template with the provided inputs
   *
   * @param slug - Template slug
   * @param inputs - Dictionary of input values for each step
   * @returns Template execution record
   */
  async executeTemplate(
    slug: string,
    inputs: Record<string, unknown>
  ): Promise<TemplateExecution> {
    return this.fetch<TemplateExecution>("/api/v1/templates/execute", {
      method: "POST",
      body: JSON.stringify({
        template_slug: slug,
        inputs,
      }),
    });
  }

  /**
   * Get the status of a template execution
   *
   * @param executionId - The execution ID
   * @returns Template execution with current status
   */
  async getExecution(executionId: string): Promise<TemplateExecution> {
    return this.fetch<TemplateExecution>(
      `/api/v1/templates/executions/${encodeURIComponent(executionId)}`
    );
  }

  // =========================================================================
  // Export Methods
  // =========================================================================

  /**
   * Export GeoJSON data to various formats
   *
   * @param geojson - GeoJSON FeatureCollection to export
   * @param format - Target format (geojson, shapefile, csv, kml)
   * @returns Exported data as Blob
   */
  async export(
    geojson: FeatureCollection,
    format: ExportFormat = "geojson"
  ): Promise<Blob> {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), this.timeout);

    try {
      const response = await fetch(`${this.baseUrl}/api/v1/export`, {
        method: "POST",
        signal: controller.signal,
        headers: {
          "X-API-Key": this.apiKey,
          "Content-Type": "application/json",
          "User-Agent": "geonl-js/0.1.0",
        },
        body: JSON.stringify({ geojson, format }),
      });

      if (!response.ok) {
        await this.handleResponse(response);
      }

      return response.blob();
    } finally {
      clearTimeout(timeoutId);
    }
  }

  // =========================================================================
  // Usage Methods
  // =========================================================================

  /**
   * Get API usage statistics
   *
   * @param days - Number of days to include (1-90)
   * @returns Usage summary with request counts and breakdowns
   */
  async getUsage(days: number = 30): Promise<UsageSummary> {
    const data = await this.fetch<{ summary: UsageSummary }>(
      `/api/v1/developer/usage?days=${days}`
    );
    return data.summary;
  }
}

export default GeoNLClient;
