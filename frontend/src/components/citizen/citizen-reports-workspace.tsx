"use client";

import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Database,
  FilePlus2,
  Loader2,
  MapPin,
  RefreshCw,
  Send,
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
      const resp = await fetch(`${baseUrl}/live-reports`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          village_code: villageCode,
          issue_category: category,
          landmark_text: landmark.trim() || undefined,
          description: description.trim(),
        }),
      });
      if (!resp.ok) throw new Error(`Submit failed (HTTP ${resp.status}).`);
      setLandmark("");
      setDescription("");
      setSuccessMsg("Report saved live to Supabase. It is now visible in Verification and Analytics.");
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
        eyebrow="Citizen Intelligence · Live Supabase"
        title="Citizen Road Reports"
        description="Submit real road-condition reports persisted directly to Supabase PostgreSQL & PostGIS. Verified reports automatically inform analytics and emergency route detours."
        actions={
          <div className="flex items-center gap-2">
            <Badge variant={error ? "danger" : "emerald"} className="h-8 gap-1.5 rounded-md px-2.5 text-xs font-medium">
              <Database className="h-3.5 w-3.5" />
              {error ? "Backend Unreachable" : "Live Database Connected"}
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
              Saved straight into Supabase with status <strong>Pending Verification</strong>.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-[var(--gr-text-secondary)]">
                  Village / Area
                </label>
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
