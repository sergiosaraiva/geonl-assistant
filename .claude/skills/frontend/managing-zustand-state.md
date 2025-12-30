---
name: managing-zustand-state
description: Manages global application state using Zustand stores in the GeoNL frontend. Use when handling session state, query results, map state, temporary layers, or cross-component data sharing.
---

# Managing Zustand State

## Quick Reference

- Define stores in `frontend/src/stores/`
- Use TypeScript interfaces for state and actions
- Access state with `useAppStore()` hook
- Use selectors to prevent unnecessary re-renders
- Keep stores focused: one store per domain

## When to Use

- Sharing state between unrelated components (chat <-> map)
- Storing query results that persist across navigation
- Managing session data (sessionId, messages, query history)
- Tracking UI state that affects multiple components (selected feature, visible layers)

## When NOT to Use

- For server state/API data (use TanStack Query instead)
- For form input state (use local `useState`)
- For derived/computed values (compute in component or use selectors)

## Implementation Guide

```
What kind of state?
├─ Server data (API responses) → Use TanStack Query, not Zustand
├─ Session state (sessionId, messages) → frontend/src/stores/appStore.ts
├─ Map state (queryResults, selectedFeature) → frontend/src/stores/appStore.ts
├─ Temporary layers (operation results) → frontend/src/stores/appStore.ts
├─ User preferences → Create frontend/src/stores/settingsStore.ts
└─ Component-local state → Use useState/useReducer
```

## Examples

**Example 1: Main App Store with Typed Interface**

```typescript
// From: frontend/src/stores/appStore.ts:1-66
import { create } from "zustand";
import type { FeatureCollection, Feature, Geometry } from "geojson";
import type { Message, MapState, TemporaryLayer, OperationPreview } from "@/types";

interface AppState {
  // Session
  sessionId: string;

  // Chat
  messages: Message[];
  isQuerying: boolean;

  // Map
  mapState: MapState;
  queryResults: FeatureCollection | null;
  selectedFeature: Feature<Geometry> | null;

  // Temporary Layers (from operations)
  temporaryLayers: TemporaryLayer[];
  visibleTempLayers: string[];

  // Operation state
  operationPreview: OperationPreview | null;
  showOperationConfirm: boolean;
  isExecutingOperation: boolean;

  // Actions
  addMessage: (message: Omit<Message, "id" | "timestamp">) => void;
  updateLastMessage: (updates: Partial<Message>) => void;
  clearMessages: () => void;
  setQuerying: (isQuerying: boolean) => void;
  setQueryResults: (results: FeatureCollection | null) => void;
  setSelectedFeature: (feature: Feature<Geometry> | null) => void;
  setTemporaryLayers: (layers: TemporaryLayer[]) => void;
  addTemporaryLayer: (layer: TemporaryLayer) => void;
  removeTemporaryLayer: (layerId: string) => void;
  toggleTempLayerVisibility: (layerId: string) => void;
}
```

**Explanation**: Interface separates state from actions. Uses `Omit<>` for actions that auto-generate fields. Groups related state together.

**Example 2: Store Implementation with Actions**

```typescript
// From: frontend/src/stores/appStore.ts:68-136
export const useAppStore = create<AppState>((set) => ({
  // Initial state
  sessionId: crypto.randomUUID(),
  messages: [],
  isQuerying: false,
  mapState: {
    center: [-74.006, 40.7128], // NYC
    zoom: 12,
  },
  queryResults: null,
  selectedFeature: null,
  temporaryLayers: [],
  visibleTempLayers: [],

  // Actions
  addMessage: (message) =>
    set((state) => ({
      messages: [
        ...state.messages,
        {
          ...message,
          id: crypto.randomUUID(),
          timestamp: new Date(),
        },
      ],
    })),

  updateLastMessage: (updates) =>
    set((state) => {
      const messages = [...state.messages];
      if (messages.length > 0) {
        messages[messages.length - 1] = {
          ...messages[messages.length - 1],
          ...updates,
        };
      }
      return { messages };
    }),

  clearMessages: () =>
    set({
      messages: [],
      queryResults: null,
      temporaryLayers: [],
      visibleTempLayers: [],
      sessionId: crypto.randomUUID(),
    }),

  setQuerying: (isQuerying) => set({ isQuerying }),
  setQueryResults: (queryResults) => set({ queryResults }),
  setSelectedFeature: (selectedFeature) => set({ selectedFeature }),
}));
```

**Explanation**: Actions are co-located with state inside `create()`. Uses spread operators for immutable updates. Auto-generates IDs inside actions, not callers.

**Example 3: Toggle and Array Actions**

```typescript
// From: frontend/src/stores/appStore.ts:149-171
// Temporary layer actions
setTemporaryLayers: (layers) => set({ temporaryLayers: layers }),

addTemporaryLayer: (layer) =>
  set((state) => ({
    temporaryLayers: [...state.temporaryLayers, layer],
    visibleTempLayers: [...state.visibleTempLayers, layer.layer_id],
  })),

removeTemporaryLayer: (layerId) =>
  set((state) => ({
    temporaryLayers: state.temporaryLayers.filter(
      (l) => l.layer_id !== layerId
    ),
    visibleTempLayers: state.visibleTempLayers.filter((id) => id !== layerId),
  })),

toggleTempLayerVisibility: (layerId) =>
  set((state) => ({
    visibleTempLayers: state.visibleTempLayers.includes(layerId)
      ? state.visibleTempLayers.filter((id) => id !== layerId)
      : [...state.visibleTempLayers, layerId],
  })),
```

**Explanation**: Toggle pattern uses conditional array filter/spread. Add action updates related arrays together. Remove cleans up all related state.

**Example 4: Using Store with Selectors**

```typescript
// From: frontend/src/components/chat/ChatInterface.tsx:16-18
export function ChatInterface({ className }: ChatInterfaceProps) {
  // Select only what you need - prevents re-renders when other state changes
  const { messages, isQuerying, clearMessages, addMessage, sessionId } = useAppStore();
  const { mutate: executeQuery } = useNLQuery();
  // ...
}

// Better: Individual selectors for optimal re-renders
const messages = useAppStore((state) => state.messages);
const isQuerying = useAppStore((state) => state.isQuerying);
const addMessage = useAppStore((state) => state.addMessage);
```

**Explanation**: Destructuring is convenient but re-renders on any state change. Individual selectors only re-render when that specific value changes.

**Example 5: Computed/Derived Values**

```typescript
// Pattern: Compute in component with useMemo
import { useMemo } from "react";

export function ResultsCount() {
  const queryResults = useAppStore((state) => state.queryResults);

  const stats = useMemo(() => {
    if (!queryResults?.features) {
      return { count: 0, hasResults: false };
    }
    return {
      count: queryResults.features.length,
      hasResults: queryResults.features.length > 0,
    };
  }, [queryResults]);

  return <span>{stats.count} results</span>;
}
```

**Explanation**: Don't store derived values in Zustand. Compute them in components using `useMemo`. This keeps the store minimal and avoids stale data.

## Quality Checklist

- [ ] Store has TypeScript interface for state shape
- [ ] Actions defined inside `create()` call
- [ ] Components use selectors (not `useAppStore()` directly)
- [ ] No API calls inside store (use TanStack Query)
- [ ] State updates are immutable (spread operators)
- [ ] Related state updated together in single action

## Common Mistakes

- **Subscribing to entire store**: Causes re-renders on any change → Use selectors: `useAppStore((s) => s.messages)`
- **Mutating state directly**: Breaks reactivity → Always return new objects in `set()`
- **Storing API data in Zustand**: Duplicates TanStack Query cache → Use TanStack Query for server state
- **Creating actions outside store**: Loses TypeScript inference → Define actions in `create()` callback
- **Storing derived values**: Gets stale → Compute with `useMemo` in components

## Validation

- [ ] Store defined with TypeScript interface
- [ ] Components use selectors for subscriptions
- [ ] No circular dependencies between stores
- [ ] Store actions can be tested independently

## Related Skills

- [implementing-react-components](../frontend/implementing-react-components.md) - For component creation
- [using-tanstack-query](../frontend/using-tanstack-query.md) - For server state
- [writing-unit-tests](../testing/writing-unit-tests.md) - For testing store logic
