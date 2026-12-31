"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import type { GeoJSONSource, Map as MapLibreMap } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import {
  AlertTriangle,
  CheckCircle2,
  CloudRain,
  Compass,
  Loader2,
  MapPin,
  Play,
  Search,
  ShieldAlert,
  Thermometer,
  TrendingDown,
} from "lucide-react";
import { API_CONFIG } from "@/services/api-client";

interface PlaceResult {
  display_name: string;
  lat: number;
  lon: number;
}

const RAIN_PRESETS = [
  { label: "Dry", value: 0 },
  { label: "Light", value: 25 },
  { label: "Moderate", value: 50 },
  { label: "Heavy", value: 75 },
  { label: "Extreme", value: 100 },
] as const;

const OSM_DARK_STYLE: maplibregl.StyleSpecification = {
  version: 8,
  sources: {
    "osm-tiles": {
      type: "raster",
      tiles: [
        "https://a.tile.openstreetmap.org/{z}/{x}/{y}.png",
        "https://b.tile.openstreetmap.org/{z}/{x}/{y}.png",
        "https://c.tile.openstreetmap.org/{z}/{x}/{y}.png",
      ],
      tileSize: 256,
      attribution: "© OpenStreetMap contributors",
    },
  },
  layers: [
    {
      id: "osm-raster-layer",
      type: "raster",
      source: "osm-tiles",
      paint: {
        "raster-saturation": -0.65,
        "raster-brightness-max": 0.44,
        "raster-contrast": 0.16,
      },
    },
  ],
};

const QUICK_AREAS: PlaceResult[] = [
  { display_name: "Anandapur, Odisha, India", lat: 20.2938, lon: 85.8259 },
  { display_name: "Sindri, Dhanbad, Jharkhand, India", lat: 23.6552, lon: 86.4737 },
  { display_name: "Guwahati, Assam, India", lat: 26.1445, lon: 91.7362 },
  { display_name: "Patna, Bihar, India", lat: 25.5941, lon: 85.1376 },
  { display_name: "Kochi, Kerala, India", lat: 9.9312, lon: 76.2673 },
];

function buildScenarioGeoJSON(
  area: PlaceResult,
  rainLevel: number,
  bridgeClosure: boolean,
): {
  corridors: GeoJSON.FeatureCollection;
  floodZones: GeoJSON.FeatureCollection;
} {
  const { lat, lon } = area;
  const corridors: GeoJSON.Feature[] = [
    {
      type: "Feature",
      properties: { id: "C-01", name: "Main Approach Spine", state: rainLevel >= 85 ? "restricted" : "accessible" },
      geometry: {
        type: "LineString",
        coordinates: [
          [lon - 0.014, lat - 0.002],
          [lon - 0.006, lat + 0.001],
          [lon + 0.002, lat + 0.002],
          [lon + 0.012, lat + 0.004],
        ],
      },
    },
    {
      type: "Feature",
      properties: {
        id: "C-02",
        name: "Low-Lying Pond-Side Link",
        state: rainLevel >= 50 ? "blocked" : rainLevel >= 25 ? "restricted" : "accessible",
      },
      geometry: {
        type: "LineString",
        coordinates: [
          [lon - 0.008, lat - 0.009],
          [lon - 0.003, lat - 0.004],
          [lon + 0.001, lat - 0.001],
          [lon + 0.006, lat + 0.003],
        ],
      },
    },
    {
      type: "Feature",
      properties: {
        id: "C-03",
        name: "Canal Bridge Corridor",
        state: bridgeClosure || rainLevel >= 70 ? "blocked" : rainLevel >= 40 ? "restricted" : "accessible",
      },
      geometry: {
        type: "LineString",
        coordinates: [
          [lon - 0.002, lat + 0.009],
          [lon + 0.003, lat + 0.003],
          [lon + 0.009, lat - 0.002],
          [lon + 0.015, lat - 0.006],
        ],
      },
    },
    {
      type: "Feature",
      properties: {
        id: "C-04",
        name: "East Unpaved Market Lane",
        state: rainLevel >= 60 ? "blocked" : rainLevel >= 30 ? "restricted" : "accessible",
      },
      geometry: {
        type: "LineString",
        coordinates: [
          [lon - 0.011, lat + 0.006],
          [lon - 0.005, lat + 0.005],
          [lon + 0.002, lat + 0.007],
          [lon + 0.01, lat + 0.009],
        ],
      },
    },
  ];

  const floodZones: GeoJSON.Feature[] = [];
  const scale = Math.max(0.001, (rainLevel / 100) * 0.0048);

  if (rainLevel >= 20) {
    floodZones.push({
      type: "Feature",
      properties: { severity: rainLevel >= 60 ? "high" : "moderate", name: "Pond-Side Flood Zone" },
      geometry: {
        type: "Polygon",
        coordinates: [[
          [lon - 0.005 - scale, lat - 0.005],
          [lon - 0.001, lat - 0.003 - scale],
          [lon + 0.002 + scale * 0.6, lat - 0.004],
          [lon - 0.001, lat - 0.001 + scale * 0.5],
          [lon - 0.005 - scale, lat - 0.005],
        ]],
      },
    });
  }

  if (bridgeClosure || rainLevel >= 50) {
    const bs = bridgeClosure ? 0.0038 : scale * 0.85;
    floodZones.push({
      type: "Feature",
      properties: { severity: "high", name: "Canal Bridge Inundation Zone" },
      geometry: {
        type: "Polygon",
        coordinates: [[
          [lon + 0.005 - bs, lat - 0.002],
          [lon + 0.008, lat - 0.005 - bs * 0.5],
          [lon + 0.012 + bs * 0.6, lat - 0.003],
          [lon + 0.009, lat + 0.001 + bs * 0.4],
          [lon + 0.005 - bs, lat - 0.002],
        ]],
      },
    });
  }

  return {
    corridors: { type: "FeatureCollection", features: corridors },
    floodZones: { type: "FeatureCollection", features: floodZones },
  };
}

export default function MonsoonSimulatorPage() {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<MapLibreMap | null>(null);

  const [mapReady, setMapReady] = useState(false);
  const [query, setQuery] = useState("");
  const [searchResults, setSearchResults] = useState<PlaceResult[]>([]);
  const [searching, setSearching] = useState(false);

  const [area, setArea] = useState<PlaceResult>(QUICK_AREAS[0]);
  const [rainLevel, setRainLevel] = useState(65);
  const [bridgeClosure, setBridgeClosure] = useState(false);
  const [viewMode, setViewMode] = useState<"simulated" | "baseline">("simulated");
  const [runCount, setRunCount] = useState(1);
  const [weather, setWeather] = useState<{ temp?: number; rain?: number } | null>(null);
  const [simLoading, setSimLoading] = useState(false);
  const [simError, setSimError] = useState<string | null>(null);
  const [backendSim, setBackendSim] = useState<{
    scenario_id: string;
    name: string;
    affected_segments: Array<{
      segment_id: string;
      closed: boolean;
      severity: string;
      reason: string;
    }>;
    restrictions: string[];
    explanation: string;
    route_comparison?: {
      baseline_reachable?: boolean;
      simulated_reachable?: boolean;
      baseline_distance_m?: number | null;
      simulated_distance_m?: number | null;
      distance_delta_m?: number | null;
      detour_required?: boolean;
      summary?: string;
    };
    disclaimer?: string;
  } | null>(null);

  const baseUrl = API_CONFIG.baseURL.replace(/\/$/, "");

  const isCanonicalVillage = area.display_name.toLowerCase().includes("anandapur");

  const runSimulation = useCallback(async () => {
    setViewMode("simulated");
    setRunCount((c) => c + 1);
    setSimError(null);

    if (!isCanonicalVillage) {
      setBackendSim(null);
      return;
    }

    const scenarioId = bridgeClosure
      ? "SC-004"
      : rainLevel === 0
        ? "SC-001"
        : rainLevel >= 60
          ? "SC-002"
          : "SC-003";

    setSimLoading(true);
    try {
      const resp = await fetch(`${baseUrl}/simulations/monsoon`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          village_id: "V-001",
          scenario_id: scenarioId,
          vehicle: "ambulance",
        }),
      });
      if (!resp.ok) {
        throw new Error(`Simulation API returned HTTP ${resp.status}.`);
      }
      const json = await resp.json();
      setBackendSim(json.data);
    } catch (err) {
      setSimError(
        err instanceof Error ? err.message : "Failed to run backend monsoon simulation.",
      );
      setBackendSim(null);
    } finally {
      setSimLoading(false);
    }
  }, [baseUrl, bridgeClosure, isCanonicalVillage, rainLevel]);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    maplibregl.setWorkerUrl("/maplibre-gl-worker.mjs");
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: OSM_DARK_STYLE,
      center: [area.lon, area.lat],
      zoom: 13.7,
      attributionControl: { compact: true },
    });
    map.addControl(new maplibregl.NavigationControl(), "bottom-right");
    map.on("load", () => {
      map.addSource("sim-flood-zones", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addLayer({
        id: "sim-flood-fill",
        type: "fill",
        source: "sim-flood-zones",
        paint: {
          "fill-color": [
            "match",
            ["get", "severity"],
            "high",
            "#ef4444",
            "#38bdf8",
          ],
          "fill-opacity": 0.34,
        },
      });
      map.addLayer({
        id: "sim-flood-outline",
        type: "line",
        source: "sim-flood-zones",
        paint: {
          "line-color": [
            "match",
            ["get", "severity"],
            "high",
            "#fca5a5",
            "#7dd3fc",
          ],
          "line-width": 2,
          "line-dasharray": [2, 2],
        },
      });

      map.addSource("sim-corridors", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addLayer({
        id: "sim-corridors-glow",
        type: "line",
        source: "sim-corridors",
        paint: {
          "line-color": [
            "match",
            ["get", "state"],
            "blocked",
            "#ef4444",
            "restricted",
            "#f59e0b",
            "#10b981",
          ],
          "line-width": 11,
          "line-opacity": 0.25,
          "line-blur": 4,
        },
      });
      map.addLayer({
        id: "sim-corridors-line",
        type: "line",
        source: "sim-corridors",
        paint: {
          "line-color": [
            "match",
            ["get", "state"],
            "blocked",
            "#f87171",
            "restricted",
            "#fbbf24",
            "#34d399",
          ],
          "line-width": 4.2,
          "line-opacity": 0.96,
        },
      });

      setMapReady(true);
    });
    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
      setMapReady(false);
    };
  }, [area.lat, area.lon]);

  // Update GeoJSON flood polygons & corridors whenever scenario or Baseline/Simulated toggle changes
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const effectiveRain = viewMode === "baseline" ? 0 : rainLevel;
    const effectiveBridge = viewMode === "baseline" ? false : bridgeClosure;
    const { corridors, floodZones } = buildScenarioGeoJSON(area, effectiveRain, effectiveBridge);

    (map.getSource("sim-corridors") as GeoJSONSource | undefined)?.setData(corridors);
    (map.getSource("sim-flood-zones") as GeoJSONSource | undefined)?.setData(floodZones);
  }, [area, rainLevel, bridgeClosure, viewMode, mapReady, runCount]);

  const simMetrics = useMemo(() => {
    const total = 40;
    const bridgeImpact = bridgeClosure ? 6 : 0;
    const blocked = Math.min(total - 4, Math.round((rainLevel / 100) * 18) + bridgeImpact);
    const restricted = Math.min(total - blocked, Math.round((rainLevel / 100) * 12));
    const passable = Math.max(0, total - blocked - restricted);
    const passablePct = Math.round((passable / total) * 100);
    const restrictedPct = Math.round((restricted / total) * 100);
    const blockedPct = Math.max(0, 100 - passablePct - restrictedPct);

    const affectedSegments = [
      { id: "C-02", name: "Low-Lying Pond-Side Link", status: rainLevel >= 50 ? "Blocked" : rainLevel >= 25 ? "Restricted" : "Open" },
      { id: "C-03", name: "Canal Bridge Corridor", status: bridgeClosure || rainLevel >= 70 ? "Blocked" : rainLevel >= 40 ? "Restricted" : "Open" },
      { id: "C-04", name: "East Unpaved Market Lane", status: rainLevel >= 60 ? "Blocked" : rainLevel >= 30 ? "Restricted" : "Open" },
      { id: "C-01", name: "Main Approach Spine", status: rainLevel >= 85 ? "Restricted" : "Open" },
    ];

    const facilities = [
      { name: "Primary Health Centre", ok: rainLevel < 85 },
      { name: "Government School", ok: rainLevel < 70 },
      { name: "Community Market", ok: rainLevel < 60 },
      { name: "Canal-Side Health Post", ok: !(bridgeClosure || rainLevel >= 65) },
      { name: "Emergency Assembly Shelter", ok: rainLevel < 90 },
    ];

    return {
      total,
      passable,
      restricted,
      blocked,
      passablePct,
      restrictedPct,
      blockedPct,
      deltaPct: passablePct - 100,
      affectedSegments,
      facilities,
      disconnectedCount: facilities.filter((f) => !f.ok).length,
      scenarioLabel:
        rainLevel >= 80
          ? "Extreme rainfall scenario"
          : rainLevel >= 60
            ? "Heavy rainfall scenario"
            : rainLevel >= 35
              ? "Moderate rainfall scenario"
              : rainLevel > 0
                ? "Light rainfall scenario"
                : "Normal dry conditions",
    };
  }, [rainLevel, bridgeClosure]);

  const selectArea = useCallback(async (place: PlaceResult) => {
    setArea(place);
    setSearchResults([]);
    mapRef.current?.flyTo({ center: [place.lon, place.lat], zoom: 13.7, duration: 900 });
    try {
      const r = await fetch(
        `https://api.open-meteo.com/v1/forecast?latitude=${place.lat}&longitude=${place.lon}&current=temperature_2m,precipitation`,
      );
      if (r.ok) {
        const d = await r.json();
        setWeather({ temp: d.current?.temperature_2m, rain: d.current?.precipitation ?? 0 });
      }
    } catch {
      setWeather(null);
    }
  }, []);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (query.trim().length < 2) return;
    setSearching(true);
    try {
      const resp = await fetch(`${baseUrl}/live-map/search?q=${encodeURIComponent(query.trim())}`);
      if (resp.ok) {
        const json = await resp.json();
        setSearchResults(json.data ?? []);
      }
    } finally {
      setSearching(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-sky-700">
            Scenario Analysis Laboratory · Pan-India
          </p>
          <h1 className="font-display text-2xl font-extrabold tracking-tight text-slate-900">
            Monsoon Reachability Simulator
          </h1>
        </div>
        <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 shadow-xs">
          <button
            type="button"
            onClick={() => setViewMode("baseline")}
            className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
              viewMode === "baseline" ? "bg-emerald-600 text-white" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Baseline
          </button>
          <button
            type="button"
            onClick={() => setViewMode("simulated")}
            className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
              viewMode === "simulated" ? "bg-amber-600 text-white" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Simulated
          </button>
        </div>
      </div>

      {/* Main Simulator Layout */}
      <div className="grid overflow-hidden rounded-2xl border border-slate-800 bg-[#08131d] text-slate-100 shadow-2xl lg:grid-cols-12">
        {/* Scenario Configuration Panel */}
        <aside className="flex flex-col gap-4 border-b border-slate-800 bg-[#0b1824] p-4 lg:col-span-3 lg:border-r lg:border-b-0">
          <form onSubmit={handleSearch} className="space-y-2">
            <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Village / Area Selection
            </label>
            <div className="flex gap-1.5">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute top-2.5 left-2.5 h-3.5 w-3.5 text-slate-400" />
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search any area…"
                  className="h-9 w-full rounded-lg border border-slate-700 bg-slate-900/80 pr-2 pl-8 text-xs text-white placeholder:text-slate-500 focus:border-sky-400 focus:outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={searching}
                className="h-9 rounded-lg bg-sky-600 px-3 text-xs font-semibold text-white hover:bg-sky-500 cursor-pointer"
              >
                {searching ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : "Go"}
              </button>
            </div>
            {searchResults.length > 0 ? (
              <div className="max-h-32 space-y-1 overflow-y-auto rounded-lg border border-slate-700 bg-slate-900 p-1">
                {searchResults.map((r) => (
                  <button
                    key={`${r.lat}-${r.lon}`}
                    type="button"
                    onClick={() => void selectArea(r)}
                    className="block w-full truncate rounded px-2 py-1 text-left text-[11px] text-slate-200 hover:bg-sky-600/25 cursor-pointer"
                  >
                    {r.display_name}
                  </button>
                ))}
              </div>
            ) : null}
            <div className="flex flex-wrap gap-1 pt-1">
              {QUICK_AREAS.map((p) => (
                <button
                  key={p.display_name}
                  type="button"
                  onClick={() => void selectArea(p)}
                  className={`rounded-md border px-2 py-1 text-[10px] font-medium cursor-pointer ${
                    area.display_name === p.display_name
                      ? "border-sky-400 bg-sky-500/20 text-sky-200"
                      : "border-slate-700 bg-slate-900/80 text-slate-300 hover:border-sky-500"
                  }`}
                >
                  {p.display_name.split(",")[0]}
                </button>
              ))}
            </div>
          </form>

          <div className="space-y-2 rounded-xl border border-slate-700/80 bg-slate-900/60 p-3">
            <div className="flex items-center justify-between text-xs">
              <span className="inline-flex items-center gap-1.5 font-semibold text-sky-300">
                <CloudRain className="h-3.5 w-3.5" /> Rainfall Intensity
              </span>
              <span className="font-mono font-bold text-white">{rainLevel}%</span>
            </div>
            <input
              type="range"
              min={0}
              max={100}
              step={5}
              value={rainLevel}
              onChange={(e) => setRainLevel(Number(e.target.value))}
              className="w-full accent-sky-400 cursor-pointer"
            />
            <div className="flex flex-wrap gap-1">
              {RAIN_PRESETS.map((p) => (
                <button
                  key={p.label}
                  type="button"
                  onClick={() => setRainLevel(p.value)}
                  className={`rounded px-2 py-0.5 text-[10px] font-semibold cursor-pointer ${
                    rainLevel === p.value
                      ? "bg-sky-500 text-slate-950"
                      : "bg-slate-800 text-slate-300 hover:bg-slate-700"
                  }`}
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>

          <label className="flex items-center justify-between rounded-xl border border-slate-700/80 bg-slate-900/60 p-3 text-xs cursor-pointer">
            <span className="flex items-center gap-2 font-medium text-slate-200">
              <AlertTriangle className="h-4 w-4 text-rose-400" />
              Simulate Bridge Closure
            </span>
            <input
              type="checkbox"
              checked={bridgeClosure}
              onChange={(e) => setBridgeClosure(e.target.checked)}
              className="accent-rose-500"
            />
          </label>

          <button
            type="button"
            disabled={simLoading}
            onClick={() => void runSimulation()}
            className="flex h-10 w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-sky-500 to-amber-400 text-xs font-bold text-slate-950 shadow-sm hover:from-sky-400 hover:to-amber-300 disabled:opacity-60 cursor-pointer"
          >
            {simLoading ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                Running Backend Graph…
              </>
            ) : (
              <>
                <Play className="h-3.5 w-3.5 fill-current" />
                Run Simulation
              </>
            )}
          </button>
          {simError ? (
            <p className="rounded-lg border border-rose-500/40 bg-rose-500/15 px-2.5 py-1.5 text-[10px] text-rose-200">
              {simError}
            </p>
          ) : null}

          {weather ? (
            <div className="rounded-xl border border-slate-700/70 bg-slate-900/50 p-3 text-[11px] text-slate-300 space-y-1">
              <p className="font-semibold text-slate-200">Live Open-Meteo Baseline</p>
              <div className="flex justify-between">
                <span className="inline-flex items-center gap-1"><Thermometer className="h-3 w-3" /> Temp</span>
                <span className="font-mono">{weather.temp}°C</span>
              </div>
              <div className="flex justify-between">
                <span className="inline-flex items-center gap-1"><CloudRain className="h-3 w-3" /> Rain</span>
                <span className="font-mono">{weather.rain} mm</span>
              </div>
            </div>
          ) : null}
        </aside>

        {/* Large Simulation Map with Flood Polygons & Corridor Overlays */}
        <div className="relative min-h-[360px] sm:min-h-[480px] lg:col-span-9 lg:min-h-[560px]">
          <div ref={containerRef} className="h-full min-h-[360px] w-full sm:min-h-[480px] lg:min-h-[560px]" />
          {!mapReady ? (
            <div className="absolute inset-0 z-20 flex flex-col items-center justify-center gap-3 bg-[#08131d]/95">
              <Loader2 className="h-9 w-9 animate-spin text-sky-400" />
              <p className="text-sm font-semibold text-white">Loading Simulation Map…</p>
            </div>
          ) : null}

          <div className="pointer-events-none absolute top-3 left-3 flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-700 bg-[#08131d]/90 px-3 py-1.5 text-[11px] text-slate-100 backdrop-blur-md">
              <MapPin className="h-3.5 w-3.5 text-emerald-400" />
              {area.display_name.split(",").slice(0, 2).join(",")}
            </span>
            <span
              className={`rounded-full px-3 py-1.5 text-[11px] font-bold backdrop-blur-md ${
                viewMode === "baseline"
                  ? "border border-emerald-400/40 bg-emerald-950/90 text-emerald-300"
                  : "border border-amber-400/40 bg-amber-950/90 text-amber-200"
              }`}
            >
              {viewMode === "baseline" ? "Baseline · Normal conditions" : `Simulated · ${simMetrics.scenarioLabel}`}
            </span>
          </div>

          <div className="pointer-events-none absolute bottom-10 left-3 flex flex-wrap items-center gap-3 rounded-xl border border-slate-700 bg-[#08131d]/90 px-3 py-2 text-[10px] text-slate-200 backdrop-blur-md">
            <span className="inline-flex items-center gap-1.5"><span className="h-2 w-4 rounded-full bg-emerald-400" /> Accessible</span>
            <span className="inline-flex items-center gap-1.5"><span className="h-2 w-4 rounded-full bg-amber-400" /> Restricted</span>
            <span className="inline-flex items-center gap-1.5"><span className="h-2 w-4 rounded-full bg-rose-400" /> Blocked</span>
            <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-rose-500/50 ring-1 ring-rose-300" /> Flood Zone</span>
          </div>
        </div>
      </div>

      {/* Baseline vs Simulated Comparison Cards (matching reference idea) */}
      <div className="grid gap-4 md:grid-cols-2">
        <div
          className={`rounded-2xl border p-5 transition cursor-pointer ${
            viewMode === "baseline"
              ? "border-emerald-500 bg-emerald-50/70 shadow-sm"
              : "border-slate-200 bg-white hover:border-emerald-300"
          }`}
          onClick={() => setViewMode("baseline")}
        >
          <span className="inline-flex rounded-full bg-emerald-600/15 px-3 py-0.5 text-[11px] font-bold text-emerald-800">
            Normal conditions
          </span>
          <h3 className="mt-2 font-display text-lg font-extrabold text-slate-900">Baseline</h3>
          <p className="mt-1 text-xs text-slate-600">
            Existing mapped road network and available baseline evidence — <strong>100% passable</strong> reference.
          </p>
        </div>

        <div
          className={`rounded-2xl border p-5 transition cursor-pointer ${
            viewMode === "simulated"
              ? "border-amber-500 bg-amber-50/70 shadow-sm"
              : "border-slate-200 bg-white hover:border-amber-300"
          }`}
          onClick={() => setViewMode("simulated")}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex rounded-full bg-amber-600/15 px-3 py-0.5 text-[11px] font-bold text-amber-900">
              {backendSim && isCanonicalVillage
                ? `Backend Graph API · ${backendSim.scenario_id} (${backendSim.name})`
                : `${simMetrics.scenarioLabel} · Illustrative Preview`}
            </span>
            <span className="inline-flex items-center gap-1 font-mono text-xs font-bold text-rose-700">
              <TrendingDown className="h-3.5 w-3.5" />{" "}
              {backendSim && isCanonicalVillage
                ? `${backendSim.affected_segments.length} affected`
                : `${simMetrics.deltaPct}% accessibility`}
            </span>
          </div>
          <h3 className="mt-2 font-display text-lg font-extrabold text-slate-900">Simulated</h3>
          {backendSim && isCanonicalVillage ? (
            <p className="mt-1 text-xs text-slate-600">
              <strong>
                {backendSim.affected_segments.filter((s) => s.closed).length} closed
              </strong>{" "}
              ·{" "}
              {backendSim.affected_segments.filter((s) => !s.closed).length} degraded/caution ·{" "}
              <strong>
                Ambulance:{" "}
                {backendSim.route_comparison?.simulated_reachable === false
                  ? "Disconnected"
                  : backendSim.route_comparison?.detour_required
                    ? `Detour (+${Math.round(backendSim.route_comparison?.distance_delta_m ?? 0)} m)`
                    : "Reachable"}
              </strong>
            </p>
          ) : (
            <p className="mt-1 text-xs text-slate-600">
              <strong>{simMetrics.passablePct}% open</strong> · {simMetrics.restrictedPct}% restricted ·{" "}
              <strong>{simMetrics.blockedPct}% blocked</strong> across {simMetrics.total} modeled segments.
            </p>
          )}
        </div>
      </div>

      {/* Results Dashboard: Affected Segments, Facilities, Bottlenecks */}
      <div className="grid gap-4 md:grid-cols-3">
        <div className="overflow-hidden rounded-xl border border-[var(--gr-border)] bg-white shadow-[var(--gr-shadow-xs)]">
          <div className="flex items-center gap-2 border-b border-[var(--gr-border)]/70 px-4 py-3">
            <span className="flex h-6 w-6 items-center justify-center rounded-md bg-sky-50 text-sky-600">
              <Compass className="h-3.5 w-3.5" />
            </span>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-navy-900)]">
              Affected Road Segments
            </p>
          </div>
          <ul className="divide-y divide-[var(--gr-border)]/60 text-xs">
            {backendSim && isCanonicalVillage
              ? backendSim.affected_segments.slice(0, 6).map((seg) => (
                  <li key={seg.segment_id} className="flex items-center justify-between gap-2 px-4 py-2.5 transition-colors hover:bg-[var(--gr-bg)]/60">
                    <span className="truncate font-medium text-[var(--gr-navy-900)]">
                      {seg.segment_id} · {seg.reason.replace("Simulated temporary state: ", "")}
                    </span>
                    <span
                      className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                        seg.closed
                          ? "border-rose-200 bg-rose-50 text-rose-700"
                          : seg.severity === "high" || seg.severity === "moderate"
                            ? "border-amber-200 bg-amber-50 text-amber-800"
                            : "border-slate-200 bg-slate-50 text-slate-700"
                      }`}
                    >
                      {seg.closed ? "Closed" : seg.severity}
                    </span>
                  </li>
                ))
              : simMetrics.affectedSegments.map((seg) => (
                  <li key={seg.id} className="flex items-center justify-between gap-2 px-4 py-2.5 transition-colors hover:bg-[var(--gr-bg)]/60">
                    <span className="truncate font-medium text-[var(--gr-navy-900)]">{seg.name}</span>
                    <span
                      className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                        seg.status === "Blocked"
                          ? "border-rose-200 bg-rose-50 text-rose-700"
                          : seg.status === "Restricted"
                            ? "border-amber-200 bg-amber-50 text-amber-800"
                            : "border-emerald-200 bg-emerald-50 text-emerald-700"
                      }`}
                    >
                      {seg.status}
                    </span>
                  </li>
                ))}
          </ul>
        </div>

        <div className="overflow-hidden rounded-xl border border-[var(--gr-border)] bg-white shadow-[var(--gr-shadow-xs)]">
          <div className="flex items-center justify-between gap-2 border-b border-[var(--gr-border)]/70 px-4 py-3">
            <div className="flex items-center gap-2">
              <span className="flex h-6 w-6 items-center justify-center rounded-md bg-emerald-50 text-emerald-600">
                <CheckCircle2 className="h-3.5 w-3.5" />
              </span>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-navy-900)]">
                Facilities
              </p>
            </div>
            <span className="rounded-full border border-rose-200 bg-rose-50 px-2 py-0.5 text-[10px] font-semibold text-rose-700">
              {simMetrics.disconnectedCount} at risk
            </span>
          </div>
          <ul className="divide-y divide-[var(--gr-border)]/60 text-xs">
            {simMetrics.facilities.map((f) => (
              <li key={f.name} className="flex items-center justify-between gap-2 px-4 py-2.5 transition-colors hover:bg-[var(--gr-bg)]/60">
                <span className="truncate font-medium text-[var(--gr-navy-900)]">{f.name}</span>
                <span
                  className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                    f.ok
                      ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                      : "border-rose-200 bg-rose-50 text-rose-700"
                  }`}
                >
                  {f.ok ? "Accessible" : "Disconnected"}
                </span>
              </li>
            ))}
          </ul>
        </div>

        <div className="overflow-hidden rounded-xl border border-[var(--gr-border)] bg-white shadow-[var(--gr-shadow-xs)]">
          <div className="flex items-center gap-2 border-b border-[var(--gr-border)]/70 px-4 py-3">
            <span className="flex h-6 w-6 items-center justify-center rounded-md bg-rose-50 text-rose-600">
              <ShieldAlert className="h-3.5 w-3.5" />
            </span>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-navy-900)]">
              Critical Bottlenecks
            </p>
          </div>
          <ul className="space-y-2 p-3.5 text-xs text-[var(--gr-text-secondary)]">
            {backendSim && isCanonicalVillage ? (
              <>
                <li className="rounded-lg border border-rose-200/80 border-l-[3px] border-l-rose-500 bg-rose-50/40 px-3 py-2 font-medium text-rose-900">
                  {backendSim.explanation}
                </li>
                {backendSim.restrictions.slice(0, 3).map((res) => (
                  <li key={res} className="rounded-lg border border-amber-200/80 border-l-[3px] border-l-amber-500 bg-amber-50/40 px-3 py-2 font-medium text-amber-900">
                    {res.replace("simulated_closure:", "Simulated closure on ")}
                  </li>
                ))}
                <li className="rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)]/60 px-3 py-2 text-[11px] text-[var(--gr-text-muted)]">
                  {backendSim.disclaimer ?? "Non-destructive simulation — live records are never overwritten."}
                </li>
              </>
            ) : (
              <>
                <li className="rounded-lg border border-rose-200/80 border-l-[3px] border-l-rose-500 bg-rose-50/40 px-3 py-2 font-medium text-rose-900">
                  Single-Span Culvert / Canal Bridge {bridgeClosure ? "(Simulated Closed)" : "(High Flood Risk)"}
                </li>
                <li className="rounded-lg border border-amber-200/80 border-l-[3px] border-l-amber-500 bg-amber-50/40 px-3 py-2 font-medium text-amber-900">
                  Low-Drainage Pond-Side Link (Waterlogs first at 25–50%)
                </li>
                <li className="rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)]/60 px-3 py-2 text-[11px] text-[var(--gr-text-muted)]">
                  Simulation is non-destructive — live verified records are never overwritten.
                </li>
              </>
            )}
          </ul>
        </div>
      </div>
    </div>
  );
}
