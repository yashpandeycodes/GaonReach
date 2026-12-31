"use client";

import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Clock,
  Database,
  FilePlus2,
  Loader2,
  LocateFixed,
  MapPin,
  Mic,
  RefreshCw,
  Search,
  Send,
  Sparkles,
  Upload,
} from "lucide-react";
import { API_CONFIG } from "@/services/api-client";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface LiveVillage {
  village_code: string;
  name: string;
  district: string | null;
  state: string;
  lon: number;
  lat: number;
}

interface LiveReport {
  id: string;
  village_code: string;
  village_name: string;
  village_state: string;
  issue_category: string;
  description: string;
  landmark_text: string | null;
  workflow_status: string;
  verification_status: string;
  observed_at: string | null;
  lon: number;
  lat: number;
  photo_url?: string | null;
}

interface VisionResult {
  status: string;
  detected_conditions: string[];
  severity: string;
  confidence: number | null;
  explanation: string | null;
  warnings: string[];
  uncertainty_level: string;
  model_name: string | null;
  errors: string[];
  photo_filename?: string;
  photo_url?: string;
  photo_mime?: string;
  photo_size_bytes?: number;
}

interface SpeechResult {
  status: string;
  transcript: string;
  language: string;
  confidence: number | null;
  extracted_conditions: string[];
  landmark: string | null;
  severity: string;
  warnings: string[];
  errors: string[];
}

const CATEGORIES = [
  { id: "waterlogging", label: "Waterlogging" },
  { id: "potholes", label: "Potholes" },
  { id: "muddy", label: "Muddy / Slush" },
  { id: "damaged", label: "Damaged Road" },
  { id: "obstruction", label: "Obstruction" },
  { id: "normal", label: "Clear / Normal" },
] as const;

function labelize(s: string) {
  return s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function mapAiConditionToCategory(conds: string[]): string | null {
  for (const c of conds) {
    if (c === "waterlogging") return "waterlogging";
    if (c === "pothole" || c === "potholes") return "potholes";
    if (c === "mud" || c === "muddy") return "muddy";
    if (c === "damaged_surface" || c === "damaged" || c === "erosion") return "damaged";
    if (c === "obstruction" || c === "narrow_passage") return "obstruction";
    if (c === "normal") return "normal";
  }
  return null;
}

export function CitizenReportsWorkspace() {
  const [reports, setReports] = useState<LiveReport[]>([]);
  const [villages, setVillages] = useState<LiveVillage[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [villageCode, setVillageCode] = useState("V-002");
  const [category, setCategory] = useState("waterlogging");
  const [landmark, setLandmark] = useState("");
  const [description, setDescription] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Live Gemini Vision state
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const [photoPreview, setPhotoPreview] = useState<string | null>(null);
  const [analyzingPhoto, setAnalyzingPhoto] = useState(false);
  const [visionResult, setVisionResult] = useState<VisionResult | null>(null);

  // Live Gemini Speech state
  const [audioFile, setAudioFile] = useState<File | null>(null);
  const [transcribing, setTranscribing] = useState(false);
  const [speechResult, setSpeechResult] = useState<SpeechResult | null>(null);

  // Pan-India village search + GPS state
  const [placeQuery, setPlaceQuery] = useState("");
  const [placeResults, setPlaceResults] = useState<Array<{ display_name: string; lat: number; lon: number }>>([]);
  const [searchingPlace, setSearchingPlace] = useState(false);
  const [customLocation, setCustomLocation] = useState<{
    name: string;
    state: string;
    lat: number;
    lon: number;
    source: "search" | "gps";
  } | null>(null);
  const [locatingGps, setLocatingGps] = useState(false);

  const baseUrl = API_CONFIG.baseURL.replace(/\/$/, "");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch(`${baseUrl}/live-reports`, { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const json = await resp.json();
      setReports((json.data?.reports ?? []) as LiveReport[]);
      const vlist = (json.data?.villages ?? []) as LiveVillage[];
      setVillages(vlist);
      if (vlist.length > 0 && !vlist.some((v) => v.village_code === villageCode)) {
        setVillageCode(vlist[0].village_code);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load live reports.");
    } finally {
      setLoading(false);
    }
  }, [baseUrl, villageCode]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handlePhotoSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] ?? null;
    setPhotoFile(file);
    setVisionResult(null);
    if (file) {
      setPhotoPreview(URL.createObjectURL(file));
    } else {
      setPhotoPreview(null);
    }
  };

  const handleAnalyzePhoto = async () => {
    if (!photoFile) return;
    setAnalyzingPhoto(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("file", photoFile);
      const resp = await fetch(`${baseUrl}/live-ai/analyze-image`, {
        method: "POST",
        body: fd,
      });
      if (!resp.ok) {
        const txt = await resp.text();
        throw new Error(`Vision API failed (HTTP ${resp.status}): ${txt}`);
      }
      const json = await resp.json();
      const res = json.data as VisionResult;
      setVisionResult(res);
      const mapped = mapAiConditionToCategory(res.detected_conditions);
      if (mapped) setCategory(mapped);
      if (res.explanation && !description.trim()) {
        setDescription(`[AI Vision observation] ${res.explanation}`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "AI photo analysis failed.");
    } finally {
      setAnalyzingPhoto(false);
    }
  };

  const handleTranscribeAudio = async () => {
    if (!audioFile) return;
    setTranscribing(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("file", audioFile);
      const resp = await fetch(`${baseUrl}/live-ai/transcribe-audio`, {
        method: "POST",
        body: fd,
      });
      if (!resp.ok) {
        const txt = await resp.text();
        throw new Error(`Speech API failed (HTTP ${resp.status}): ${txt}`);
      }
      const json = await resp.json();
      const res = json.data as SpeechResult;
      setSpeechResult(res);
      if (res.transcript) {
        setDescription(res.transcript);
      }
      if (res.landmark && !landmark.trim()) {
        setLandmark(res.landmark);
      }
      const mapped = mapAiConditionToCategory(res.extracted_conditions);
      if (mapped) setCategory(mapped);
    } catch (err) {
      setError(err instanceof Error ? err.message : "AI voice transcription failed.");
    } finally {
      setTranscribing(false);
    }
  };

  const handleSearchVillage = async () => {
    if (placeQuery.trim().length < 2) return;
    setSearchingPlace(true);
    setError(null);
    try {
      const resp = await fetch(`${baseUrl}/live-map/search?q=${encodeURIComponent(placeQuery.trim())}`);
      if (!resp.ok) throw new Error(`Village search failed (HTTP ${resp.status}).`);
      const json = await resp.json();
      setPlaceResults((json.data ?? []) as Array<{ display_name: string; lat: number; lon: number }>);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Village search failed.");
    } finally {
      setSearchingPlace(false);
    }
  };

  const handleUseGps = () => {
    if (!navigator.geolocation) {
      setError("GPS geolocation is not supported in this browser.");
      return;
    }
    setLocatingGps(true);
    setError(null);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const lat = Number(pos.coords.latitude.toFixed(5));
        const lon = Number(pos.coords.longitude.toFixed(5));
        setCustomLocation({
          name: `GPS Field Point (${lat.toFixed(3)}, ${lon.toFixed(3)})`,
          state: "India",
          lat,
          lon,
          source: "gps",
        });
        setLocatingGps(false);
      },
      (geoErr) => {
        setError(`Could not read GPS location: ${geoErr.message}`);
        setLocatingGps(false);
      },
      { enableHighAccuracy: true, timeout: 10000 },
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (description.trim().length < 5) {
      setError("Please describe the road condition (at least 5 characters).");
      return;
    }
    setSubmitting(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const bodyPayload: Record<string, unknown> = {
        village_code: villageCode,
        issue_category: category,
        landmark_text: landmark.trim() || undefined,
        description: description.trim(),
      };
      if (customLocation) {
        bodyPayload.new_village_name = customLocation.name;
        bodyPayload.new_village_state = customLocation.state;
        bodyPayload.lat = customLocation.lat;
        bodyPayload.lon = customLocation.lon;
      }
      if (visionResult?.photo_filename) {
        bodyPayload.photo_filename = visionResult.photo_filename;
        bodyPayload.photo_mime = visionResult.photo_mime ?? "image/jpeg";
        bodyPayload.photo_size_bytes = visionResult.photo_size_bytes ?? 1;
      }
      const resp = await fetch(`${baseUrl}/live-reports`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(bodyPayload),
      });
      if (!resp.ok) throw new Error(`Submit failed (HTTP ${resp.status}).`);
      const json = await resp.json();
      setLandmark("");
      setDescription("");
      setPhotoFile(null);
      setPhotoPreview(null);
      setVisionResult(null);
      setAudioFile(null);
      setSpeechResult(null);
      setCustomLocation(null);
      setPlaceQuery("");
      setPlaceResults([]);
      setSuccessMsg(
        json.data?.auto_created_village
          ? `New village "${json.data.village_name}" auto-registered in Supabase and report saved live.`
          : "Report saved live to Supabase. It is now visible in Verification and Analytics.",
      );
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit report.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Citizen Intelligence · Live Supabase + Gemini AI"
        title="Citizen Road Reports"
        description="Upload a road photograph or voice note for live Gemini AI analysis, then persist the report directly to Supabase PostgreSQL & PostGIS."
        actions={
          <div className="flex items-center gap-2">
            <Badge variant={error ? "danger" : "emerald"} className="h-8 gap-1.5 rounded-md px-2.5 text-xs font-medium">
              <Database className="h-3.5 w-3.5" />
              {error ? "Check Connection" : "Live DB + Gemini AI"}
            </Badge>
            <Button variant="outline" size="sm" onClick={() => void loadData()} disabled={loading} className="h-8 gap-1.5 cursor-pointer">
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </Button>
          </div>
        }
      />

      {error ? (
        <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}

      {successMsg ? (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{successMsg}</span>
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <FilePlus2 className="h-4 w-4 text-emerald-600" />
              Submit Road Condition Report
            </CardTitle>
            <CardDescription>
              Use <strong>AI Photo Vision</strong> or <strong>Voice Note</strong> to auto-detect conditions, then save to Supabase.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4">
              {/* Road Photo Upload + Live Gemini Vision */}
              <div className="space-y-2.5 rounded-xl border border-dashed border-emerald-300 bg-emerald-50/40 p-3.5">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-xs font-bold text-emerald-900">
                    <Camera className="h-4 w-4 text-emerald-700" />
                    Road Photo (Gemini Vision AI)
                  </span>
                  <span className="text-[10px] font-medium text-emerald-700">JPG / PNG / WEBP</span>
                </div>
                <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-emerald-200 bg-white px-3 py-2 text-xs font-medium text-emerald-800 hover:bg-emerald-50">
                  <Upload className="h-3.5 w-3.5" />
                  {photoFile ? photoFile.name : "Choose road photograph"}
                  <input type="file" accept="image/jpeg,image/png,image/webp" onChange={handlePhotoSelect} className="hidden" />
                </label>
                {photoPreview ? (
                  <img
                    src={photoPreview}
                    alt="Uploaded road preview"
                    className="max-h-40 w-full rounded-lg border border-emerald-200 object-cover"
                  />
                ) : null}
                {photoFile ? (
                  <Button
                    type="button"
                    size="sm"
                    disabled={analyzingPhoto}
                    onClick={() => void handleAnalyzePhoto()}
                    className="w-full gap-1.5 bg-emerald-700 text-white hover:bg-emerald-600 cursor-pointer"
                  >
                    {analyzingPhoto ? (
                      <>
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        Analyzing photo with Gemini Vision…
                      </>
                    ) : (
                      <>
                        <Sparkles className="h-3.5 w-3.5" />
                        Analyze Photo with AI
                      </>
                    )}
                  </Button>
                ) : null}
                {visionResult ? (
                  <div className="space-y-1.5 rounded-lg border border-emerald-300 bg-white p-2.5 text-[11px]">
                    <div className="flex flex-wrap items-center justify-between gap-1">
                      <span className="font-bold text-emerald-900">
                        AI Inference ({visionResult.status})
                      </span>
                      <Badge variant={visionResult.uncertainty_level === "low" ? "emerald" : "warning"}>
                        {visionResult.confidence !== null
                          ? `${Math.round(visionResult.confidence * 100)}% conf`
                          : `${visionResult.uncertainty_level} uncertainty`}
                      </Badge>
                    </div>
                    <p className="text-slate-700">
                      <strong>Detected:</strong>{" "}
                      {visionResult.detected_conditions.map(labelize).join(", ") || "Uncertain"} ·{" "}
                      <strong>Severity:</strong> {labelize(visionResult.severity)}
                    </p>
                    {visionResult.explanation ? (
                      <p className="text-slate-600">{visionResult.explanation}</p>
                    ) : null}
                    {visionResult.errors.length > 0 ? (
                      <p className="text-rose-700">{visionResult.errors.join("; ")}</p>
                    ) : null}
                    <p className="text-[10px] text-slate-400">
                      AI prediction is advisory — human Panchayat verification is still required.
                    </p>
                  </div>
                ) : null}
              </div>

              {/* Voice Report Upload + Live Gemini Speech */}
              <div className="space-y-2 rounded-xl border border-dashed border-sky-300 bg-sky-50/40 p-3.5">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-xs font-bold text-sky-900">
                    <Mic className="h-4 w-4 text-sky-700" />
                    Voice Report (Hindi / English AI)
                  </span>
                  <span className="text-[10px] font-medium text-sky-700">WAV / MP3 / M4A</span>
                </div>
                <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-sky-200 bg-white px-3 py-2 text-xs font-medium text-sky-800 hover:bg-sky-50">
                  <Upload className="h-3.5 w-3.5" />
                  {audioFile ? audioFile.name : "Upload voice recording"}
                  <input
                    type="file"
                    accept="audio/wav,audio/mpeg,audio/mp4,audio/ogg,audio/webm"
                    onChange={(e) => {
                      setAudioFile(e.target.files?.[0] ?? null);
                      setSpeechResult(null);
                    }}
                    className="hidden"
                  />
                </label>
                {audioFile ? (
                  <Button
                    type="button"
                    size="sm"
                    disabled={transcribing}
                    onClick={() => void handleTranscribeAudio()}
                    className="w-full gap-1.5 bg-sky-700 text-white hover:bg-sky-600 cursor-pointer"
                  >
                    {transcribing ? (
                      <>
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        Transcribing speech…
                      </>
                    ) : (
                      <>
                        <Sparkles className="h-3.5 w-3.5" />
                        Transcribe &amp; Extract
                      </>
                    )}
                  </Button>
                ) : null}
                {speechResult ? (
                  <div className="space-y-1 rounded-lg border border-sky-300 bg-white p-2.5 text-[11px]">
                    <p className="font-bold text-sky-900">
                      Transcript ({speechResult.language})
                    </p>
                    <p className="text-slate-700">{speechResult.transcript || "No clear speech detected."}</p>
                    {speechResult.errors.length > 0 ? (
                      <p className="text-rose-700">{speechResult.errors.join("; ")}</p>
                    ) : null}
                  </div>
                ) : null}
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-semibold text-[var(--gr-text-secondary)]">
                    Village / Area (Any Village in India)
                  </label>
                  <button
                    type="button"
                    onClick={handleUseGps}
                    disabled={locatingGps}
                    className="inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-700 hover:underline cursor-pointer"
                  >
                    {locatingGps ? (
                      <Loader2 className="h-3 w-3 animate-spin" />
                    ) : (
                      <LocateFixed className="h-3 w-3" />
                    )}
                    Use My GPS
                  </button>
                </div>

                {/* Search ANY village in India via OpenStreetMap Nominatim */}
                <div className="flex gap-1.5">
                  <div className="relative flex-1">
                    <Search className="pointer-events-none absolute top-2.5 left-2.5 h-3.5 w-3.5 text-slate-400" />
                    <input
                      value={placeQuery}
                      onChange={(e) => setPlaceQuery(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") {
                          e.preventDefault();
                          void handleSearchVillage();
                        }
                      }}
                      placeholder="Search any village in India..."
                      className="h-9 w-full rounded-lg border border-[var(--gr-border)] bg-[var(--gr-surface)] pr-2 pl-8 text-xs focus:border-emerald-500 focus:outline-none"
                    />
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={searchingPlace}
                    onClick={() => void handleSearchVillage()}
                    className="h-9 px-3 text-xs cursor-pointer"
                  >
                    {searchingPlace ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : "Find"}
                  </Button>
                </div>

                {placeResults.length > 0 ? (
                  <div className="max-h-36 space-y-1 overflow-y-auto rounded-lg border border-emerald-200 bg-white p-1.5">
                    {placeResults.map((p) => {
                      const parts = p.display_name.split(",").map((s) => s.trim());
                      const shortName = parts[0] || p.display_name;
                      const stateGuess =
                        parts.length >= 2 && parts[parts.length - 1].toLowerCase() === "india"
                          ? parts[parts.length - 2]
                          : parts[1] ?? "India";
                      return (
                        <button
                          key={`${p.lat}-${p.lon}`}
                          type="button"
                          onClick={() => {
                            setCustomLocation({
                              name: shortName,
                              state: stateGuess,
                              lat: p.lat,
                              lon: p.lon,
                              source: "search",
                            });
                            setPlaceQuery(p.display_name);
                            setPlaceResults([]);
                          }}
                          className="block w-full truncate rounded px-2 py-1.5 text-left text-[11px] text-slate-700 hover:bg-emerald-50 cursor-pointer"
                        >
                          {p.display_name}
                        </button>
                      );
                    })}
                  </div>
                ) : null}

                {customLocation ? (
                  <div className="flex items-center justify-between gap-2 rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-2 text-[11px] text-emerald-900">
                    <span className="truncate">
                      <strong>{customLocation.name}</strong> ({customLocation.lat.toFixed(4)},{" "}
                      {customLocation.lon.toFixed(4)}) ·{" "}
                      {customLocation.source === "gps"
                        ? "Live GPS"
                        : "Auto-registers in Supabase"}
                    </span>
                    <button
                      type="button"
                      onClick={() => setCustomLocation(null)}
                      className="shrink-0 font-bold text-emerald-700 hover:underline cursor-pointer"
                    >
                      Clear
                    </button>
                  </div>
                ) : (
                  <select
                    value={villageCode}
                    onChange={(e) => setVillageCode(e.target.value)}
                    className="h-10 w-full rounded-lg border border-[var(--gr-border)] bg-[var(--gr-surface)] px-3 text-sm focus:border-emerald-500 focus:outline-none"
                  >
                    {villages.map((v) => (
                      <option key={v.village_code} value={v.village_code}>
                        {v.name} — {v.state} ({v.village_code})
                      </option>
                    ))}
                  </select>
                )}
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-[var(--gr-text-secondary)]">
                  Issue Category
                </label>
                <div className="grid grid-cols-2 gap-2">
                  {CATEGORIES.map((c) => (
                    <button
                      key={c.id}
                      type="button"
                      onClick={() => setCategory(c.id)}
                      className={`rounded-lg border px-3 py-2 text-xs font-semibold transition cursor-pointer ${
                        category === c.id
                          ? "border-emerald-600 bg-emerald-50 text-emerald-800"
                          : "border-[var(--gr-border)] bg-[var(--gr-surface)] text-[var(--gr-text-secondary)] hover:border-emerald-300"
                      }`}
                    >
                      {c.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-[var(--gr-text-secondary)]">
                  Nearest Landmark (optional)
                </label>
                <input
                  value={landmark}
                  onChange={(e) => setLandmark(e.target.value)}
                  placeholder="e.g. Primary School, Jharia Crossing"
                  className="h-10 w-full rounded-lg border border-[var(--gr-border)] bg-[var(--gr-surface)] px-3 text-sm focus:border-emerald-500 focus:outline-none"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-[var(--gr-text-secondary)]">
                  Description (Hindi / English / Hinglish)
                </label>
                <textarea
                  rows={3}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Describe road condition, waterlogging, obstruction, or affected vehicles..."
                  className="w-full rounded-lg border border-[var(--gr-border)] bg-[var(--gr-surface)] p-3 text-sm focus:border-emerald-500 focus:outline-none"
                />
              </div>

              <Button type="submit" disabled={submitting} className="w-full gap-2 cursor-pointer">
                {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                {submitting ? "Saving to Supabase…" : "Submit Live Report"}
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card className="lg:col-span-7">
          <CardHeader>
            <CardTitle className="text-base">Live Reports Feed ({reports.length})</CardTitle>
            <CardDescription>
              Most recent citizen submissions stored in Supabase PostgreSQL.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {loading && reports.length === 0 ? (
              <div className="flex items-center justify-center py-12 text-sm text-[var(--gr-text-muted)]">
                <Loader2 className="mr-2 h-5 w-5 animate-spin text-emerald-600" />
                Loading live reports…
              </div>
            ) : reports.length === 0 ? (
              <p className="py-10 text-center text-sm text-[var(--gr-text-muted)]">
                No reports in Supabase yet. Submit your first report on the left.
              </p>
            ) : (
              reports.map((r) => (
                <div
                  key={r.id}
                  className="rounded-xl border border-[var(--gr-border)] bg-[var(--gr-surface-muted)]/40 p-3.5 space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Badge variant={r.issue_category === "waterlogging" || r.issue_category === "obstruction" ? "danger" : r.issue_category === "normal" ? "emerald" : "warning"}>
                        {labelize(r.issue_category)}
                      </Badge>
                      <span className="text-xs font-bold text-[var(--gr-text)]">
                        {r.village_name}, {r.village_state}
                      </span>
                    </div>
                    <Badge
                      variant={
                        r.verification_status === "confirmed"
                          ? "emerald"
                          : r.verification_status === "rejected"
                            ? "danger"
                            : "info"
                      }
                    >
                      {labelize(r.verification_status)}
                    </Badge>
                  </div>
                  <p className="text-xs leading-relaxed text-[var(--gr-text-secondary)]">
                    {r.description}
                  </p>
                  {r.photo_url ? (
                    <a
                      href={`${baseUrl}${r.photo_url}`}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-block"
                    >
                      <img
                        src={`${baseUrl}${r.photo_url}`}
                        alt={`Road condition evidence for ${r.village_name}`}
                        className="mt-1 h-28 w-44 rounded-lg border border-[var(--gr-border)] object-cover transition hover:opacity-90"
                      />
                    </a>
                  ) : null}
                  <div className="flex flex-wrap items-center gap-4 text-[11px] text-[var(--gr-text-muted)]">
                    {r.landmark_text ? (
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="h-3 w-3" /> {r.landmark_text}
                      </span>
                    ) : null}
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3 w-3" />
                      {r.observed_at ? new Date(r.observed_at).toLocaleString() : "—"}
                    </span>
                    <span className="font-mono">
                      {r.lat.toFixed(4)}, {r.lon.toFixed(4)}
                    </span>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
