# GaonReach — Member 1 MapLibre Integration Guide (Phase 2)

This guide gives Member 1 everything needed to embed Member 4's reusable `VillageMap` component into Next.js dashboards (`citizen`, `emergency`, `admin`, `simulation`, or `preview`).

## 1. Required Frontend Dependencies

Install in `frontend/` using your configured package manager:

```bash
# pnpm
pnpm add maplibre-gl
pnpm add -D @types/geojson

# npm
npm install maplibre-gl
npm install -D @types/geojson
```

*(Note: `lucide-react` and `@turf/*` are **not** strictly required by the core map components because Member 4 uses zero-dependency SVG/MapLibre primitives and Haversine snapping internally.)*

## 2. Required CSS Import

Import MapLibre's stylesheet once in your layout or map page:

```ts
import "maplibre-gl/dist/maplibre-gl.css";
```

## 3. Importing `VillageMap` (Next.js App Router)

Because MapLibre GL JS accesses `window` and WebGL, wrap with `next/dynamic` (`ssr: false`):

```tsx
"use client";

import dynamic from "next/dynamic";
import "maplibre-gl/dist/maplibre-gl.css";

const VillageMap = dynamic(
  () => import("@/components/maps").then((m) => m.VillageMap),
  { ssr: false },
);
```

## 4. Full Component Props (`VillageMapProps`)

| Prop | Type | Default | Description |
|---|---|---|---|
| `villageId` | `string` | **required** | Village identifier (e.g. `"V-001"`). |
| `network` | `VillageNetworkData \| null` | **required** | Normalized village nodes, roads, facilities, landmarks, residential access, optional observations & critical segment IDs. |
| `selectedVehicle` | `"ambulance" \| "car" \| "two_wheeler" \| "fire_truck"` | `"ambulance"` | Active vehicle category passed to details panel & `onRequestRoute`. |
| `selectedRoadId` | `string \| null` | uncontrolled | Optional controlled selected road segment ID. |
| `origin` | `SelectedLocation \| null` | uncontrolled | Optional controlled origin marker (`A`). |
| `destination` | `SelectedLocation \| null` | uncontrolled | Optional controlled destination marker (`B`). |
| `routes` | `RouteOverlayItem[]` | `[]` | Connected GeoJSON `LineString` route overlays (`primary`, `alternative`, `reference`, `restricted`). |
| `activeScenario` | `ScenarioOverlayConfig \| null` | `null` | Non-destructive simulation overlay (e.g. `localized_waterlogging.json`). |
| `mode` | `"citizen" \| "emergency" \| "admin" \| "simulation" \| "preview"` | `"citizen"` | Adjusts default visible layers for the dashboard role. |
| `theme` | `"light" \| "dark"` | `"light"` | Component-scoped theme (does not override your global app theme). |
| `useOfflineBasemap` | `boolean` | `false` | Forces pure offline background (also auto-activates if OSM tiles fail). |
| `className` | `string` | `undefined` | Optional container class. |

### Supported Callbacks

| Callback | Signature | Trigger |
|---|---|---|
| `onRoadSelect` | `(segmentId: string \| null) => void` | Road clicked or details panel closed. |
| `onLocationSelect` | `(location: SelectedLocation) => void` | Map click snapped to nearest node or search selection. |
| `onOriginChange` | `(origin: SelectedLocation \| null) => void` | Origin set, swapped, or cleared. |
| `onDestinationChange` | `(destination: SelectedLocation \| null) => void` | Destination set, swapped, or cleared. |
| `onReportIssue` | `(segmentId: string) => void` | User clicks **Report Issue** inside road details panel. |
| `onRouteSelect` | `(routeId: string) => void` | User clicks a route overlay. |
| `onRequestRoute` | `(origin, destination, vehicle) => void` | User clicks **Request route** once both A and B are set. |
| `onMapReady` | `() => void` | MapLibre instance finishes initial load. |

## 5. Required Container Dimensions

The parent element wrapping `<VillageMap />` **must** have an explicit height (for example `h-[560px]` or `h-screen`). MapLibre collapses to `0px` if the parent has no bounded height.

```tsx
<div className="h-[560px] w-full">
  <VillageMap villageId="V-001" network={network} mode="emergency" />
</div>
```

## 6. Dashboard Integration Examples

### Citizen Dashboard (`mode="citizen"`)
```tsx
<VillageMap
  villageId="V-001"
  network={network}
  mode="citizen"
  onReportIssue={(segmentId) => router.push(`/report?segment=${segmentId}`)}
  onRequestRoute={(origin, destination, vehicle) =>
    fetchRoute({ origin: origin.nodeId, destination: destination.nodeId, vehicle })
  }
/>
```

### Emergency Dashboard (`mode="emergency"`)
```tsx
<VillageMap
  villageId="V-001"
  network={network}
  mode="emergency"
  selectedVehicle="ambulance"
  origin={origin}
  destination={destination}
  routes={routes}
  onOriginChange={setOrigin}
  onDestinationChange={setDestination}
  onRouteSelect={setActiveRouteId}
/>
```

### Administrator Dashboard (`mode="admin"`)
```tsx
<VillageMap
  villageId="V-001"
  network={network}
  mode="admin"
  selectedRoadId={selectedRoadId}
  onRoadSelect={setSelectedRoadId}
/>
```

### Monsoon Reachability Simulator (`mode="simulation"`)
```tsx
<VillageMap
  villageId="V-001"
  network={network}
  mode="simulation"
  activeScenario={activeScenario}
  routes={simulatedRoutes}
  theme="light"
/>
```

## 7. Data Loading Expectations

Do **not** assume `datasets/gis/` is served from Next.js `public/`. Pass data either from Member 2's API or static JSON imports normalized with `normalizeVillageNetwork()` from `@/gis/data/demoDataLoader`.

## 8. Known Limitations

- Real routing calculations (`POST /api/v1/routing/calculate`) begin in Phases 3–5. Until then, `RouteLayer` renders supplied connected `LineString` overlays only.
- Vehicle suitability inside `RoadDetailsPanel` explicitly displays *"Suitability pending Member 3 AI assessment"* rather than fabricating scores.
- External OSM raster tiles require internet; when offline or blocked, `VillageMap` automatically falls back to a neutral offline basemap while keeping all village layers interactive.
