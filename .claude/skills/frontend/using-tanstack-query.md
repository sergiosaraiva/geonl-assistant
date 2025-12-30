---
name: using-tanstack-query
description: Creates TanStack Query mutations and queries for API data in the GeoNL frontend. Use when fetching data, executing queries, or managing server state with optimistic updates and side effects.
---

# Using TanStack Query

## Quick Reference

- Place query hooks in `frontend/src/hooks/`
- Use `useMutation` for POST/PUT/DELETE operations
- Use `useQuery` for GET operations with caching
- Integrate with Zustand for side effects (update store on success)
- Use `onMutate`/`onSuccess`/`onError`/`onSettled` callbacks

## When to Use

- Making API calls to backend endpoints
- Executing natural language queries
- Uploading files or layers
- Fetching user data, layer lists, query history

## When NOT to Use

- For client-only state (use Zustand)
- For form input state (use `useState`)
- For one-off computations (no caching needed)

## Implementation Guide

```
What type of API call?
├─ Query execution (POST /api/v1/query) → useMutation with store updates
├─ Data fetching (GET /api/v1/layers) → useQuery with caching
├─ File upload (POST /api/v1/layers/upload) → useMutation with progress
└─ Delete operation (DELETE /api/v1/...) → useMutation with optimistic update
```

## Examples

**Example 1: NL Query Mutation with Zustand Integration**

```typescript
// From: frontend/src/hooks/useNLQuery.ts:1-53
"use client";

import { useMutation } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import { executeNLQuery } from "@/lib/api";
import { useAppStore } from "@/stores/appStore";
import type { QueryRequest, QueryResponse } from "@/types";

export function useNLQuery() {
  const { data: session } = useSession();
  const { addMessage, updateLastMessage, setQuerying, setQueryResults } = useAppStore();

  return useMutation({
    mutationFn: async (request: QueryRequest) => {
      const token = session?.accessToken;
      return executeNLQuery(request, token);
    },
    onMutate: () => {
      // Optimistic: show loading state immediately
      setQuerying(true);
      addMessage({
        role: "assistant",
        content: "",
        isLoading: true,
      });
    },
    onSuccess: (data: QueryResponse) => {
      // Update the loading message with actual response
      updateLastMessage({
        content: data.explanation || `Found ${data.result_count} results.`,
        isLoading: false,
        geojson: data.geojson,
        suggestions: data.suggestions,
      });

      // Update map with results
      if (data.geojson) {
        setQueryResults(data.geojson);
      }
    },
    onError: (error: Error) => {
      updateLastMessage({
        content: "Sorry, I couldn't process your query.",
        isLoading: false,
        error: error.message,
      });
    },
    onSettled: () => {
      // Always runs - cleanup loading state
      setQuerying(false);
    },
  });
}
```

**Explanation**:
- `mutationFn`: The actual API call
- `onMutate`: Runs before API call - add loading message
- `onSuccess`: API succeeded - update message with response
- `onError`: API failed - show error message
- `onSettled`: Runs after success or error - cleanup

**Example 2: Using the Query Hook in Components**

```typescript
// From: frontend/src/components/chat/ChatInterface.tsx:16-36
export function ChatInterface({ className }: ChatInterfaceProps) {
  const { messages, isQuerying, addMessage, sessionId } = useAppStore();
  const { mutate: executeQuery } = useNLQuery();

  const handleSubmit = (query: string) => {
    // Add user message
    addMessage({
      role: "user",
      content: query,
    });

    // Execute mutation
    executeQuery({ query, session_id: sessionId });
  };

  return (
    // ... component JSX
    <QueryInput onSubmit={handleSubmit} isLoading={isQuerying} />
  );
}
```

**Explanation**: Destructure `mutate` from hook and rename to descriptive name (`executeQuery`). Call with request object. Loading state managed via Zustand.

**Example 3: Query Hook Pattern for GET Requests**

```typescript
// Pattern: useQuery for data fetching with caching
import { useQuery } from "@tanstack/react-query";
import { fetchUserLayers } from "@/lib/api";

export function useUserLayers() {
  const { data: session } = useSession();

  return useQuery({
    queryKey: ["userLayers", session?.user?.id],
    queryFn: () => fetchUserLayers(session?.accessToken),
    enabled: !!session?.accessToken, // Only fetch when authenticated
    staleTime: 5 * 60 * 1000, // 5 minutes
    refetchOnWindowFocus: false,
  });
}

// Usage in component
function LayerList() {
  const { data: layers, isLoading, error } = useUserLayers();

  if (isLoading) return <Spinner />;
  if (error) return <Error message={error.message} />;

  return (
    <ul>
      {layers?.map((layer) => (
        <li key={layer.id}>{layer.name}</li>
      ))}
    </ul>
  );
}
```

**Explanation**:
- `queryKey`: Unique identifier for caching (invalidate with this key)
- `enabled`: Only fetch when condition is true
- `staleTime`: How long data is considered fresh
- Returns `{ data, isLoading, error, refetch }`

**Example 4: Mutation with Query Invalidation**

```typescript
// Pattern: Invalidate related queries after mutation
import { useMutation, useQueryClient } from "@tanstack/react-query";

export function useDeleteLayer() {
  const queryClient = useQueryClient();
  const { data: session } = useSession();

  return useMutation({
    mutationFn: (layerId: string) => deleteLayer(layerId, session?.accessToken),
    onSuccess: () => {
      // Invalidate and refetch user layers
      queryClient.invalidateQueries({ queryKey: ["userLayers"] });
      // Invalidate quota info
      queryClient.invalidateQueries({ queryKey: ["quota"] });
    },
  });
}
```

**Explanation**: Use `queryClient.invalidateQueries()` to refetch related data after mutations that change server state.

## Quality Checklist

- [ ] Hook uses `"use client"` directive
- [ ] Token retrieved from session and passed to API functions
- [ ] `onSettled` used for cleanup (not just `onSuccess`/`onError`)
- [ ] Store actions extracted at hook level, not inside callbacks
- [ ] `enabled` option used for conditional fetching
- [ ] TypeScript types for request/response

## Common Mistakes

- **Not handling all states**: Query can be loading, error, or success → Handle all three in UI
- **Token not passed to API**: Unauthenticated requests → Get token from `useSession()` and pass to API
- **Cleanup only in onSuccess**: Error path leaks state → Use `onSettled` for cleanup
- **Calling hooks conditionally**: Violates Rules of Hooks → Use `enabled` option instead
- **Storing response in Zustand**: Duplicates cache → Only store what Zustand needs (e.g., selected item)

## Validation

- [ ] Mutation callbacks fire in correct order (onMutate → onSuccess/onError → onSettled)
- [ ] Loading states show during API calls
- [ ] Error states display user-friendly messages
- [ ] Successful responses update UI correctly

## Related Skills

- [implementing-react-components](../frontend/implementing-react-components.md) - For component creation
- [managing-zustand-state](../frontend/managing-zustand-state.md) - For client state
- [building-api-client](../frontend/building-api-client.md) - For API functions
