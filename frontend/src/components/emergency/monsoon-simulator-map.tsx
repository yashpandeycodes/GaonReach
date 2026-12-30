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
import { AlertTriangle, CloudRain, Minus, Plus, RotateCcw } from "lucide-react";
import type { DemoVillageDataset } from "@/lib/demo-roads";
import {
  ACCESSIBILITY_META,
  type AtRiskLandmark,
  type SimulatedRoadResult,
} from "@/lib/monsoon-simulator";
import { cn } from "@/lib/utils";

interface MonsoonSimulatorMapProps {
  village: DemoVillageDataset;
  results: SimulatedRoadResult[];
  atRiskLandmarks: AtRiskLandmark[];
  selectedRoadId: string | null;
  onSelectRoad: (roadId: string) => void;
  rainfallMmHr: number;
}

const BASE_STYLE: StyleSpecification = {
  version: 8,
  name: "GaonReach Monsoon Analytical Dark",
  sources: {},
  layers: [
    {
      id: "background",
      type: "background",
      paint: { "background-color": "#0b1426" },
    },
  ],
};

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
      geometry: { type: "LineString", coordinates: [[lng, swLat - padLat], [lng, neLat + padLat]] },
    });
  }
  for (let lat = Math.floor((swLat - padLat) / step) * step; lat <= neLat + padLat; lat += step) {
    features.push({
      type: "Feature",
      properties: {},
      geometry: { type: "LineString", coordinates: [[swLng - padLng, lat], [neLng + padLng, lat]] },
    });
  }
  return { type: "FeatureCollection" as const, features };
}

function buildSimulatedRoadsGeoJson(results: SimulatedRoadResult[]) {
  return {
    type: "FeatureCollection" as const,
    features: results.map((res) => ({
      type: "Feature" as const,
      id: res.road.id,
      properties: {
        id: res.road.id,
        code: res.road.code,
        color: ACCESSIBILITY_META[res.simulatedStatus].color,
        floodRisk: res.floodRisk,
        worsened: res.worsened,
        isHighRisk: res.floodRisk === "high" || res.floodRisk === "severe",
      },
      geometry: {
        type: "LineString" as const,
        coordinates: res.road.coordinates,
      },
    })),
  };
}

export function MonsoonSimulatorMap({
  village,
  results,
  atRiskLandmarks,
  selectedRoadId,
  onSelectRoad,
  rainfallMmHr,
}: MonsoonSimulatorMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const markersRef = useRef<Marker[]>([]);
  const onSelectRoadRef = useRef(onSelectRoad);
  const [mapReady, setMapReady] = useState(false);
  const [mapError, setMapError] = useState<string | null>(null);

  useEffect(() => {
    onSelectRoadRef.current = onSelectRoad;
  }, [onSelectRoad]);

  const riskByLandmarkId = useMemo(
    () => new Map(atRiskLandmarks.map((item) => [item.landmark.id, item.severity])),
    [atRiskLandmarks],
  );

  const handleFitBounds = useCallback(() => {
    mapRef.current?.fitBounds(village.bounds, {
      padding: { top: 56, right: 56, bottom: 72, left: 56 },
      duration: 500,
    });
  }, [village.bounds]);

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
      setMapError("WebGL map could not be initialized in this browser.");
      return;
    }

    mapRef.current = map;

    map.on("load", () => {
      map.addSource("graticule", {
        type: "geojson",
        data: buildGraticuleGeoJson(village.bounds),
      });
      map.addLayer({
        id: "graticule-lines",
        type: "line",
        source: "graticule",
        paint: { "line-color": "#1a2d4f", "line-width": 1, "line-opacity": 0.45 },
      });

      map.addSource("village-zone", {
        type: "geojson",
        data: {
          type: "FeatureCollection",
          features: [
            {
              type: "Feature",
              properties: {},
              geometry: { type: "Polygon", coordinates: [village.footprint] },
            },
          ],
        },
      });
      map.addLayer({
        id: "village-zone-fill",
        type: "fill",
        source: "village-zone",
        paint: { "fill-color": "#0f3d32", "fill-opacity": 0.28 },
      });
      map.addLayer({
        id: "village-zone-outline",
        type: "line",
        source: "village-zone",
        paint: {
          "line-color": "#10b981",
          "line-width": 1.2,
          "line-opacity": 0.4,
          "line-dasharray": [4, 3],
        },
      });

      map.addSource("sim-roads", {
        type: "geojson",
        data: buildSimulatedRoadsGeoJson(results),
      });

      // Soft flood-risk halo for high/severe simulated waterlogging risk
      map.addLayer({
        id: "sim-flood-halo",
        type: "line",
        source: "sim-roads",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": "#ef4444",
          "line-width": 16,
          "line-opacity": 0.22,
        },
        filter: ["==", ["get", "isHighRisk"], true],
      });

      // Selected segment outer casing
      map.addLayer({
        id: "sim-selected-casing",
        type: "line",
        source: "sim-roads",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": "#ffffff",
          "line-width": 10,
          "line-opacity": 0.85,
        },
        filter: ["==", ["get", "id"], selectedRoadId ?? ""],
      });

      // Primary road line colored by simulated status
      map.addLayer({
        id: "sim-roads-line",
        type: "line",
        source: "sim-roads",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": ["get", "color"],
          "line-width": 4.4,
          "line-opacity": 0.96,
        },
      });

      // Dashed overlay marking roads worsened by simulated rainfall
      map.addLayer({
        id: "sim-worsened-dash",
        type: "line",
        source: "sim-roads",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": "#0b1426",
          "line-width": 2,
          "line-dasharray": [2, 2],
          "line-opacity": 0.85,
        },
        filter: ["==", ["get", "worsened"], true],
      });

      // Generous click target
      map.addLayer({
        id: "sim-roads-hit",
        type: "line",
        source: "sim-roads",
        paint: { "line-color": "#000000", "line-width": 20, "line-opacity": 0.01 },
      });

      map.on("mouseenter", "sim-roads-hit", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "sim-roads-hit", () => {
        map.getCanvas().style.cursor = "";
      });
      map.on("click", "sim-roads-hit", (event: MapLayerMouseEvent) => {
        const id = event.features?.[0]?.properties?.id;
        if (typeof id === "string") onSelectRoadRef.current(id);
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
        ? new ResizeObserver(() => map.resize())
        : null;
    resizeObserver?.observe(container);

    return () => {
      resizeObserver?.disconnect();
      markersRef.current.forEach((m) => m.remove());
      markersRef.current = [];
      map.remove();
      mapRef.current = null;
      setMapReady(false);
    };
    // Mount once per container
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;

    (map.getSource("graticule") as GeoJSONSource | undefined)?.setData(
      buildGraticuleGeoJson(village.bounds),
    );
    (map.getSource("village-zone") as GeoJSONSource | undefined)?.setData({
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: {},
          geometry: { type: "Polygon", coordinates: [village.footprint] },
        },
      ],
    });
    (map.getSource("sim-roads") as GeoJSONSource | undefined)?.setData(
      buildSimulatedRoadsGeoJson(results),
    );

    markersRef.current.forEach((m) => m.remove());
    markersRef.current = village.landmarks.map((lm) => {
      const risk = riskByLandmarkId.get(lm.id);
      const showLabel = lm.kind !== "hub" || Boolean(risk);
      const el = document.createElement("div");
      el.title = lm.name;
      el.className = "select-none flex items-center gap-1.5";

      const dot = document.createElement("span");
      dot.style.width = risk ? "9px" : "7px";
      dot.style.height = risk ? "9px" : "7px";
      dot.style.borderRadius = "9999px";
      dot.style.backgroundColor =
        risk === "critical"
          ? "#ef4444"
          : risk === "warning"
            ? "#e9a23b"
            : "#34d399";
      dot.style.boxShadow = "0 0 0 2px rgba(11,20,38,0.9)";
      el.appendChild(dot);

      if (showLabel) {
        const label = document.createElement("span");
        label.textContent = lm.name;
        label.style.fontFamily = "var(--gr-font-body)";
        label.style.fontSize = "10px";
        label.style.fontWeight = risk ? "700" : "500";
        label.style.color = risk === "critical" ? "#fecaca" : "#f8fafc";
        label.style.backgroundColor = "rgba(11,20,38,0.86)";
        label.style.border =
          risk === "critical"
            ? "1px solid rgba(239,68,68,0.55)"
            : "1px solid rgba(255,255,255,0.14)";
        label.style.borderRadius = "4px";
        label.style.padding = "1px 5px";
        label.style.whiteSpace = "nowrap";
        label.style.pointerEvents = "none";
        el.appendChild(label);
      }

      return new Marker({ element: el, anchor: showLabel ? "left" : "center", offset: showLabel ? [4, 0] : [0, 0] })
        .setLngLat(lm.coordinates)
        .addTo(map);
    });
  }, [mapReady, village, results, riskByLandmarkId]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    map.fitBounds(village.bounds, {
      padding: { top: 64, right: 92, bottom: 76, left: 48 },
      duration: 500,
    });
  }, [village.id, village.bounds, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || !map.getLayer("sim-selected-casing")) return;
    map.setFilter("sim-selected-casing", ["==", ["get", "id"], selectedRoadId ?? ""]);
  }, [selectedRoadId, mapReady]);

  return (
    <div className="relative h-[440px] w-full overflow-hidden rounded-xl border border-[var(--gr-navy-700)] bg-[var(--gr-navy-900)] shadow-[var(--gr-shadow-sm)] sm:h-[520px] lg:h-[580px]">
      <div className="pointer-events-none absolute top-3 right-3 left-3 z-10 flex items-start justify-between gap-2">
        <div className="pointer-events-auto inline-flex items-center gap-2 rounded-lg border border-white/12 bg-[var(--gr-navy-950)]/90 px-3 py-1.5 text-xs text-slate-200 shadow-sm">
          <CloudRain className="h-3.5 w-3.5 text-[var(--gr-emerald-400)]" />
          <span className="font-semibold text-white">{village.name}</span>
          <span className="font-mono text-[11px] text-emerald-300">
            {rainfallMmHr} mm/hr
          </span>
        </div>

        <div
          role="group"
          aria-label="Simulation map controls"
          className="pointer-events-auto flex flex-col overflow-hidden rounded-lg border border-white/12 bg-[var(--gr-navy-950)]/90 shadow-sm"
        >
          <button
            type="button"
            onClick={() => mapRef.current?.zoomIn({ duration: 250 })}
            aria-label="Zoom in"
            className="flex h-8 w-8 items-center justify-center border-b border-white/10 text-slate-200 hover:bg-white/10 hover:text-white cursor-pointer"
          >
            <Plus className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => mapRef.current?.zoomOut({ duration: 250 })}
            aria-label="Zoom out"
            className="flex h-8 w-8 items-center justify-center border-b border-white/10 text-slate-200 hover:bg-white/10 hover:text-white cursor-pointer"
          >
            <Minus className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={handleFitBounds}
            aria-label="Reset map view"
            className="flex h-8 w-8 items-center justify-center text-slate-200 hover:bg-white/10 hover:text-[var(--gr-emerald-400)] cursor-pointer"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {mapError ? (
        <div className="flex h-full flex-col items-center justify-center px-6 text-center">
          <AlertTriangle className="mb-3 h-7 w-7 text-amber-400" />
          <p className="font-display text-base font-semibold text-white">Map Unavailable</p>
          <p className="mt-1 max-w-sm text-xs text-slate-300">{mapError}</p>
        </div>
      ) : (
        <div ref={containerRef} className="absolute inset-0 h-full w-full" />
      )}

      {/* Legend */}
      <div className="pointer-events-none absolute right-3 bottom-3 left-3 z-10 flex flex-wrap items-center gap-2">
        <div className="pointer-events-auto flex flex-wrap items-center gap-x-3.5 gap-y-1.5 rounded-lg border border-white/12 bg-[var(--gr-navy-950)]/90 px-3 py-2 text-[11px] text-slate-200">
          {(["accessible", "partial", "inaccessible"] as const).map((key) => (
            <span key={key} className="inline-flex items-center gap-1.5">
              <span
                className="h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: ACCESSIBILITY_META[key].color }}
              />
              {ACCESSIBILITY_META[key].shortLabel}
            </span>
          ))}
          <span className="inline-flex items-center gap-1.5 border-l border-white/15 pl-3 text-slate-300">
            <span className="h-2.5 w-2.5 rounded-full border border-red-400 bg-red-500/35" />
            Flood-Risk Halo
          </span>
        </div>
      </div>
    </div>
  );
}
