---
name: implementing-leaflet-maps
description: Creates map components using Leaflet and react-leaflet for the GeoNL frontend. Handles GeoJSON visualization, layer styling, markers, popups, and spatial interactions. Use when building map features.
---

# Implementing Leaflet Maps

## Quick Reference

- Use `react-leaflet` with Next.js dynamic imports (`{ ssr: false }`)
- Main map component: `frontend/src/components/map/MapView.tsx`
- Layer components: `frontend/src/components/map/layers/`
- Always use `"use client"` directive for map components
- Access Leaflet via `require('leaflet')` inside components to avoid SSR issues

## When to Use

- Adding new map visualization types (choropleth, clusters, heatmap)
- Creating interactive map layers with popups and click handlers
- Implementing custom map controls (basemap switcher, legend)
- Building GeoJSON-based data visualization on maps
- Adding spatial interaction features (fit bounds, zoom to feature)

## When NOT to Use

- For non-map React components (use `implementing-react-components` skill)
- For state management (use `managing-zustand-state` skill)
- For API data fetching (use `using-tanstack-query` skill)

## Implementation Guide

```
Is this a map-related component?
├─ Yes → What type?
│   ├─ Visualization layer? → frontend/src/components/map/layers/
│   ├─ Map control? → frontend/src/components/map/controls/
│   ├─ Map utility? → frontend/src/components/map/utils/
│   └─ Main map view? → frontend/src/components/map/MapView.tsx
└─ No → Use implementing-react-components skill
```

## Technology Stack

- **Leaflet**: Core mapping library
- **react-leaflet**: React bindings for Leaflet
- **leaflet.markercluster**: Point clustering (dynamic import)
- **leaflet.heat**: Heatmap visualization (dynamic import)

## Examples

**Example 1: Dynamic Imports to Avoid SSR Issues**

```typescript
// From: frontend/src/components/map/MapView.tsx:47-55
import dynamic from "next/dynamic";

// Dynamic imports to avoid SSR issues with Leaflet
const MapContainer = dynamic(
  () => import("react-leaflet").then((mod) => mod.MapContainer),
  { ssr: false }
);
const GeoJSON = dynamic(
  () => import("react-leaflet").then((mod) => mod.GeoJSON),
  { ssr: false }
);
```

**Explanation**: Leaflet requires `window` object, which doesn't exist during SSR. Dynamic imports with `{ ssr: false }` ensure components only load on client.

**Example 2: Client-Side Only Wrapper Pattern**

```typescript
// From: frontend/src/components/map/MapView.tsx:364-382
export function MapView({ className }: MapViewProps) {
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) {
    return (
      <div
        className={`flex h-full w-full items-center justify-center bg-muted ${className || ""}`}
      >
        <div className="text-muted-foreground">Loading map...</div>
      </div>
    );
  }

  return <LeafletMapInner className={className} />;
}
```

**Explanation**: Outer wrapper shows loading state during SSR. Inner component only renders after hydration (`mounted === true`).

**Example 3: Accessing Leaflet Inside Components**

```typescript
// From: frontend/src/components/map/MapView.tsx:74-76
const leaflet = require("leaflet") as typeof import("leaflet");
const geoJsonLayer = leaflet.geoJSON(geojson);
const bounds = geoJsonLayer.getBounds();
```

**Explanation**: Use `require()` inside components for SSR-safe Leaflet access. Type cast ensures TypeScript support.

**Example 4: FitBounds Controller Pattern**

```typescript
// From: frontend/src/components/map/MapView.tsx:57-88
function FitBoundsController({
  geojson,
}: {
  geojson: FeatureCollection | null;
}) {
  const MapUpdater = () => {
    const reactLeaflet = require("react-leaflet") as {
      useMap: () => LeafletMap;
    };
    const map = reactLeaflet.useMap();

    useEffect(() => {
      if (!map || !geojson?.features?.length) return;

      const leaflet = require("leaflet") as typeof import("leaflet");
      const geoJsonLayer = leaflet.geoJSON(geojson);
      const bounds = geoJsonLayer.getBounds();

      if (bounds.isValid()) {
        map.fitBounds(bounds, { padding: [50, 50], maxZoom: 15 });
      }
    }, [map, geojson?.features?.length]);

    return null;
  };

  return <MapUpdater />;
}
```

**Explanation**: Child component accesses map via `useMap()` hook. Uses nested component pattern for SSR safety.

**Example 5: GeoJSON Styling with Point Support**

```typescript
// From: frontend/src/components/map/MapView.tsx:140-163
const getFeatureStyle = useCallback((feature: Feature | undefined) => {
  const color = getLayerColor(feature);
  const geometryType = feature?.geometry?.type;

  if (geometryType === "Point" || geometryType === "MultiPoint") {
    return {
      radius: 8,
      fillColor: color,
      color: "#ffffff",
      weight: 2,
      opacity: 1,
      fillOpacity: 0.8,
    };
  }

  return {
    fillColor: color,
    color: color,
    weight: 2,
    opacity: 1,
    fillOpacity: 0.4,
  };
}, []);
```

**Explanation**: Different styles for points vs polygons. Points use `radius` for circle markers. Use `useCallback` to prevent re-renders.

**Example 6: Point to Circle Marker**

```typescript
// From: frontend/src/components/map/MapView.tsx:178-187
const pointToLayer = useCallback(
  (feature: Feature, latlng: L.LatLng) => {
    const leaflet = require("leaflet") as typeof import("leaflet");
    const style = getFeatureStyle(feature);
    return leaflet.circleMarker(latlng, style);
  },
  [getFeatureStyle]
);

// Usage in GeoJSON component:
<GeoJSON
  data={queryResults}
  style={getFeatureStyle}
  pointToLayer={pointToLayer}
  onEachFeature={onEachFeature}
/>
```

**Explanation**: `pointToLayer` converts GeoJSON points to circle markers. Required for custom point styling.

**Example 7: Popup and Click Handler**

```typescript
// From: frontend/src/components/map/MapView.tsx:165-176
const onEachFeature = useCallback(
  (feature: Feature, layer: L.Layer) => {
    const popupContent = createPopupContent(feature.properties || {});
    layer.bindPopup(popupContent);

    layer.on("click", () => {
      setSelectedFeature(feature as Feature<Geometry>);
    });
  },
  [setSelectedFeature]
);
```

**Explanation**: Bind popup to each feature. Register click handler to update selected feature in store.

**Example 8: XSS-Safe Popup Content**

```typescript
// From: frontend/src/components/map/MapView.tsx:403-411
function escapeHtml(unsafe: string): string {
  return unsafe
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

// Used in createPopupContent() to sanitize all values
const displayValue = escapeHtml(value === null ? "N/A" : String(value));
```

**Explanation**: Always escape HTML in popup content to prevent XSS attacks from GeoJSON properties.

**Example 9: Custom Layer Component (Cluster)**

```typescript
// From: frontend/src/components/map/layers/ClusterLayer.tsx:132-145
export function ClusterLayer({
  data,
  color = "#3b82f6",
  onFeatureClick,
}: ClusterLayerProps) {
  const clusterGroupRef = useRef<L.FeatureGroup | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const isMountedRef = useRef(true);

  // Validate and sanitize color to prevent CSS injection
  const safeColor = isValidHexColor(color) ? color : "#3b82f6";

  // ... async initialization with dynamic imports
}
```

**Explanation**: Custom layers use refs to track map and layer state. Validate user input (colors) to prevent injection.

**Example 10: Dynamic Plugin Import**

```typescript
// From: frontend/src/components/map/layers/ClusterLayer.tsx:186-187
const leaflet = (await import("leaflet")).default;
await import("leaflet.markercluster");

// Then use extended Leaflet
const L = leaflet as any;
const markers = L.markerClusterGroup({
  chunkedLoading: true,
  maxClusterRadius: 50,
  // ...
});
```

**Explanation**: Leaflet plugins must be dynamically imported after Leaflet. Use `as any` for extended functionality.

**Example 11: Map State Integration with Zustand**

```typescript
// From: frontend/src/components/map/MapView.tsx:92-105
const {
  queryResults,
  setSelectedFeature,
  mapState,
  setMapState,
  visualizationConfig,
  basemap,
  // ...
} = useAppStore();

// Handle map move events
map.on("moveend", () => {
  const center = map.getCenter();
  setMapState({
    center: [center.lng, center.lat],
    zoom: map.getZoom(),
  });
});
```

**Explanation**: Store map state in Zustand for persistence. Update on map move events.

## Quality Checklist

- [ ] Uses `"use client"` directive at file top
- [ ] Dynamic imports for react-leaflet components with `{ ssr: false }`
- [ ] Uses `require()` for runtime Leaflet access, not top-level import
- [ ] Implements mounted state check for SSR safety
- [ ] Escapes HTML in popup content (XSS prevention)
- [ ] Validates user input (colors, coordinates)
- [ ] Uses `useCallback` for style and event handler functions
- [ ] Cleans up layers on unmount (removes from map)
- [ ] Validates coordinates before creating markers
- [ ] Uses ref pattern for async initialization

## Common Mistakes

- **Top-level Leaflet import**: Breaks SSR → Use `require()` inside components or dynamic import
- **Missing SSR check**: Hydration mismatch errors → Use mounted state wrapper pattern
- **Direct HTML in popups**: XSS vulnerability → Always escape with `escapeHtml()`
- **No coordinate validation**: Invalid points crash map → Check `isFinite()` and bounds
- **Missing layer cleanup**: Memory leaks → Remove layers in useEffect cleanup
- **Inline style functions**: Causes re-renders → Wrap with `useCallback`
- **Hardcoded tile URLs**: Breaks basemap switching → Use BasemapTileLayer component

## Validation

- [ ] Map renders without SSR errors
- [ ] GeoJSON data displays correctly
- [ ] Click events fire and update store
- [ ] Popups show with escaped content
- [ ] Map fits bounds on data change
- [ ] No console errors during navigation

## Related Skills

- [implementing-react-components](../frontend/implementing-react-components.md) - For non-map React components
- [managing-zustand-state](../frontend/managing-zustand-state.md) - For map state management
- [using-tanstack-query](../frontend/using-tanstack-query.md) - For fetching GeoJSON data
