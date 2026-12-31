"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import type { GeoJSONSource, Map as MapLibreMap, Marker } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import {
  AlertTriangle,
  Ambulance,
  ArrowRight,
  CheckCircle2,
  CloudRain,
  Compass,
  Loader2,
  MapPin,
  Navigation,
  Search,
  Thermometer,
  Wind,
} from "lucide-react";
import { API_CONFIG } from "@/services/api-client";

type Vehicle = "ambulance" | "car" | "two_wheeler" | "fire_truck";

interface PlaceResult {
  display_name: string;
  lat: number;
  lon: number;
}

interface WeatherInfo {
  available: boolean;
  temperature_c?: number;
  humidity_pct?: number;
  precipitation_mm?: number;
  wind_kmh?: number;
  observed_at?: string;
}

interface VehicleAssessment {
  passability: string;
  status: string;
  reasons: string[];
  missing_information: string[];
  warnings: string[];
}

interface RoadRestriction {
  type: string;
  severity: "high" | "moderate" | "caution" | "info" | string;
  label: string;
  source: string;
}

interface EvidenceSummary {
  freshness: string;
  evidence_quality: string;
  verification_status: string;
  is_verified: boolean;
  has_conflict: boolean;
  duplicate_count: number;
  independent_source_count: number;
  review_recommended: boolean;
  uncertainty_level: string;
  uncertainty_reasons: string[];
  provenance: string[];
}

interface OSRMRouteResponse {
  status: "route_found" | "no_route";
  message?: string;
  route_label?: string;
  route_reason?: string;
  switched_from_direct?: boolean;
  reports_checked?: number;
  db_reports_loaded?: boolean;
  matched_reports?: Array<{
    id: string;
    issue_category: string;
    landmark_text?: string | null;
    verification_status: string;
    distance_m: number;
  }>;
  distance_km?: number;
  eta_minutes?: number;
  primary_route?: GeoJSON.Feature | null;
  alternatives?: GeoJSON.Feature[];
  weather?: WeatherInfo;
  vehicle_assessment?: VehicleAssessment;
  road_restrictions?: RoadRestriction[];
  evidence_summary?: EvidenceSummary;
  note?: string;
}

const INDIA_CENTER: [number, number] = [78.9629, 22.5937];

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
        "raster-saturation": -0.35,
        "raster-brightness-max": 0.72,
        "raster-contrast": 0.25,
      },
    },
  ],
};

const QUICK_ROUTES = [
  {
    label: "Sindri → Dhanbad",
    from: { display_name: "Sindri, Dhanbad, Jharkhand, India", lat: 23.6552, lon: 86.4737 },
    to: { display_name: "Dhanbad, Jharkhand, India", lat: 23.7957, lon: 86.4304 },
  },
  {
    label: "Puri → Bhubaneswar",
    from: { display_name: "Puri, Odisha, India", lat: 19.8135, lon: 85.8312 },
    to: { display_name: "Bhubaneswar, Odisha, India", lat: 20.2961, lon: 85.8245 },
  },
  {
    label: "Noida → AIIMS Delhi",
    from: { display_name: "Noida, Uttar Pradesh, India", lat: 28.5355, lon: 77.391 },
    to: { display_name: "AIIMS, New Delhi, India", lat: 28.5672, lon: 77.21 },
  },
] as const;

export interface LiveIndiaMapProps {
  title?: string;
  eyebrow?: string;
  defaultFloodLevel?: number;
  defaultVehicle?: Vehicle;
}

export function LiveIndiaMap({
  title = "Live India Route Intelligence Map",
  eyebrow = "Real-World OpenStreetMap + OSRM + Live Weather + Passability AI",
  defaultFloodLevel = 0,
  defaultVehicle = "ambulance",
}: LiveIndiaMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const originMarkerRef = useRef<Marker | null>(null);
  const destMarkerRef = useRef<Marker | null>(null);

  const [mapReady, setMapReady] = useState(false);

  const [fromQuery, setFromQuery] = useState("");
  const [fromResults, setFromResults] = useState<PlaceResult[]>([]);
  const [origin, setOrigin] = useState<PlaceResult | null>(null);

  const [toQuery, setToQuery] = useState("");
  const [toResults, setToResults] = useState<PlaceResult[]>([]);
  const [destination, setDestination] = useState<PlaceResult | null>(null);

  const [searching, setSearching] = useState<"from" | "to" | null>(null);
  const [vehicle, setVehicle] = useState<Vehicle>(defaultVehicle);
  const [floodLevel, setFloodLevel] = useState<number>(defaultFloodLevel);

  const [routing, setRouting] = useState(false);
  const [routeData, setRouteData] = useState<OSRMRouteResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const baseUrl = API_CONFIG.baseURL.replace(/\/$/, "");

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    maplibregl.setWorkerUrl("/maplibre-gl-worker.mjs");

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: OSM_DARK_STYLE,
      center: INDIA_CENTER,
      zoom: 4.5,
      attributionControl: { compact: true },
    });

    map.addControl(new maplibregl.NavigationControl(), "bottom-right");

    map.on("load", () => {
      map.addSource("alt-routes", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addLayer({
        id: "alt-routes-line",
        type: "line",
        source: "alt-routes",
        paint: {
          "line-color": "#f59e0b",
          "line-width": 3.5,
          "line-dasharray": [2, 2],
          "line-opacity": 0.85,
        },
      });

      map.addSource("active-route", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addLayer({
        id: "active-route-glow",
        type: "line",
        source: "active-route",
        paint: {
          "line-color": "#22d3ee",
          "line-width": 12,
          "line-opacity": 0.32,
          "line-blur": 4,
        },
      });
      map.addLayer({
        id: "active-route-line",
        type: "line",
        source: "active-route",
        paint: {
          "line-color": "#38bdf8",
          "line-width": 4.5,
          "line-opacity": 1,
        },
      });
      setMapReady(true);
    });

    mapRef.current = map;
    return () => {
      originMarkerRef.current?.remove();
      destMarkerRef.current?.remove();
      map.remove();
      mapRef.current = null;
    };
  }, []);

  const searchPlace = async (which: "from" | "to") => {
    const q = (which === "from" ? fromQuery : toQuery).trim();
    if (q.length < 2) return;
    setSearching(which);
    setError(null);
    try {
      const resp = await fetch(`${baseUrl}/live-map/search?q=${encodeURIComponent(q)}`);
      if (!resp.ok) throw new Error("Location search failed.");
      const json = await resp.json();
      const items = (json.data ?? []) as PlaceResult[];
      if (which === "from") setFromResults(items);
      else setToResults(items);
      if (items.length === 0) {
        setError(`No results found in India for "${q}". Try adding district or state.`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed.");
    } finally {
      setSearching(null);
    }
  };

  const computeRoute = useCallback(
    async (
      orig: PlaceResult,
      dest: PlaceResult,
      veh: Vehicle,
      flood: number,
      fitMap = true,
    ) => {
      setRouting(true);
      setError(null);
      try {
        const resp = await fetch(`${baseUrl}/live-map/osrm-route`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            origin: [orig.lon, orig.lat],
            destination: [dest.lon, dest.lat],
            vehicle: veh,
            flood_level: flood,
          }),
        });
        if (!resp.ok) throw new Error(`Routing service error (HTTP ${resp.status}).`);
        const json = await resp.json();
        const data = json.data as OSRMRouteResponse;
        setRouteData(data);

        const map = mapRef.current;
        if (map) {
          originMarkerRef.current?.remove();
          destMarkerRef.current?.remove();
          originMarkerRef.current = new maplibregl.Marker({ color: "#10b981" })
            .setLngLat([orig.lon, orig.lat])
            .setPopup(new maplibregl.Popup().setText(`Origin: ${orig.display_name}`))
            .addTo(map);
          destMarkerRef.current = new maplibregl.Marker({ color: "#f43f5e" })
            .setLngLat([dest.lon, dest.lat])
            .setPopup(new maplibregl.Popup().setText(`Destination: ${dest.display_name}`))
            .addTo(map);

          const primarySrc = map.getSource("active-route") as GeoJSONSource | undefined;
          const altSrc = map.getSource("alt-routes") as GeoJSONSource | undefined;

          primarySrc?.setData(
            data.primary_route
              ? { type: "FeatureCollection", features: [data.primary_route] }
              : { type: "FeatureCollection", features: [] },
          );
          altSrc?.setData({
            type: "FeatureCollection",
            features: data.alternatives ?? [],
          });

          if (fitMap && data.primary_route?.geometry?.type === "LineString") {
            const coords = data.primary_route.geometry.coordinates as [number, number][];
            const bounds = coords.reduce(
              (b, c) => b.extend(c),
              new maplibregl.LngLatBounds(coords[0], coords[0]),
            );
            map.fitBounds(bounds, { padding: 70, duration: 900 });
          }
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to calculate route.");
      } finally {
        setRouting(false);
      }
    },
    [baseUrl],
  );

  useEffect(() => {
    if (!origin || !destination) return;
    const t = window.setTimeout(() => {
      void computeRoute(origin, destination, vehicle, floodLevel, false);
    }, 220);
    return () => window.clearTimeout(t);
  }, [vehicle, floodLevel, origin, destination, computeRoute]);

  const applyQuickRoute = (qr: (typeof QUICK_ROUTES)[number]) => {
    setOrigin(qr.from);
    setDestination(qr.to);
    setFromQuery(qr.from.display_name);
    setToQuery(qr.to.display_name);
    setFromResults([]);
    setToResults([]);
    void computeRoute(qr.from, qr.to, vehicle, floodLevel, true);
  };

  const resetAll = () => {
    setOrigin(null);
    setDestination(null);
    setFromQuery("");
    setToQuery("");
    setFromResults([]);
    setToResults([]);
    setRouteData(null);
    setError(null);
    originMarkerRef.current?.remove();
    destMarkerRef.current?.remove();
    const map = mapRef.current;
    if (map) {
      (map.getSource("active-route") as GeoJSONSource | undefined)?.setData({
        type: "FeatureCollection",
        features: [],
      });
      (map.getSource("alt-routes") as GeoJSONSource | undefined)?.setData({
        type: "FeatureCollection",
        features: [],
      });
      map.flyTo({ center: INDIA_CENTER, zoom: 4.5, duration: 800 });
    }
  };

  const assessmentColor =
    routeData?.vehicle_assessment?.passability === "unsuitable"
      ? "border-rose-500/40 bg-rose-500/15 text-rose-200"
      : routeData?.vehicle_assessment?.passability === "restricted"
        ? "border-amber-400/40 bg-amber-400/15 text-amber-200"
        : routeData?.vehicle_assessment?.passability === "suitable"
          ? "border-emerald-400/40 bg-emerald-500/15 text-emerald-200"
          : "border-slate-600 bg-slate-800/80 text-slate-200";

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-emerald-700">
            {eyebrow}
          </p>
          <h1 className="font-display text-2xl font-extrabold tracking-tight text-slate-900">
            {title}
          </h1>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800">
          <Compass className="h-3.5 w-3.5" />
          No API Key Required · Pan-India Live
        </span>
      </div>

      <div className="grid overflow-hidden rounded-2xl border border-slate-800 bg-[#08131d] text-slate-100 shadow-2xl lg:grid-cols-12">
        <aside className="flex flex-col gap-4 border-b border-slate-800 bg-[#0b1824] p-4 lg:col-span-3 lg:border-r lg:border-b-0">
          <div className="space-y-1.5">
            <label className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-emerald-300">
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
              From (Origin Village / City)
            </label>
            <div className="flex gap-1.5">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute top-2.5 left-2.5 h-3.5 w-3.5 text-slate-400" />
                <input
                  value={fromQuery}
                  onChange={(e) => setFromQuery(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && void searchPlace("from")}
                  placeholder="e.g. Sindri"
                  className="h-9 w-full rounded-lg border border-slate-700 bg-slate-900/80 pr-2 pl-8 text-xs text-white placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none"
                />
              </div>
              <button
                type="button"
                onClick={() => void searchPlace("from")}
                disabled={searching === "from"}
                className="h-9 rounded-lg border border-slate-600/80 bg-slate-800 px-3 text-xs font-medium text-slate-100 transition-colors hover:bg-slate-700 cursor-pointer"
              >
                {searching === "from" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : "Find"}
              </button>
            </div>
            {fromResults.length > 0 ? (
              <div className="max-h-32 space-y-1 overflow-y-auto rounded-lg border border-slate-700 bg-slate-900 p-1">
                {fromResults.map((r) => (
                  <button
                    key={`f-${r.lat}-${r.lon}`}
                    type="button"
                    onClick={() => {
                      setOrigin(r);
                      setFromQuery(r.display_name);
                      setFromResults([]);
                    }}
                    className="block w-full truncate rounded px-2 py-1 text-left text-[11px] text-slate-200 hover:bg-emerald-600/25 cursor-pointer"
                  >
                    {r.display_name}
                  </button>
                ))}
              </div>
            ) : null}
          </div>

          <div className="space-y-1.5">
            <label className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-rose-300">
              <span className="h-2 w-2 rounded-full bg-rose-400" />
              To (Destination)
            </label>
            <div className="flex gap-1.5">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute top-2.5 left-2.5 h-3.5 w-3.5 text-slate-400" />
                <input
                  value={toQuery}
                  onChange={(e) => setToQuery(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && void searchPlace("to")}
                  placeholder="e.g. Dhanbad"
                  className="h-9 w-full rounded-lg border border-slate-700 bg-slate-900/80 pr-2 pl-8 text-xs text-white placeholder:text-slate-500 focus:border-rose-400 focus:outline-none"
                />
              </div>
              <button
                type="button"
                onClick={() => void searchPlace("to")}
                disabled={searching === "to"}
                className="h-9 rounded-lg border border-slate-600/80 bg-slate-800 px-3 text-xs font-medium text-slate-100 transition-colors hover:bg-slate-700 cursor-pointer"
              >
                {searching === "to" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : "Find"}
              </button>
            </div>
            {toResults.length > 0 ? (
              <div className="max-h-32 space-y-1 overflow-y-auto rounded-lg border border-slate-700 bg-slate-900 p-1">
                {toResults.map((r) => (
                  <button
                    key={`t-${r.lat}-${r.lon}`}
                    type="button"
                    onClick={() => {
                      setDestination(r);
                      setToQuery(r.display_name);
                      setToResults([]);
                    }}
                    className="block w-full truncate rounded px-2 py-1 text-left text-[11px] text-slate-200 hover:bg-rose-600/25 cursor-pointer"
                  >
                    {r.display_name}
                  </button>
                ))}
              </div>
            ) : null}
          </div>

          <button
            type="button"
            disabled={!origin || !destination || routing}
            onClick={() =>
              origin && destination && void computeRoute(origin, destination, vehicle, floodLevel, true)
            }
            className="flex h-10 w-full items-center justify-center gap-2 rounded-xl bg-teal-600 text-xs font-semibold text-white shadow-sm ring-1 ring-inset ring-teal-400/30 transition-colors hover:bg-teal-500 disabled:border disabled:border-teal-500/25 disabled:bg-teal-950/60 disabled:text-teal-200/70 disabled:ring-0 cursor-pointer"
          >
            {routing ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Calculating…
              </>
            ) : (
              <>
                Find Intelligent Route
                <ArrowRight className="h-4 w-4" />
              </>
            )}
          </button>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-300">
                Try Real Route
              </span>
              <button
                type="button"
                onClick={resetAll}
                className="text-[10px] font-semibold text-emerald-400 hover:underline cursor-pointer"
              >
                All India
              </button>
            </div>
            <div className="flex flex-wrap gap-1">
              {QUICK_ROUTES.map((qr) => (
                <button
                  key={qr.label}
                  type="button"
                  onClick={() => applyQuickRoute(qr)}
                  className="rounded-md border border-slate-700 bg-slate-900/80 px-2 py-1 text-[10px] font-medium text-slate-200 hover:border-sky-400 hover:text-sky-200 cursor-pointer"
                >
                  {qr.label}
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-1.5">
            <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Vehicle Profile
            </label>
            <div className="grid grid-cols-2 gap-1.5">
              {(
                [
                  ["ambulance", "Ambulance"],
                  ["car", "Car"],
                  ["two_wheeler", "2-Wheeler"],
                  ["fire_truck", "Fire Truck"],
                ] as const
              ).map(([id, label]) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setVehicle(id)}
                  className={`rounded-lg border px-2 py-1.5 text-[11px] font-semibold transition cursor-pointer ${
                    vehicle === id
                      ? "border-sky-400 bg-sky-500/20 text-sky-200"
                      : "border-slate-700 bg-slate-900/60 text-slate-300 hover:border-slate-500"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-2 rounded-xl border border-slate-700/80 bg-slate-900/60 p-3">
            <div className="flex items-center justify-between text-xs">
              <span className="inline-flex items-center gap-1.5 font-semibold text-sky-300">
                <CloudRain className="h-3.5 w-3.5" />
                Monsoon / Flood Level
              </span>
              <span className="font-mono font-bold text-white">{floodLevel}%</span>
            </div>
            <input
              type="range"
              min={0}
              max={100}
              step={5}
              value={floodLevel}
              onChange={(e) => setFloodLevel(Number(e.target.value))}
              className="w-full accent-sky-400 cursor-pointer"
            />
            <div className="flex justify-between text-[10px] text-slate-400">
              <span>Dry</span>
              <span>Moderate</span>
              <span>Severe</span>
            </div>
          </div>

          {error ? (
            <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-2.5 text-[11px] text-rose-200">
              {error}
            </div>
          ) : null}
        </aside>

        <div className="relative min-h-[360px] sm:min-h-[460px] lg:col-span-6 lg:min-h-[620px]">
          <div ref={containerRef} className="h-full min-h-[360px] w-full sm:min-h-[460px] lg:min-h-[620px]" />

          {!mapReady ? (
            <div className="absolute inset-0 z-20 flex flex-col items-center justify-center gap-3 bg-[#08131d]/95 backdrop-blur-sm">
              <Loader2 className="h-9 w-9 animate-spin text-emerald-400" />
              <div className="text-center">
                <p className="text-sm font-semibold text-white">Loading Live India Map…</p>
                <p className="mt-0.5 text-[11px] text-slate-400">
                  Fetching OpenStreetMap base tiles (no API key required)
                </p>
              </div>
            </div>
          ) : null}

          {origin && destination ? (
            <div className="pointer-events-none absolute top-3 left-3 flex max-w-[52%] items-center gap-1.5 truncate rounded-full border border-slate-700 bg-[#08131d]/90 px-2.5 py-1 text-[10px] text-slate-200 backdrop-blur-md sm:max-w-[65%] sm:px-3 sm:py-1.5 sm:text-[11px]">
              <MapPin className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
              <span className="truncate">
                {origin.display_name.split(",")[0]} → {destination.display_name.split(",")[0]}
              </span>
            </div>
          ) : null}

          <div className="pointer-events-none absolute top-3 right-3 z-10 flex flex-col gap-1 rounded-xl border border-slate-700/80 bg-[#08131d]/90 px-2.5 py-1.5 text-[9.5px] text-slate-200 backdrop-blur-md shadow-lg sm:gap-1.5 sm:px-3 sm:py-2 sm:text-[10px]">
            <span className="inline-flex items-center gap-2 font-medium">
              <span className="h-1 w-4 rounded-full bg-sky-400 shadow-[0_0_8px_#38bdf8]" />
              Recommended route
            </span>
            <span className="inline-flex items-center gap-2 font-medium">
              <span className="h-0 w-4 border-t-2 border-dashed border-amber-400" />
              Alternative / bypass
            </span>
            <span className="inline-flex items-center gap-2 text-slate-300">
              <span className="h-2 w-2 rounded-full bg-emerald-400" /> Origin
              <span className="ml-1 h-2 w-2 rounded-full bg-rose-400" /> Destination
            </span>
          </div>

          {routeData?.status === "route_found" ? (
            <div className="absolute right-12 bottom-3 left-2.5 flex flex-col gap-1 rounded-xl border border-sky-400/40 bg-[#072133]/92 px-3 py-2 text-[11px] text-sky-100 backdrop-blur-md sm:right-14 sm:bottom-10 sm:left-3 sm:px-3.5 sm:py-2.5 sm:text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-2 font-semibold">
                  <Navigation className="h-4 w-4 text-sky-400" />
                  {routeData.route_label ?? `Live Route (${vehicle.replace("_", " ")})`}
                  {routeData.switched_from_direct ? (
                    <span className="rounded-full bg-amber-400/20 px-2 py-0.5 text-[10px] font-bold text-amber-300 border border-amber-400/40">
                      Detour Active
                    </span>
                  ) : null}
                </span>
                <span className="font-mono font-bold text-sky-200">
                  {routeData.distance_km} km · ~{routeData.eta_minutes} min
                </span>
              </div>
              {routeData.route_reason ? (
                <p className="text-[11px] text-sky-200/85">{routeData.route_reason}</p>
              ) : null}
            </div>
          ) : routeData?.status === "no_route" ? (
            <div className="absolute right-3 bottom-10 left-3 flex items-start gap-2 rounded-xl border border-rose-400/50 bg-[#2a0c12]/92 px-3.5 py-2.5 text-xs text-rose-100 backdrop-blur-md">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
              <span>{routeData.message}</span>
            </div>
          ) : null}
        </div>

        <aside className="flex flex-col gap-3 border-t border-slate-800 bg-[#0b1824] p-3.5 sm:p-4 lg:col-span-3 lg:max-h-[660px] lg:overflow-y-auto lg:border-t-0 lg:border-l">
          <div className="rounded-xl border border-slate-700/80 bg-slate-900/70 p-3.5 space-y-2">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Route Summary
            </p>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <p className="font-mono text-2xl font-bold text-sky-400">
                  {routeData?.distance_km ?? "—"}
                </p>
                <p className="text-[10px] text-slate-400">Distance (km)</p>
              </div>
              <div>
                <p className="font-mono text-2xl font-bold text-emerald-400">
                  {routeData?.eta_minutes ?? "—"}
                </p>
                <p className="text-[10px] text-slate-400">Est. Time (min)</p>
              </div>
            </div>
          </div>

          <div className={`rounded-xl border p-3.5 space-y-2 ${assessmentColor}`}>
            <div className="flex items-center justify-between">
              <p className="text-[11px] font-semibold uppercase tracking-wider">
                Vehicle Suitability
              </p>
              <CheckCircle2 className="h-4 w-4" />
            </div>
            <p className="font-display text-lg font-extrabold capitalize">
              {routeData?.vehicle_assessment?.passability ?? "Select a route"}
            </p>
            {routeData?.vehicle_assessment?.reasons?.length ? (
              <ul className="space-y-1 text-[11px] leading-snug opacity-90">
                {routeData.vehicle_assessment.reasons.slice(0, 3).map((r) => (
                  <li key={r}>• {r}</li>
                ))}
              </ul>
            ) : (
              <p className="text-[11px] opacity-80">
                Pick From &amp; To (or click <strong>Sindri → Dhanbad</strong>) to run live vehicle passability.
              </p>
            )}
            {routeData?.status === "route_found" ? (
              <div className="mt-1 border-t border-white/10 pt-2 text-[10px] opacity-85 space-y-0.5">
                <p>
                  Alternatives evaluated:{" "}
                  <strong>{(routeData.alternatives?.length ?? 0) + 1}</strong>
                </p>
                <p>
                  Supabase reports checked:{" "}
                  <strong>
                    {routeData.db_reports_loaded ? routeData.reports_checked ?? 0 : "Offline"}
                  </strong>
                  {routeData.matched_reports?.length
                    ? ` (${routeData.matched_reports.length} near route)`
                    : ""}
                </p>
              </div>
            ) : null}
          </div>

          {/* Road Restrictions Card */}
          <div className="rounded-xl border border-slate-700/80 bg-slate-900/70 p-3.5 space-y-2">
            <div className="flex items-center justify-between">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-amber-300">
                Road Restrictions
              </p>
              <AlertTriangle className="h-3.5 w-3.5 text-amber-400" />
            </div>
            {routeData?.road_restrictions?.length ? (
              <ul className="space-y-1.5">
                {routeData.road_restrictions.map((item, idx) => (
                  <li
                    key={`${item.type}-${idx}`}
                    className={`rounded-lg border px-2.5 py-1.5 text-[11px] leading-snug ${
                      item.severity === "high"
                        ? "border-rose-500/40 bg-rose-500/10 text-rose-200"
                        : item.severity === "moderate" || item.severity === "caution"
                          ? "border-amber-400/40 bg-amber-400/10 text-amber-100"
                          : "border-slate-700 bg-slate-800/70 text-slate-200"
                    }`}
                  >
                    <p>{item.label}</p>
                    <p className="mt-0.5 text-[9px] uppercase tracking-wider opacity-75">
                      Source: {item.source}
                    </p>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-[11px] text-slate-400">
                Select a route to inspect waterlogging, hazards, and width warnings.
              </p>
            )}
          </div>

          {/* Route Evidence & Uncertainty Card */}
          <div className="rounded-xl border border-slate-700/80 bg-slate-900/70 p-3.5 space-y-2">
            <div className="flex items-center justify-between">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-sky-300">
                Evidence &amp; Uncertainty
              </p>
              {routeData?.evidence_summary ? (
                <span
                  className={`rounded-full px-2 py-0.5 text-[9px] font-bold uppercase ${
                    routeData.evidence_summary.uncertainty_level === "low"
                      ? "bg-emerald-500/20 text-emerald-300"
                      : routeData.evidence_summary.uncertainty_level === "medium"
                        ? "bg-amber-400/20 text-amber-200"
                        : "bg-rose-500/20 text-rose-200"
                  }`}
                >
                  {routeData.evidence_summary.uncertainty_level} uncertainty
                </span>
              ) : null}
            </div>
            {routeData?.evidence_summary ? (
              <div className="space-y-2 text-[11px]">
                <div className="grid grid-cols-2 gap-1.5 text-[10px]">
                  <div className="rounded-md bg-slate-800/80 px-2 py-1">
                    <span className="text-slate-400 block">Freshness</span>
                    <strong className="capitalize text-slate-100">
                      {routeData.evidence_summary.freshness}
                    </strong>
                  </div>
                  <div className="rounded-md bg-slate-800/80 px-2 py-1">
                    <span className="text-slate-400 block">Verification</span>
                    <strong className="capitalize text-slate-100">
                      {routeData.evidence_summary.verification_status.replace("_", " ")}
                    </strong>
                  </div>
                </div>
                {routeData.evidence_summary.has_conflict ? (
                  <p className="rounded-md border border-rose-500/40 bg-rose-500/10 px-2 py-1 text-[10px] text-rose-200">
                    Conflicting reports detected — field verification recommended.
                  </p>
                ) : null}
                <div className="flex flex-wrap gap-1">
                  {routeData.evidence_summary.provenance.map((p) => (
                    <span
                      key={p}
                      className="rounded border border-slate-700 bg-slate-800/70 px-1.5 py-0.5 text-[9px] text-slate-300"
                    >
                      {p}
                    </span>
                  ))}
                </div>
                {routeData.evidence_summary.uncertainty_reasons.length > 0 ? (
                  <ul className="space-y-0.5 text-[10px] text-slate-300">
                    {routeData.evidence_summary.uncertainty_reasons.slice(0, 3).map((r) => (
                      <li key={r}>• {r}</li>
                    ))}
                  </ul>
                ) : null}
              </div>
            ) : (
              <p className="text-[11px] text-slate-400">
                Displays evidence freshness, conflicts, provenance, and confidence gaps.
              </p>
            )}
          </div>

          <div className="rounded-xl border border-slate-700/80 bg-slate-900/70 p-3.5 space-y-2">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Live Weather (Open-Meteo)
            </p>
            {routeData?.weather?.available ? (
              <div className="space-y-1.5 text-xs text-slate-200">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-slate-400">
                    <Thermometer className="h-3.5 w-3.5" /> Temp
                  </span>
                  <span className="font-mono font-semibold">{routeData.weather.temperature_c}°C</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-slate-400">
                    <CloudRain className="h-3.5 w-3.5" /> Rain
                  </span>
                  <span className="font-mono font-semibold">{routeData.weather.precipitation_mm} mm</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-slate-400">
                    <Wind className="h-3.5 w-3.5" /> Wind
                  </span>
                  <span className="font-mono font-semibold">{routeData.weather.wind_kmh} km/h</span>
                </div>
              </div>
            ) : (
              <p className="text-[11px] text-slate-400">Loads automatically with your route.</p>
            )}
          </div>

          <div className="mt-auto rounded-xl border border-slate-700/60 bg-slate-900/50 p-3 text-[10px] leading-relaxed text-slate-400">
            <div className="mb-1 flex items-center gap-1 font-semibold text-slate-200">
              <Ambulance className="h-3.5 w-3.5 text-emerald-400" />
              Data Attribution
            </div>
            Real routing © OpenStreetMap / OSRM. Live weather © Open-Meteo. Vehicle assessment by
            GaonReach Passability Engine. Flood delays are simulated.
          </div>
        </aside>
      </div>
    </div>
  );
}
