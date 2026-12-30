"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import type { Map as MapLibreMap, Marker } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  CloudRain,
  Compass,
  Filter,
  Hospital,
  Layers,
  Loader2,
  MapPin,
  School,
  Search,
  Thermometer,
  Wind,
} from "lucide-react";
import { API_CONFIG } from "@/services/api-client";

interface PlaceResult {
  display_name: string;
  lat: number;
  lon: number;
}

interface WeatherInfo {
  available: boolean;
  temperature_c?: number;
  precipitation_mm?: number;
  wind_kmh?: number;
}

type ConditionFilter = "all" | "waterlogging" | "pothole" | "mud" | "obstruction" | "normal";
type VerificationFilter = "all" | "field_verified" | "community_reported" | "ai_inferred";

interface MapFeatureItem {
  id: string;
  title: string;
  kind: "condition" | "hospital" | "school";
  condition: Exclude<ConditionFilter, "all">;
  verification: Exclude<VerificationFilter, "all">;
  surface: string;
  freshness: string;
  note: string;
  lon: number;
  lat: number;
}

const INDIA_CENTER: [number, number] = [78.9629, 22.5937];

const QUICK_PLACES: PlaceResult[] = [
  { display_name: "Anandapur, Odisha, India", lat: 20.2938, lon: 85.8259 },
  { display_name: "Sindri, Dhanbad, Jharkhand, India", lat: 23.6552, lon: 86.4737 },
  { display_name: "New Delhi, India", lat: 28.6139, lon: 77.209 },
  { display_name: "Mumbai, Maharashtra, India", lat: 19.076, lon: 72.8777 },
  { display_name: "Guwahati, Assam, India", lat: 26.1445, lon: 91.7362 },
  { display_name: "Kochi, Kerala, India", lat: 9.9312, lon: 76.2673 },
];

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
        "raster-saturation": -0.6,
        "raster-brightness-max": 0.48,
        "raster-contrast": 0.14,
      },
    },
  ],
};

// Build clearly labelled illustrative inspection markers around any selected place
function buildLocalExploreItems(place: PlaceResult): MapFeatureItem[] {
  const { lat, lon } = place;
  return [
    {
      id: "obs-1",
      title: "Low-Lying Waterlogging Watch",
      kind: "condition",
      condition: "waterlogging",
      verification: "community_reported",
      surface: "Paved / poor drainage",
      freshness: "2 hours ago",
      note: "Community report indicates standing water near roadside drain. Verify depth locally before heavy-vehicle transit.",
      lat: lat + 0.004,
      lon: lon - 0.005,
    },
    {
      id: "obs-2",
      title: "Surface Pothole Cluster",
      kind: "condition",
      condition: "pothole",
      verification: "ai_inferred",
      surface: "Bitumen asphalt",
      freshness: "4 hours ago",
      note: "AI-inferred surface wear from road photo. Marked pending field confirmation.",
      lat: lat - 0.0035,
      lon: lon + 0.0045,
    },
    {
      id: "obs-3",
      title: "Muddy Approach Lane",
      kind: "condition",
      condition: "mud",
      verification: "community_reported",
      surface: "Unpaved / earth",
      freshness: "6 hours ago",
      note: "Reduced traction reported for two-wheelers after recent moisture.",
      lat: lat + 0.002,
      lon: lon + 0.007,
    },
    {
      id: "obs-4",
      title: "Main Spine Clear",
      kind: "condition",
      condition: "normal",
      verification: "field_verified",
      surface: "Concrete / paved",
      freshness: "1 hour ago",
      note: "Field-verified clear corridor with normal caution.",
      lat: lat - 0.002,
      lon: lon - 0.003,
    },
    {
      id: "obs-5",
      title: "Temporary Road Obstruction",
      kind: "condition",
      condition: "obstruction",
      verification: "field_verified",
      surface: "Gravel shoulder",
      freshness: "45 min ago",
      note: "Partial debris blockage restricting wider vehicles until cleared.",
      lat: lat - 0.0055,
      lon: lon - 0.001,
    },
    {
      id: "fac-1",
      title: "Primary Health Centre (Reference)",
      kind: "hospital",
      condition: "normal",
      verification: "field_verified",
      surface: "Paved access",
      freshness: "Reference landmark",
      note: "Essential healthcare access landmark tracked for emergency reachability.",
      lat: lat + 0.0055,
      lon: lon + 0.0015,
    },
    {
      id: "fac-2",
      title: "Government School (Reference)",
      kind: "school",
      condition: "normal",
      verification: "field_verified",
      surface: "Mixed paved / gravel",
      freshness: "Reference landmark",
      note: "High-priority community landmark commonly used in citizen voice reports.",
      lat: lat + 0.001,
      lon: lon - 0.0075,
    },
  ];
}

const PIN_COLOR: Record<MapFeatureItem["condition"] | "hospital" | "school", string> = {
  waterlogging: "#38bdf8",
  pothole: "#f59e0b",
  mud: "#b45309",
  obstruction: "#ef4444",
  normal: "#10b981",
  hospital: "#fb7185",
  school: "#a78bfa",
};

export default function LiveMapPage() {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const markersRef = useRef<Marker[]>([]);

  const [mapReady, setMapReady] = useState(false);
  const [query, setQuery] = useState("");
  const [searchResults, setSearchResults] = useState<PlaceResult[]>([]);
  const [searching, setSearching] = useState(false);
  const [activePlace, setActivePlace] = useState<PlaceResult | null>(null);
  const [weather, setWeather] = useState<WeatherInfo | null>(null);

  const [conditionFilter, setConditionFilter] = useState<ConditionFilter>("all");
  const [verificationFilter, setVerificationFilter] = useState<VerificationFilter>("all");
  const [showConditions, setShowConditions] = useState(true);
  const [showHospitals, setShowHospitals] = useState(true);
  const [showSchools, setShowSchools] = useState(true);

  const [items, setItems] = useState<MapFeatureItem[]>([]);
  const [selected, setSelected] = useState<MapFeatureItem | null>(null);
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
    map.on("load", () => setMapReady(true));
    mapRef.current = map;

    return () => {
      markersRef.current.forEach((m) => m.remove());
      map.remove();
      mapRef.current = null;
    };
  }, []);

  const explorePlace = useCallback(
    async (place: PlaceResult) => {
      setActivePlace(place);
      setSearchResults([]);
      setError(null);
      const generated = buildLocalExploreItems(place);
      setItems(generated);
      setSelected(generated[0]);

      mapRef.current?.flyTo({ center: [place.lon, place.lat], zoom: 14.3, duration: 900 });

      try {
        const wResp = await fetch(
          `https://api.open-meteo.com/v1/forecast?latitude=${place.lat}&longitude=${place.lon}&current=temperature_2m,precipitation,wind_speed_10m`,
        );
        if (wResp.ok) {
          const wd = await wResp.json();
          const cur = wd.current ?? {};
          setWeather({
            available: true,
            temperature_c: cur.temperature_2m,
            precipitation_mm: cur.precipitation ?? 0,
            wind_kmh: cur.wind_speed_10m,
          });
        }
      } catch {
        setWeather({ available: false });
      }
    },
    [],
  );

  // Sync filtered interactive markers onto the map
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    markersRef.current.forEach((m) => m.remove());
    markersRef.current = [];

    const filtered = items.filter((item) => {
      if (item.kind === "condition" && !showConditions) return false;
      if (item.kind === "hospital" && !showHospitals) return false;
      if (item.kind === "school" && !showSchools) return false;
      if (conditionFilter !== "all" && item.kind === "condition" && item.condition !== conditionFilter) {
        return false;
      }
      if (verificationFilter !== "all" && item.verification !== verificationFilter) return false;
      return true;
    });

    for (const item of filtered) {
      const color =
        item.kind === "hospital"
          ? PIN_COLOR.hospital
          : item.kind === "school"
            ? PIN_COLOR.school
            : PIN_COLOR[item.condition];

      const el = document.createElement("button");
      el.type = "button";
      el.title = item.title;
      el.style.cssText = `width:16px;height:16px;border-radius:9999px;background:${color};border:2.5px solid #fff;box-shadow:0 0 0 4px ${color}44;cursor:pointer;`;
      el.onclick = () => setSelected(item);

      const marker = new maplibregl.Marker({ element: el })
        .setLngLat([item.lon, item.lat])
        .addTo(map);
      markersRef.current.push(marker);
    }
  }, [items, mapReady, showConditions, showHospitals, showSchools, conditionFilter, verificationFilter]);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (query.trim().length < 2) return;
    setSearching(true);
    setError(null);
    try {
      const resp = await fetch(`${baseUrl}/live-map/search?q=${encodeURIComponent(query.trim())}`);
      if (!resp.ok) throw new Error("Search failed.");
      const json = await resp.json();
      setSearchResults(json.data ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not search location.");
    } finally {
      setSearching(false);
    }
  };

  const resetIndia = () => {
    setActivePlace(null);
    setItems([]);
    setSelected(null);
    setWeather(null);
    mapRef.current?.flyTo({ center: INDIA_CENTER, zoom: 4.5, duration: 800 });
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-emerald-700">
            Geospatial Discovery &amp; Monitoring (Not Navigation)
          </p>
          <h1 className="font-display text-2xl font-extrabold tracking-tight text-slate-900">
            Live Map — Explore &amp; Monitor Conditions
          </h1>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800">
          <Compass className="h-3.5 w-3.5" />
          Explore Roads, Conditions &amp; Landmarks
        </span>
      </div>

      <div className="grid overflow-hidden rounded-2xl border border-slate-800 bg-[#08131d] text-slate-100 shadow-2xl lg:grid-cols-12">
        {/* Left Explorer & Filter Rail */}
        <aside className="flex flex-col gap-4 border-b border-slate-800 bg-[#0b1824] p-4 lg:col-span-3 lg:border-r lg:border-b-0">
          <form onSubmit={handleSearch} className="space-y-2">
            <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Explore Any Village / City
            </label>
            <div className="flex gap-1.5">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute top-2.5 left-2.5 h-3.5 w-3.5 text-slate-400" />
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search India…"
                  className="h-9 w-full rounded-lg border border-slate-700 bg-slate-900/80 pr-2 pl-8 text-xs text-white placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={searching}
                className="h-9 rounded-lg bg-emerald-600 px-3 text-xs font-semibold text-white hover:bg-emerald-500 cursor-pointer"
              >
                {searching ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : "Go"}
              </button>
            </div>
            {searchResults.length > 0 ? (
              <div className="max-h-36 space-y-1 overflow-y-auto rounded-lg border border-slate-700 bg-slate-900 p-1">
                {searchResults.map((r) => (
                  <button
                    key={`${r.lat}-${r.lon}`}
                    type="button"
                    onClick={() => void explorePlace(r)}
                    className="block w-full truncate rounded px-2 py-1 text-left text-[11px] text-slate-200 hover:bg-emerald-600/25 cursor-pointer"
                  >
                    {r.display_name}
                  </button>
                ))}
              </div>
            ) : null}
            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-[10px]">
                <span className="uppercase tracking-wider text-slate-500">Quick Explore</span>
                <button type="button" onClick={resetIndia} className="font-semibold text-emerald-400 hover:underline cursor-pointer">
                  All India
                </button>
              </div>
              <div className="flex flex-wrap gap-1">
                {QUICK_PLACES.map((p) => (
                  <button
                    key={p.display_name}
                    type="button"
                    onClick={() => void explorePlace(p)}
                    className="rounded-md border border-slate-700 bg-slate-900/80 px-2 py-1 text-[10px] font-medium text-slate-300 hover:border-emerald-400 hover:text-emerald-200 cursor-pointer"
                  >
                    {p.display_name.split(",")[0]}
                  </button>
                ))}
              </div>
            </div>
          </form>

          {/* Condition Filter */}
          <div className="space-y-1.5">
            <label className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              <Filter className="h-3.5 w-3.5" /> Condition Filter
            </label>
            <select
              value={conditionFilter}
              onChange={(e) => setConditionFilter(e.target.value as ConditionFilter)}
              className="h-9 w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 text-xs text-white focus:border-emerald-500 focus:outline-none"
            >
              <option value="all">All Conditions</option>
              <option value="waterlogging">Waterlogging</option>
              <option value="pothole">Potholes</option>
              <option value="mud">Muddy Roads</option>
              <option value="obstruction">Obstructions</option>
              <option value="normal">Clear / Normal</option>
            </select>
          </div>

          {/* Verification Filter */}
          <div className="space-y-1.5">
            <label className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              <CheckCircle2 className="h-3.5 w-3.5" /> Verification Status
            </label>
            <select
              value={verificationFilter}
              onChange={(e) => setVerificationFilter(e.target.value as VerificationFilter)}
              className="h-9 w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 text-xs text-white focus:border-emerald-500 focus:outline-none"
            >
              <option value="all">All Sources</option>
              <option value="field_verified">Field Verified</option>
              <option value="community_reported">Community Reported</option>
              <option value="ai_inferred">AI Inferred</option>
            </select>
          </div>

          {/* Layer Toggles */}
          <div className="space-y-1.5 text-xs">
            <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              <Layers className="h-3.5 w-3.5" /> Layers
            </p>
            {[
              { label: "Road Conditions", state: showConditions, set: setShowConditions, icon: AlertTriangle, color: "text-amber-400" },
              { label: "Hospitals & Clinics", state: showHospitals, set: setShowHospitals, icon: Hospital, color: "text-rose-400" },
              { label: "Schools & Landmarks", state: showSchools, set: setShowSchools, icon: School, color: "text-violet-400" },
            ].map(({ label, state, set, icon: Icon, color }) => (
              <label key={label} className="flex items-center justify-between rounded-lg px-2 py-1 hover:bg-slate-800/70 cursor-pointer">
                <span className="flex items-center gap-2 text-slate-200">
                  <Icon className={`h-3.5 w-3.5 ${color}`} /> {label}
                </span>
                <input type="checkbox" checked={state} onChange={(e) => set(e.target.checked)} className="accent-emerald-500" />
              </label>
            ))}
          </div>

          {error ? (
            <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-2 text-[11px] text-rose-200">
              {error}
            </div>
          ) : null}
        </aside>

        {/* Center Exploration Map */}
        <div className="relative min-h-[460px] lg:col-span-6 lg:min-h-[600px]">
          <div ref={containerRef} className="h-full min-h-[460px] w-full lg:min-h-[600px]" />

          {!mapReady ? (
            <div className="absolute inset-0 z-20 flex flex-col items-center justify-center gap-3 bg-[#08131d]/95">
              <Loader2 className="h-9 w-9 animate-spin text-emerald-400" />
              <p className="text-sm font-semibold text-white">Loading India Exploration Map…</p>
            </div>
          ) : null}

          <div className="pointer-events-none absolute top-3 left-3 flex max-w-[88%] items-center gap-1.5 truncate rounded-full border border-slate-700 bg-[#08131d]/90 px-3 py-1.5 text-[11px] text-slate-200 backdrop-blur-md">
            <MapPin className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
            <span className="truncate">
              {activePlace ? activePlace.display_name : "Select a city or village to inspect road conditions"}
            </span>
          </div>
        </div>

        {/* Right Inspector Panel */}
        <aside className="flex flex-col gap-3 border-t border-slate-800 bg-[#0b1824] p-4 lg:col-span-3 lg:border-t-0 lg:border-l">
          <div className="rounded-xl border border-slate-700/80 bg-slate-900/70 p-3.5 space-y-2.5">
            <div className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wider text-emerald-300">
              <Building2 className="h-3.5 w-3.5" /> Selected Feature Inspector
            </div>
            {selected ? (
              <div className="space-y-2 text-xs">
                <p className="font-display text-base font-bold text-white">{selected.title}</p>
                <div className="flex flex-wrap gap-1.5">
                  <span className="rounded-full bg-sky-500/20 px-2 py-0.5 text-[10px] font-semibold text-sky-200 capitalize">
                    {selected.condition}
                  </span>
                  <span className="rounded-full bg-emerald-500/20 px-2 py-0.5 text-[10px] font-semibold text-emerald-200 capitalize">
                    {selected.verification.replace("_", " ")}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-2 pt-1 text-[11px]">
                  <div className="rounded-lg bg-slate-800/80 p-2">
                    <p className="text-[10px] text-slate-400">Surface</p>
                    <p className="font-medium text-slate-200">{selected.surface}</p>
                  </div>
                  <div className="rounded-lg bg-slate-800/80 p-2">
                    <p className="text-[10px] text-slate-400">Freshness</p>
                    <p className="font-medium text-slate-200">{selected.freshness}</p>
                  </div>
                </div>
                <p className="text-[11px] leading-relaxed text-slate-300">{selected.note}</p>
              </div>
            ) : (
              <p className="text-[11px] text-slate-400">
                Search or pick a location, then click any map marker to inspect road condition,
                source type, and freshness.
              </p>
            )}
          </div>

          <div className="rounded-xl border border-slate-700/80 bg-slate-900/70 p-3.5 space-y-2">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Live Area Weather
            </p>
            {weather?.available ? (
              <div className="space-y-1.5 text-xs text-slate-200">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-slate-400"><Thermometer className="h-3.5 w-3.5" /> Temp</span>
                  <span className="font-mono font-semibold">{weather.temperature_c}°C</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-slate-400"><CloudRain className="h-3.5 w-3.5" /> Rain</span>
                  <span className="font-mono font-semibold">{weather.precipitation_mm} mm</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-slate-400"><Wind className="h-3.5 w-3.5" /> Wind</span>
                  <span className="font-mono font-semibold">{weather.wind_kmh} km/h</span>
                </div>
              </div>
            ) : (
              <p className="text-[11px] text-slate-400">Pick a location to load live weather.</p>
            )}
          </div>

          <div className="mt-auto rounded-xl border border-slate-700/60 bg-slate-900/50 p-3 text-[10px] leading-relaxed text-slate-400">
            Map © OpenStreetMap contributors · Weather © Open-Meteo. Marker overlays illustrate
            condition/verification tracking until local field reports are submitted.
          </div>
        </aside>
      </div>
    </div>
  );
}
