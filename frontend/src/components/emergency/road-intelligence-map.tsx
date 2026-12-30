"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Map as MapLibreMap,
  Marker,
  setWorkerUrl,
  type GeoJSONSource,
  type MapLayerMouseEvent,
  type StyleSpecification,
} from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { AlertTriangle, Compass, Layers, Minus, Plus, RotateCcw } from "lucide-react";
import {
  ROAD_CONDITION_META,
  type DemoVillageDataset,
  type RoadCondition,
  type RoadSegment,
} from "@/lib/demo-roads";
import type { RouteLocationOption, RouteOption } from "@/lib/demo-routing";
import { cn } from "@/lib/utils";

interface RoadIntelligenceMapProps {
  village: DemoVillageDataset;
  selectedRoadId: string | null;
  onSelectRoad: (roadId: string) => void;
  conditionFilter: RoadCondition | "all";
  routes?: RouteOption[];
  selectedRouteId?: string | null;
  originLocation?: RouteLocationOption | null;
  destinationLocation?: RouteLocationOption | null;
  className?: string;
}

/**
 * Generates a subtle latitude/longitude coordinate graticule around the village bounds.
 */
function buildGraticuleGeoJson(bounds: [[number, number], [number, number]]) {
  const [[swLng, swLat], [neLng, neLat]] = bounds;
  const padLng = 0.03;
  const padLat = 0.025;
  const step = 0.006;

  const features: Array<{
    type: "Feature";
    properties: Record<string, never>;
    geometry: { type: "LineString"; coordinates: [number, number][] };
  }> = [];

  for (let lng = Math.floor((swLng - padLng) / step) * step; lng <= neLng + padLng; lng += step) {
    features.push({
      type: "Feature",
      properties: {},
      geometry: {
        type: "LineString",
        coordinates: [
          [lng, swLat - padLat],
          [lng, neLat + padLat],
        ],
      },
    });
  }

  for (let lat = Math.floor((swLat - padLat) / step) * step; lat <= neLat + padLat; lat += step) {
    features.push({
      type: "Feature",
      properties: {},
      geometry: {
        type: "LineString",
        coordinates: [
          [swLng - padLng, lat],
          [neLng + padLng, lat],
        ],
      },
    });
  }

  return {
    type: "FeatureCollection" as const,
    features,
  };
}

function buildRoadsGeoJson(roads: RoadSegment[]) {
  return {
    type: "FeatureCollection" as const,
    features: roads.map((road) => ({
      type: "Feature" as const,
      id: road.id,
      properties: {
        id: road.id,
        code: road.code,
        name: road.name,
        condition: road.condition,
        color: ROAD_CONDITION_META[road.condition].color,
      },
      geometry: {
        type: "LineString" as const,
        coordinates: road.coordinates,
      },
    })),
  };
}

function buildZoneGeoJson(footprint: [number, number][]) {
  return {
    type: "FeatureCollection" as const,
    features: [
      {
        type: "Feature" as const,
        properties: {},
        geometry: {
          type: "Polygon" as const,
          coordinates: [footprint],
        },
      },
    ],
  };
}

/**
 * Self-contained dark navy MapLibre style — requires no external API keys or tile tokens.
 */
const BASE_STYLE: StyleSpecification = {
  version: 8,
  name: "GaonReach Analytical Dark",
  sources: {},
  layers: [
    {
      id: "background",
      type: "background",
      paint: {
        "background-color": "#0b1426",
      },
    },
  ],
};

export function RoadIntelligenceMap({
  village,
  selectedRoadId,
  onSelectRoad,
  conditionFilter,
  routes = [],
  selectedRouteId = null,
  originLocation = null,
  destinationLocation = null,
  className,
}: RoadIntelligenceMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const markersRef = useRef<Marker[]>([]);
  const odMarkersRef = useRef<Marker[]>([]);
  const onSelectRoadRef = useRef(onSelectRoad);
  const [mapReady, setMapReady] = useState(false);
  const [mapError, setMapError] = useState<string | null>(null);

  useEffect(() => {
    onSelectRoadRef.current = onSelectRoad;
  }, [onSelectRoad]);

  const filteredRoads = useMemo(() => {
    if (conditionFilter === "all") return village.roads;
    return village.roads.filter((road) => road.condition === conditionFilter);
  }, [village.roads, conditionFilter]);

  const handleFitBounds = useCallback(() => {
    const map = mapRef.current;
    if (!map) return;
    map.fitBounds(village.bounds, {
      padding: { top: 56, right: 56, bottom: 72, left: 56 },
      duration: 550,
    });
  }, [village.bounds]);

  const handleZoomIn = useCallback(() => {
    mapRef.current?.zoomIn({ duration: 250 });
  }, []);

  const handleZoomOut = useCallback(() => {
    mapRef.current?.zoomOut({ duration: 250 });
  }, []);

  // Initialize MapLibre instance once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    let map: MapLibreMap;
    try {
      setWorkerUrl("/maplibre/maplibre-gl-worker.mjs");
      map = new MapLibreMap({
        container: containerRef.current,
        style: BASE_STYLE,
        center: village.center,
        zoom: 13.8,
        minZoom: 11,
        maxZoom: 18,
        attributionControl: false,
      });
    } catch {
      setMapError("Interactive WebGL map could not be initialized in this browser environment.");
      return;
    }

    mapRef.current = map;

    map.on("error", () => {
      // Keep UI resilient if any rendering resource fails
      setMapError((prev) => prev ?? "Some map rendering layers failed to load.");
    });

    map.on("load", () => {
      // Reference coordinate grid
      map.addSource("graticule", {
        type: "geojson",
        data: buildGraticuleGeoJson(village.bounds),
      });
      map.addLayer({
        id: "graticule-lines",
        type: "line",
        source: "graticule",
        paint: {
          "line-color": "#1a2d4f",
          "line-width": 1,
          "line-opacity": 0.45,
        },
      });

      // Village footprint polygon
      map.addSource("village-zone", {
        type: "geojson",
        data: buildZoneGeoJson(village.footprint),
      });
      map.addLayer({
        id: "village-zone-fill",
        type: "fill",
        source: "village-zone",
        paint: {
          "fill-color": "#0f3d32",
          "fill-opacity": 0.32,
        },
      });
      map.addLayer({
        id: "village-zone-outline",
        type: "line",
        source: "village-zone",
        paint: {
          "line-color": "#10b981",
          "line-width": 1.25,
          "line-opacity": 0.4,
          "line-dasharray": [4, 3],
        },
      });

      // Road segments GeoJSON source
      map.addSource("roads", {
        type: "geojson",
        data: buildRoadsGeoJson(village.roads),
      });

      // Selected road outer glow/casing
      map.addLayer({
        id: "roads-selected-casing",
        type: "line",
        source: "roads",
        layout: {
          "line-join": "round",
          "line-cap": "round",
        },
        paint: {
          "line-color": "#ffffff",
          "line-width": 10,
          "line-opacity": 0.85,
        },
        filter: ["==", ["get", "id"], selectedRoadId ?? ""],
      });

      // Subtle dark casing for crisp line separation
      map.addLayer({
        id: "roads-casing",
        type: "line",
        source: "roads",
        layout: {
          "line-join": "round",
          "line-cap": "round",
        },
        paint: {
          "line-color": "#070d1a",
          "line-width": 7,
          "line-opacity": 0.75,
        },
      });

      // Primary condition-colored road lines
      map.addLayer({
        id: "roads-line",
        type: "line",
        source: "roads",
        layout: {
          "line-join": "round",
          "line-cap": "round",
        },
        paint: {
          "line-color": ["get", "color"],
          "line-width": 4.2,
          "line-opacity": 0.96,
        },
      });

      // Generous transparent hit target for easy click/tap selection
      map.addLayer({
        id: "roads-hit",
        type: "line",
        source: "roads",
        layout: {
          "line-join": "round",
          "line-cap": "round",
        },
        paint: {
          "line-color": "#000000",
          "line-width": 20,
          "line-opacity": 0.01,
        },
      });

      // Demo route overlay source & layers (alternative dashed + primary highlighted)
      map.addSource("demo-routes", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addLayer({
        id: "demo-routes-alt",
        type: "line",
        source: "demo-routes",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": "#94a3b8",
          "line-width": 4,
          "line-dasharray": [2, 2],
          "line-opacity": 0.78,
        },
        filter: ["==", ["get", "isSelected"], false],
      });
      map.addLayer({
        id: "demo-routes-selected-casing",
        type: "line",
        source: "demo-routes",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": "#ffffff",
          "line-width": 11,
          "line-opacity": 0.9,
        },
        filter: ["==", ["get", "isSelected"], true],
      });
      map.addLayer({
        id: "demo-routes-selected",
        type: "line",
        source: "demo-routes",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": "#10b981",
          "line-width": 6,
          "line-opacity": 0.98,
        },
        filter: ["==", ["get", "isSelected"], true],
      });

      map.on("mouseenter", "roads-hit", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "roads-hit", () => {
        map.getCanvas().style.cursor = "";
      });

      map.on("click", "roads-hit", (event: MapLayerMouseEvent) => {
        const feature = event.features?.[0];
        const id = feature?.properties?.id;
        if (typeof id === "string") {
          onSelectRoadRef.current(id);
        }
      });

      map.fitBounds(village.bounds, {
        padding: { top: 56, right: 56, bottom: 72, left: 56 },
        duration: 0,
      });

      setMapReady(true);
    });

    const container = containerRef.current;
    const resizeObserver =
      typeof ResizeObserver !== "undefined"
        ? new ResizeObserver(() => {
            map.resize();
          })
        : null;
    resizeObserver?.observe(container);

    return () => {
      resizeObserver?.disconnect();
      markersRef.current.forEach((marker) => marker.remove());
      markersRef.current = [];
      odMarkersRef.current.forEach((marker) => marker.remove());
      odMarkersRef.current = [];
      map.remove();
      mapRef.current = null;
      setMapReady(false);
    };
    // Initial mount only — subsequent updates sync via dedicated effect below
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Sync village dataset, filtered roads, and HTML landmark markers
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;

    const graticuleSource = map.getSource("graticule") as GeoJSONSource | undefined;
    graticuleSource?.setData(buildGraticuleGeoJson(village.bounds));

    const zoneSource = map.getSource("village-zone") as GeoJSONSource | undefined;
    zoneSource?.setData(buildZoneGeoJson(village.footprint));

    const roadsSource = map.getSource("roads") as GeoJSONSource | undefined;
    roadsSource?.setData(buildRoadsGeoJson(filteredRoads));

    // Refresh crisp settlement & facility HTML labels (avoids external font/glyph requests)
    markersRef.current.forEach((marker) => marker.remove());
    const markers = village.landmarks.map((landmark) => {
      const el = document.createElement("div");
      el.title = landmark.name;
      el.className = "select-none flex items-center gap-1.5";

      const isPrimary = landmark.kind !== "hub";
      const dot = document.createElement("span");
      dot.style.width = landmark.kind === "village" ? "8px" : "6px";
      dot.style.height = landmark.kind === "village" ? "8px" : "6px";
      dot.style.borderRadius = "9999px";
      dot.style.backgroundColor =
        landmark.kind === "health"
          ? "#34d399"
          : landmark.kind === "school"
            ? "#e9a23b"
            : "#f8fafc";
      dot.style.boxShadow = "0 0 0 2px rgba(11,20,38,0.85)";
      el.appendChild(dot);

      if (isPrimary) {
        const label = document.createElement("span");
        label.textContent = landmark.name;
        label.style.fontFamily = "var(--gr-font-body)";
        label.style.fontSize = landmark.kind === "village" ? "11px" : "10px";
        label.style.fontWeight = landmark.kind === "village" ? "700" : "500";
        label.style.color = landmark.kind === "village" ? "#f8fafc" : "#cbd5e1";
        label.style.backgroundColor = "rgba(11,20,38,0.84)";
        label.style.border = "1px solid rgba(255,255,255,0.12)";
        label.style.borderRadius = "4px";
        label.style.padding = "1px 5px";
        label.style.whiteSpace = "nowrap";
        label.style.pointerEvents = "none";
        el.appendChild(label);
      }

      return new Marker({ element: el, anchor: isPrimary ? "left" : "center", offset: isPrimary ? [4, 0] : [0, 0] })
        .setLngLat(landmark.coordinates)
        .addTo(map);
    });
    markersRef.current = markers;
  }, [mapReady, village, filteredRoads]);

  // Refit bounds when village changes
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    map.fitBounds(village.bounds, {
      padding: { top: 64, right: 92, bottom: 76, left: 48 },
      duration: 500,
    });
  }, [village.id, village.bounds, mapReady]);

  // Update selected road highlight filter
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || !map.getLayer("roads-selected-casing")) return;
    map.setFilter("roads-selected-casing", ["==", ["get", "id"], selectedRoadId ?? ""]);
  }, [selectedRoadId, mapReady]);

  // Sync demo route overlays and origin/destination pins
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;

    const activeId = selectedRouteId ?? routes[0]?.id ?? "";
    const routeSource = map.getSource("demo-routes") as GeoJSONSource | undefined;
    routeSource?.setData({
      type: "FeatureCollection",
      features: routes.map((route) => ({
        type: "Feature",
        properties: {
          id: route.id,
          isSelected: route.id === activeId,
        },
        geometry: {
          type: "LineString",
          coordinates: route.coordinates,
        },
      })),
    });

    odMarkersRef.current.forEach((m) => m.remove());
    odMarkersRef.current = [];

    const createPin = (coords: [number, number], glyph: string, bg: string, title: string) => {
      const el = document.createElement("div");
      el.title = title;
      el.style.width = "24px";
      el.style.height = "24px";
      el.style.borderRadius = "9999px";
      el.style.backgroundColor = bg;
      el.style.color = "#ffffff";
      el.style.fontFamily = "var(--gr-font-display)";
      el.style.fontSize = "11px";
      el.style.fontWeight = "800";
      el.style.display = "flex";
      el.style.alignItems = "center";
      el.style.justifyContent = "center";
      el.style.border = "2px solid #ffffff";
      el.style.boxShadow = "0 2px 8px rgba(0,0,0,0.45)";
      el.textContent = glyph;
      return new Marker({ element: el }).setLngLat(coords).addTo(map);
    };

    if (originLocation && routes.length > 0) {
      odMarkersRef.current.push(
        createPin(originLocation.coordinates, "O", "#0f3d32", `Origin: ${originLocation.label}`),
      );
    }
    if (destinationLocation && routes.length > 0) {
      odMarkersRef.current.push(
        createPin(destinationLocation.coordinates, "D", "#ef4444", `Destination: ${destinationLocation.label}`),
      );
    }
  }, [mapReady, routes, selectedRouteId, originLocation, destinationLocation]);

  return (
    <div
      className={cn(
        "relative h-[440px] w-full overflow-hidden rounded-xl border border-[var(--gr-navy-700)] bg-[var(--gr-navy-900)] shadow-[var(--gr-shadow-sm)] sm:h-[520px] lg:h-[600px]",
        className,
      )}
    >
      {/* Top map overlay strip */}
      <div className="pointer-events-none absolute top-3 right-3 left-3 z-10 flex items-start justify-between gap-2">
        <div className="pointer-events-auto inline-flex items-center gap-2 rounded-lg border border-white/12 bg-[var(--gr-navy-950)]/88 px-3 py-1.5 text-xs text-slate-200 shadow-sm">
          <Layers className="h-3.5 w-3.5 text-[var(--gr-emerald-400)]" />
          <span className="font-semibold text-white">{village.name}</span>
          <span className="hidden text-slate-400 sm:inline">· Demo Network</span>
        </div>

        {/* Zoom & reset controls */}
        <div
          role="group"
          aria-label="Map navigation controls"
          className="pointer-events-auto flex flex-col overflow-hidden rounded-lg border border-white/12 bg-[var(--gr-navy-950)]/90 shadow-sm"
        >
          <button
            type="button"
            onClick={handleZoomIn}
            aria-label="Zoom in"
            title="Zoom in"
            className="flex h-8 w-8 items-center justify-center border-b border-white/10 text-slate-200 transition-colors hover:bg-white/10 hover:text-white cursor-pointer"
          >
            <Plus className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={handleZoomOut}
            aria-label="Zoom out"
            title="Zoom out"
            className="flex h-8 w-8 items-center justify-center border-b border-white/10 text-slate-200 transition-colors hover:bg-white/10 hover:text-white cursor-pointer"
          >
            <Minus className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={handleFitBounds}
            aria-label="Reset map view"
            title="Reset & fit village bounds"
            className="flex h-8 w-8 items-center justify-center text-slate-200 transition-colors hover:bg-white/10 hover:text-[var(--gr-emerald-400)] cursor-pointer"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Map canvas or graceful fallback */}
      {mapError ? (
        <div className="flex flex-1 flex-col items-center justify-center px-6 py-12 text-center">
          <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full border border-amber-400/30 bg-amber-500/15 text-amber-300">
            <AlertTriangle className="h-5 w-5" />
          </div>
          <h3 className="font-display text-base font-semibold text-white">
            Map Canvas Unavailable
          </h3>
          <p className="mt-1.5 max-w-md text-xs leading-relaxed text-slate-300">
            {mapError} You can still inspect every demo road segment using the road list in the side panel.
          </p>
        </div>
      ) : (
        <div
          ref={containerRef}
          className="absolute inset-0 h-full w-full"
          aria-label="Interactive village road network map"
        />
      )}

      {/* Bottom condition legend */}
      <div className="pointer-events-none absolute right-3 bottom-3 left-3 z-10 flex flex-wrap items-center justify-between gap-2">
        <div className="pointer-events-auto flex flex-wrap items-center gap-x-3.5 gap-y-1.5 rounded-lg border border-white/12 bg-[var(--gr-navy-950)]/90 px-3 py-2 text-[11px] text-slate-200 shadow-sm">
          {(["good", "warning", "critical", "unknown"] as RoadCondition[]).map((status) => (
            <span key={status} className="inline-flex items-center gap-1.5">
              <span
                aria-hidden="true"
                className="h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: ROAD_CONDITION_META[status].color }}
              />
              <span className="font-medium">{ROAD_CONDITION_META[status].shortLabel}</span>
            </span>
          ))}
        </div>

        <div className="pointer-events-auto hidden items-center gap-1.5 rounded-lg border border-white/10 bg-[var(--gr-navy-950)]/82 px-2.5 py-1.5 text-[10.5px] text-slate-400 sm:inline-flex">
          <Compass className="h-3.5 w-3.5 text-[var(--gr-emerald-400)]" />
          <span className="font-mono">
            {village.center[1].toFixed(3)}°N, {village.center[0].toFixed(3)}°E
          </span>
        </div>
      </div>
    </div>
  );
}
