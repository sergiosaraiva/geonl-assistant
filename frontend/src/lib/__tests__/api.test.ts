/**
 * Tests for API client functions
 * Tests HTTP requests, error handling, and response parsing
 */

import {
  executeNLQuery,
  getLayers,
  getLayerById,
  loginUser,
  registerUser,
  parseOperation,
  confirmOperation,
  getSessionState,
  getSessionLayers,
  getLayerGeoJSON,
  deleteLayer,
  clearSession,
  ApiError,
} from "../api";

// Mock fetch globally
const mockFetch = jest.fn();
global.fetch = mockFetch;

// Reset mocks before each test
beforeEach(() => {
  mockFetch.mockReset();
});

describe("ApiError", () => {
  test("should create error with code and message", () => {
    const error = new ApiError("AUTH_ERROR", "Unauthorized");

    expect(error.code).toBe("AUTH_ERROR");
    expect(error.message).toBe("Unauthorized");
    expect(error.name).toBe("ApiError");
  });

  test("should include details if provided", () => {
    const error = new ApiError("VALIDATION_ERROR", "Invalid input", "Email is required");

    expect(error.details).toBe("Email is required");
  });
});

describe("executeNLQuery", () => {
  test("should make POST request to query endpoint", async () => {
    const mockResponse = {
      success: true,
      query: "Find parks",
      generated_sql: "SELECT * FROM geo_parks",
      result_count: 5,
      geojson: { type: "FeatureCollection", features: [] },
      explanation: "Found 5 parks",
      suggestions: [],
      execution_time_ms: 100,
    };

    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve(mockResponse),
    });

    const result = await executeNLQuery({ query: "Find parks" });

    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/query"),
      expect.objectContaining({
        method: "POST",
        headers: expect.objectContaining({
          "Content-Type": "application/json",
        }),
        body: JSON.stringify({ query: "Find parks" }),
      })
    );
    expect(result).toEqual(mockResponse);
  });

  test("should include auth token if provided", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve({ success: true }),
    });

    await executeNLQuery({ query: "Test" }, "test-token");

    expect(mockFetch).toHaveBeenCalledWith(
      expect.any(String),
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: "Bearer test-token",
        }),
      })
    );
  });

  test("should throw ApiError on failure", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 401,
      json: () =>
        Promise.resolve({
          error: { code: "AUTH_ERROR", message: "Unauthorized" },
        }),
    });

    await expect(executeNLQuery({ query: "Test" })).rejects.toThrow(ApiError);
  });

  test("should include error code in ApiError", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 401,
      json: () =>
        Promise.resolve({
          error: { code: "AUTH_ERROR", message: "Unauthorized" },
        }),
    });

    await expect(executeNLQuery({ query: "Test" })).rejects.toMatchObject({
      code: "AUTH_ERROR",
      message: "Unauthorized",
    });
  });

  test("should handle non-JSON error response", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 500,
      json: () => Promise.reject(new Error("Not JSON")),
    });

    await expect(executeNLQuery({ query: "Test" })).rejects.toThrow(ApiError);
  });
});

describe("getLayers", () => {
  test("should make GET request to layers endpoint", async () => {
    const mockLayers = [
      { name: "geo_parks", display_name: "Parks", feature_count: 100 },
      { name: "geo_restaurants", display_name: "Restaurants", feature_count: 500 },
    ];

    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve(mockLayers),
    });

    const result = await getLayers();

    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/layers"),
      expect.any(Object)
    );
    expect(result).toEqual(mockLayers);
  });

  test("should include auth token if provided", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve([]),
    });

    await getLayers("test-token");

    expect(mockFetch).toHaveBeenCalledWith(
      expect.any(String),
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: "Bearer test-token",
        }),
      })
    );
  });
});

describe("getLayerById", () => {
  test("should make GET request with layer ID", async () => {
    const mockLayer = {
      name: "geo_parks",
      display_name: "Parks",
      feature_count: 100,
    };

    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve(mockLayer),
    });

    const result = await getLayerById("geo_parks");

    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/layers/geo_parks"),
      expect.any(Object)
    );
    expect(result).toEqual(mockLayer);
  });
});

describe("loginUser", () => {
  test("should make POST request with credentials", async () => {
    const mockResponse = {
      access_token: "jwt-token",
      token_type: "bearer",
    };

    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve(mockResponse),
    });

    const result = await loginUser("test@example.com", "password123");

    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/auth/login"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          email: "test@example.com",
          password: "password123",
        }),
      })
    );
    expect(result).toEqual(mockResponse);
  });

  test("should throw ApiError on invalid credentials", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 401,
      json: () =>
        Promise.resolve({
          error: { code: "INVALID_CREDENTIALS", message: "Invalid email or password" },
        }),
    });

    await expect(loginUser("test@example.com", "wrong")).rejects.toThrow(ApiError);
  });
});

describe("registerUser", () => {
  test("should make POST request with user data", async () => {
    const mockResponse = {
      id: "user-123",
      email: "new@example.com",
      username: "newuser",
    };

    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve(mockResponse),
    });

    const result = await registerUser("new@example.com", "newuser", "password123");

    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/auth/register"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          email: "new@example.com",
          username: "newuser",
          password: "password123",
        }),
      })
    );
    expect(result).toEqual(mockResponse);
  });

  test("should throw ApiError on duplicate email", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 400,
      json: () =>
        Promise.resolve({
          error: { code: "DUPLICATE_EMAIL", message: "Email already registered" },
        }),
    });

    await expect(registerUser("existing@example.com", "user", "pass")).rejects.toThrow(
      ApiError
    );
  });
});

describe("parseOperation", () => {
  test("should make POST request to operations endpoint", async () => {
    const mockPreview = {
      operation: "buffer",
      description: "Create 500m buffers around hospitals",
      source_layer: "hospitals",
      affected_features: 10,
    };

    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve(mockPreview),
    });

    const result = await parseOperation(
      { query: "Create 500m buffers around hospitals" },
      "token"
    );

    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/operations"),
      expect.objectContaining({
        method: "POST",
      })
    );
    expect(result).toEqual(mockPreview);
  });
});

describe("confirmOperation", () => {
  test("should make POST request to confirm endpoint", async () => {
    const mockResult = {
      success: true,
      layer_id: "buffer-123",
      feature_count: 10,
    };

    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve(mockResult),
    });

    const result = await confirmOperation(
      {
        operation_id: "op-123",
      },
      "token"
    );

    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/operations/confirm"),
      expect.objectContaining({
        method: "POST",
      })
    );
    expect(result).toEqual(mockResult);
  });
});

describe("getSessionState", () => {
  test("should make GET request with session ID", async () => {
    const mockState = {
      session_id: "session-123",
      layer_count: 2,
      created_at: "2024-01-01T00:00:00Z",
    };

    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve(mockState),
    });

    const result = await getSessionState("session-123", "token");

    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/operations/session?session_id=session-123"),
      expect.any(Object)
    );
    expect(result).toEqual(mockState);
  });
});

describe("getSessionLayers", () => {
  test("should return temporary layers for session", async () => {
    const mockLayers = [
      { layer_id: "layer-1", name: "Buffer", feature_count: 5 },
      { layer_id: "layer-2", name: "Union", feature_count: 1 },
    ];

    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve(mockLayers),
    });

    const result = await getSessionLayers("session-123", "token");

    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/operations/layers?session_id=session-123"),
      expect.any(Object)
    );
    expect(result).toEqual(mockLayers);
  });
});

describe("getLayerGeoJSON", () => {
  test("should return GeoJSON for layer", async () => {
    const mockGeoJSON = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: { name: "Buffer Zone" },
          geometry: { type: "Polygon", coordinates: [[[0, 0], [1, 0], [1, 1], [0, 0]]] },
        },
      ],
    };

    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve(mockGeoJSON),
    });

    const result = await getLayerGeoJSON("session-123", "layer-1", "token");

    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining(
        "/api/v1/operations/layers/layer-1?session_id=session-123"
      ),
      expect.any(Object)
    );
    expect(result).toEqual(mockGeoJSON);
  });
});

describe("deleteLayer", () => {
  test("should make DELETE request for layer", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
    });

    await deleteLayer("session-123", "layer-1", "token");

    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining(
        "/api/v1/operations/layers/layer-1?session_id=session-123"
      ),
      expect.objectContaining({
        method: "DELETE",
      })
    );
  });

  test("should throw ApiError on failure", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 404,
      json: () =>
        Promise.resolve({
          error: { code: "NOT_FOUND", message: "Layer not found" },
        }),
    });

    await expect(deleteLayer("session-123", "invalid", "token")).rejects.toThrow(
      ApiError
    );
  });
});

describe("clearSession", () => {
  test("should make DELETE request for session", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
    });

    await clearSession("session-123", "token");

    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/operations/session?session_id=session-123"),
      expect.objectContaining({
        method: "DELETE",
      })
    );
  });

  test("should throw ApiError on failure", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 404,
      json: () =>
        Promise.resolve({
          error: { code: "NOT_FOUND", message: "Session not found" },
        }),
    });

    await expect(clearSession("invalid-session", "token")).rejects.toThrow(ApiError);
  });
});

describe("API Error Handling", () => {
  test("should handle network errors", async () => {
    mockFetch.mockRejectedValueOnce(new Error("Network error"));

    await expect(getLayers()).rejects.toThrow("Network error");
  });

  test("should handle timeout", async () => {
    mockFetch.mockRejectedValueOnce(new Error("Request timeout"));

    await expect(executeNLQuery({ query: "Test" })).rejects.toThrow("Request timeout");
  });

  test("should handle malformed JSON response", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 500,
      json: () => Promise.reject(new SyntaxError("Unexpected token")),
    });

    await expect(getLayers()).rejects.toThrow(ApiError);
  });
});
