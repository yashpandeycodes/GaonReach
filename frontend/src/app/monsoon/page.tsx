"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import type { Map as MapLibreMap, Marker } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import {
  AlertTriangle,
  CloudRain,
  Compass,
  Loader2,
  MapPin,
  Search,
  ShieldAlert,
  Thermometer,
  TrendingDown,
} from "lucide-react";
import { API_CONFIG } from "@/services/api-client";
import { MonsoonSimulatorWorkspace } from "@/components/emergency/monsoon-simulator-workspace";

interface PlaceResult {
  display_name: string;
  lat: number;
  lon: number;
}

const INDIA_CENTER: [number, number] = [78.9629, 22.5937];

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
        "raster-saturation": -0.7,
        "raster-brightness-max": 0.42,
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

export default function MonsoonSimulatorPage() {
  const [tab, setTab] = useState<"lab" | "presets">("lab");
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const markersRef = useRef<Marker[]>([]);

  const [mapReady, setMapReady] = useState(false);
  const [query, setQuery] = useState("");
  const [searchResults, setSearchResults] = useState<PlaceResult[]>([]);
  const [searching, setSearching] = useState(false);
  const [area, setArea] = useState<PlaceResult>(QUICK_AREAS[0]);
  const [rainLevel, setRainLevel] = useState(60);
  const [bridgeClosure, setBridgeClosure] = useState(false);
  const [weather, setWeather] = useState<{ temp?: number; rain?: number } | null>(null);

  const baseUrl = API_CONFIG.baseURL.replace(/\/$/, "");

  useEffect(() => {
    if (tab !== "lab" || !containerRef.current || mapRef.current) return;
    maplibregl.setWorkerUrl("/maplibre-gl-worker.mjs");
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: OSM_DARK_STYLE,
      center: [area.lon, area.lat],
      zoom: 13.5,
      attributionControl: { compact: true },
    });
    map.addControl(new maplibregl.NavigationControl(), "bottom-right");
    map.on("load", () => setMapReady(true));
    mapRef.current = map;
    return () => {
      markersRef.current.forEach((m) => m.remove());
      map.remove();
      mapRef.current = null;
      setMapReady(false);
    };
  }, [tab, area.lat, area.lon]);

  // Deterministic scenario accessibility model (40 mapped segment baseline for selected area)
  const simMetrics = useMemo(() => {
    const total = 40;
    const bridgeImpact = bridgeClosure ? 6 : 0;
    const blocked = Math.min(total - 4, Math.round((rainLevel / 100) * 18) + bridgeImpact);
    const restricted = Math.min(total - blocked, Math.round((rainLevel / 100) * 12));
    const passable = Math.max(0, total - blocked - restricted);
    const passablePct = Math.round((passable / total) * 100);
    const restrictedPct = Math.round((restricted / total) * 100);
    const blockedPct = Math.max(0, 100 - passablePct - restrictedPct);

    const disconnected: string[] = [];
    if (rainLevel >= 50) disconnected.push("Low-Lying Riverbank Cluster");
    if (rainLevel >= 75) disconnected.push("East Agricultural Settlement");
    if (bridgeClosure) disconnected.push("Canal-Side Hamlet (Single Bridge)");
    if (rainLevel >= 90) disconnected.push("South Dead-End Approach");

    const bottlenecks: string[] = [];
    if (bridgeClosure || rainLevel >= 65) bottlenecks.push("Single-Span Culvert / Canal Bridge");
    if (rainLevel >= 35) bottlenecks.push("Low-Drainage Pond-Side Link");
    if (rainLevel >= 55) bottlenecks.push("Unpaved Market Approach Road");

    return {
      total,
      passable,
      restricted,
      blocked,
      passablePct,
      restrictedPct,
      blockedPct,
      deltaPct: passablePct - 100,
      disconnected,
      bottlenecks,
    };
  }, [rainLevel, bridgeClosure]);

  const selectArea = useCallback(async (place: PlaceResult) => {
    setArea(place);
    setSearchResults([]);
    mapRef.current?.flyTo({ center: [place.lon, place.lat], zoom: 13.5, duration: 900 });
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

  // Draw scenario impact zone markers on map
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || tab !== "lab") return;
    markersRef.current.forEach((m) => m.remove());
    markersRef.current = [];

    const zones = [
      { dlat: 0.004, dlon: -0.005, risk: rainLevel >= 40, label: "Waterlogging Zone" },
      { dlat: -0.003, dlon: 0.006, risk: bridgeClosure || rainLevel >= 70, label: "Bridge / Culvert Bottleneck" },
      { dlat: -0.006, dlon: -0.002, risk: rainLevel >= 55, label: "Muddy Low-Lying Lane" },
    ];
    for (const z of zones) {
      const color = z.risk ? "#ef4444" : "#10b981";
      const size = z.risk ? 22 : 14;
      const el = document.createElement("div");
      el.title = `${z.label} (${z.risk ? "Simulated Impact" : "Clear"})`;
      el.style.cssText = `width:${size}px;height:${size}px;border-radius:9999px;background:${color}bb;border:2px solid #fff;box-shadow:0 0 18px ${color};`;
      markersRef.current.push(
        new maplibregl.Marker({ element: el })
          .setLngLat([area.lon + z.dlon, area.lat + z.dlat])
          .addTo(map),
      );
    }
  }, [area, rainLevel, bridgeClosure, mapReady, tab]);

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
            Scenario Analysis Laboratory · Not Navigation
          </p>
          <h1 className="font-display text-2xl font-extrabold tracking-tight text-slate-900">
            Monsoon Reachability Simulator
          </h1>
        </div>
        <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 shadow-xs">
          <button
            type="button"
            onClick={() => setTab("lab")}
            className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
              tab === "lab" ? "bg-sky-700 text-white" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Pan-India Scenario Lab
          </button>
          <button
            type="button"
            onClick={() => setTab("presets")}
            className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
              tab === "presets" ? "bg-sky-700 text-white" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Saved V-001 Presets
          </button>
        </div>
      </div>

      {tab === "presets" ? (
        <MonsoonSimulatorWorkspace />
      ) : (
        <div className="grid overflow-hidden rounded-2xl border border-slate-800 bg-[#08131d] text-slate-100 shadow-2xl lg:grid-cols-12">
          {/* Left Scenario Controls */}
          <aside className="flex flex-col gap-4 border-b border-slate-800 bg-[#0b1824] p-4 lg:col-span-3 lg:border-r lg:border-b-0">
            <form onSubmit={handleSearch} className="space-y-2">
              <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Target Village / Area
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

            {/* Rainfall Intensity */}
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

            {/* Bridge Closure Toggle */}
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

          {/* Center Scenario Overlay Map */}
          <div className="relative min-h-[460px] lg:col-span-5 lg:min-h-[600px]">
            <div ref={containerRef} className="h-full min-h-[460px] w-full lg:min-h-[600px]" />
            {!mapReady ? (
              <div className="absolute inset-0 z-20 flex flex-col items-center justify-center gap-3 bg-[#08131d]/95">
                <Loader2 className="h-9 w-9 animate-spin text-sky-400" />
                <p className="text-sm font-semibold text-white">Loading Scenario Map…</p>
              </div>
            ) : null}
            <div className="pointer-events-none absolute top-3 left-3 flex items-center gap-1.5 rounded-full border border-sky-400/30 bg-[#08131d]/90 px-3 py-1.5 text-[11px] text-sky-200 backdrop-blur-md">
              <MapPin className="h-3.5 w-3.5 text-sky-400" />
              {area.display_name.split(",").slice(0, 2).join(",")} · Scenario {rainLevel}%
            </div>
          </div>

          {/* Right Impact Comparison & Bottleneck Lab */}
          <aside className="flex flex-col gap-3 border-t border-slate-800 bg-[#0b1824] p-4 lg:col-span-4 lg:border-t-0 lg:border-l">
            <div className="rounded-xl border border-slate-700/80 bg-slate-900/70 p-3.5 space-y-3">
              <div className="flex items-center justify-between">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Normal vs Simulated Accessibility
                </p>
                <span className="inline-flex items-center gap-1 rounded-full bg-rose-500/20 px-2 py-0.5 font-mono text-[10px] font-bold text-rose-300">
                  <TrendingDown className="h-3 w-3" /> {simMetrics.deltaPct}%
                </span>
              </div>

              <div className="space-y-1">
                <div className="flex justify-between text-[11px]">
                  <span className="text-slate-400">Normal Baseline</span>
                  <span className="font-mono text-emerald-400">100% passable</span>
                </div>
                <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
                  <div className="h-full w-full bg-emerald-500" />
                </div>
              </div>

              <div className="space-y-1">
                <div className="flex justify-between text-[11px]">
                  <span className="text-slate-300 font-semibold">Simulated ({rainLevel}% rain)</span>
                  <span className="font-mono text-white">
                    {simMetrics.passablePct}% open · {simMetrics.blockedPct}% blocked
                  </span>
                </div>
                <div className="flex h-3 w-full overflow-hidden rounded-full bg-slate-800">
                  <div className="bg-emerald-500 transition-all" style={{ width: `${simMetrics.passablePct}%` }} />
                  <div className="bg-amber-400 transition-all" style={{ width: `${simMetrics.restrictedPct}%` }} />
                  <div className="bg-rose-500 transition-all" style={{ width: `${simMetrics.blockedPct}%` }} />
                </div>
              </div>

              <div className="grid grid-cols-3 gap-2 pt-1 text-center">
                <div className="rounded-lg bg-emerald-500/10 p-2">
                  <p className="font-mono text-lg font-bold text-emerald-400">{simMetrics.passable}</p>
                  <p className="text-[10px] text-slate-400">Accessible</p>
                </div>
                <div className="rounded-lg bg-amber-400/10 p-2">
                  <p className="font-mono text-lg font-bold text-amber-300">{simMetrics.restricted}</p>
                  <p className="text-[10px] text-slate-400">Restricted</p>
                </div>
                <div className="rounded-lg bg-rose-500/10 p-2">
                  <p className="font-mono text-lg font-bold text-rose-400">{simMetrics.blocked}</p>
                  <p className="text-[10px] text-slate-400">Blocked</p>
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-slate-700/80 bg-slate-900/70 p-3.5 space-y-2">
              <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-rose-300">
                <ShieldAlert className="h-3.5 w-3.5" /> Potentially Disconnected ({simMetrics.disconnected.length})
              </p>
              {simMetrics.disconnected.length ? (
                <ul className="space-y-1 text-xs text-slate-200">
                  {simMetrics.disconnected.map((d) => (
                    <li key={d} className="rounded bg-rose-500/10 px-2.5 py-1.5 text-[11px]">
                      • {d}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-[11px] text-emerald-300">No destinations disconnected under current intensity.</p>
              )}
            </div>

            <div className="rounded-xl border border-slate-700/80 bg-slate-900/70 p-3.5 space-y-2">
              <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-amber-300">
                <Compass className="h-3.5 w-3.5" /> Critical Bottlenecks
              </p>
              {simMetrics.bottlenecks.length ? (
                <ul className="space-y-1 text-[11px] text-slate-200">
                  {simMetrics.bottlenecks.map((b) => (
                    <li key={b} className="rounded bg-amber-400/10 px-2.5 py-1.5">
                      • {b}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-[11px] text-slate-400">Increase rainfall or toggle bridge closure to surface bottlenecks.</p>
              )}
            </div>

            <p className="mt-auto text-[10px] leading-relaxed text-slate-400">
              Non-destructive simulation — live verified road observations are never modified. Map
              © OpenStreetMap · Weather © Open-Meteo.
            </p>
          </aside>
        </div>
      )}
    </div>
  );
}
