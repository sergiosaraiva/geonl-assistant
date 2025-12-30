/**
 * GeoNL SDK Errors
 */

export class GeoNLError extends Error {
  code?: string;
  details?: string;

  constructor(message: string, code?: string, details?: string) {
    super(message);
    this.name = "GeoNLError";
    this.code = code;
    this.details = details;
  }
}

export class AuthenticationError extends GeoNLError {
  constructor(message: string = "Invalid or expired API key") {
    super(message, "AUTHENTICATION_ERROR");
    this.name = "AuthenticationError";
  }
}

export class RateLimitError extends GeoNLError {
  retryAfter?: number;
  limit?: number;
  remaining?: number;

  constructor(
    message: string = "Rate limit exceeded",
    retryAfter?: number,
    limit?: number,
    remaining?: number
  ) {
    super(message, "RATE_LIMIT_EXCEEDED");
    this.name = "RateLimitError";
    this.retryAfter = retryAfter;
    this.limit = limit;
    this.remaining = remaining;
  }
}

export class QueryError extends GeoNLError {
  constructor(message: string, code?: string, details?: string) {
    super(message, code || "QUERY_ERROR", details);
    this.name = "QueryError";
  }
}

export class ValidationError extends GeoNLError {
  constructor(message: string, details?: string) {
    super(message, "VALIDATION_ERROR", details);
    this.name = "ValidationError";
  }
}

export class NotFoundError extends GeoNLError {
  constructor(message: string = "Resource not found") {
    super(message, "NOT_FOUND");
    this.name = "NotFoundError";
  }
}
