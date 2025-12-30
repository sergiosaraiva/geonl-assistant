---
name: building-api-client
description: Creates typed API client functions for the GeoNL frontend using fetch with consistent error handling and authentication. Use when adding new API integrations, handling responses, or managing auth tokens.
---

# Building API Client

## Quick Reference

- Place API functions in `frontend/src/lib/api.ts`
- Use `ApiError` class for consistent error handling
- Pass `token?: string` as last parameter for auth
- Use generic `handleResponse<T>()` for response parsing
- Spread auth header conditionally: `...(token && { Authorization: \`Bearer ${token}\` })`

## When to Use

- Adding new API endpoint integrations
- Creating functions for TanStack Query hooks
- Handling authentication headers
- Parsing API responses with error handling

## When NOT to Use

- For API route definitions (that's backend, use FastAPI)
- For state management (use Zustand or TanStack Query)
- For one-off requests (use fetch directly in component)

## Implementation Guide

```
What type of API call?
├─ POST with body → Use JSON.stringify(request) in body
├─ GET with params → Construct URL with query params
├─ DELETE → Usually no body, check response.ok
└─ File upload → Use FormData, don't set Content-Type
```

## Examples

**Example 1: Custom Error Class**

```typescript
// From: frontend/src/lib/api.ts:17-27
class ApiError extends Error {
  code: string;
  details?: string;

  constructor(code: string, message: string, details?: string) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.details = details;
  }
}
```

**Explanation**: Custom error class captures structured error info from backend. Use `error.code` for programmatic handling, `error.message` for display.

**Example 2: Generic Response Handler**

```typescript
// From: frontend/src/lib/api.ts:29-43
async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const error = (await response.json().catch(() => ({
      error: { code: "UNKNOWN", message: `HTTP ${response.status}` },
    }))) as ErrorResponse;

    throw new ApiError(
      error.error?.code || "UNKNOWN",
      error.error?.message || "Request failed",
      error.error?.details
    );
  }

  return response.json();
}
```

**Explanation**: Generic function handles all response types. Falls back gracefully if JSON parsing fails. Throws `ApiError` with structured data.

**Example 3: POST Request with Auth**

```typescript
// From: frontend/src/lib/api.ts:45-59
export async function executeNLQuery(
  request: QueryRequest,
  token?: string
): Promise<QueryResponse> {
  const response = await fetch(`${API_URL}/api/v1/query`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: JSON.stringify(request),
  });

  return handleResponse<QueryResponse>(response);
}
```

**Explanation**: `token` is optional last parameter. Spread operator conditionally adds auth header. Uses generic `handleResponse<T>` for type-safe parsing.

**Example 4: GET Request**

```typescript
// From: frontend/src/lib/api.ts:61-69
export async function getLayers(token?: string): Promise<LayerInfo[]> {
  const response = await fetch(`${API_URL}/api/v1/layers`, {
    headers: {
      ...(token && { Authorization: `Bearer ${token}` }),
    },
  });

  return handleResponse<LayerInfo[]>(response);
}
```

**Explanation**: GET requests omit `method` (defaults to GET) and `body`. Same auth pattern as POST.

**Example 5: GET with Query Parameters**

```typescript
// From: frontend/src/lib/api.ts:148-162
export async function getSessionState(
  sessionId: string,
  token?: string
): Promise<SessionState> {
  const response = await fetch(
    `${API_URL}/api/v1/operations/session?session_id=${sessionId}`,
    {
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
      },
    }
  );

  return handleResponse<SessionState>(response);
}
```

**Explanation**: Query params embedded in URL. For complex params, use `URLSearchParams`:
```typescript
const params = new URLSearchParams({ session_id: sessionId, page: "1" });
const url = `${API_URL}/api/v1/endpoint?${params}`;
```

**Example 6: DELETE Request (No Body Return)**

```typescript
// From: frontend/src/lib/api.ts:197-223
export async function deleteLayer(
  sessionId: string,
  layerId: string,
  token?: string
): Promise<void> {
  const response = await fetch(
    `${API_URL}/api/v1/operations/layers/${layerId}?session_id=${sessionId}`,
    {
      method: "DELETE",
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
      },
    }
  );

  if (!response.ok) {
    const error = (await response.json().catch(() => ({
      error: { code: "UNKNOWN", message: `HTTP ${response.status}` },
    }))) as ErrorResponse;

    throw new ApiError(
      error.error?.code || "UNKNOWN",
      error.error?.message || "Request failed",
      error.error?.details
    );
  }
  // No return - 204 No Content
}
```

**Explanation**: DELETE returns `void`. Can't use `handleResponse` because no JSON body on success. Manually check `response.ok` and parse error if needed.

**Example 7: Auth Endpoint (No Token)**

```typescript
// From: frontend/src/lib/api.ts:84-97
export async function loginUser(
  email: string,
  password: string
): Promise<{ access_token: string; token_type: string }> {
  const response = await fetch(`${API_URL}/api/v1/auth/login`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ email, password }),
  });

  return handleResponse(response);
}
```

**Explanation**: Auth endpoints don't need token (they return one). No `token` parameter in signature.

## Quality Checklist

- [ ] Function has TypeScript return type
- [ ] Uses `handleResponse<T>()` for type-safe parsing
- [ ] Token is optional last parameter: `token?: string`
- [ ] Auth header uses spread pattern: `...(token && { ... })`
- [ ] POST requests include `"Content-Type": "application/json"`
- [ ] DELETE functions return `Promise<void>`

## Common Mistakes

- **Forgetting Content-Type header**: JSON body not parsed → Add `"Content-Type": "application/json"`
- **Not handling errors**: Unstructured errors in UI → Use `handleResponse` and `ApiError`
- **Token as required parameter**: Breaks unauthenticated calls → Make token optional
- **Using response.json() directly**: No error handling → Use `handleResponse<T>`
- **Hardcoding API URL**: Breaks deployment → Use `process.env.NEXT_PUBLIC_API_URL`

## Validation

- [ ] API function compiles without TypeScript errors
- [ ] Errors throw `ApiError` with code and message
- [ ] Auth header only added when token provided
- [ ] Function tested with valid and invalid responses

## Related Skills

- [using-tanstack-query](../frontend/using-tanstack-query.md) - For calling these functions
- [implementing-react-components](../frontend/implementing-react-components.md) - For using in components
- [designing-api-endpoints](../backend/designing-api-endpoints.md) - For backend endpoint design
