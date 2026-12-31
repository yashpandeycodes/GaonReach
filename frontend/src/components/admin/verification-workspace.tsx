"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Database,
  Loader2,
  MapPin,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { API_CONFIG } from "@/services/api-client";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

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

function labelize(s: string) {
  return s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function VerificationWorkspace() {
  const [reports, setReports] = useState<LiveReport[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | "pending" | "verified" | "rejected">("all");
  const [busyId, setBusyId] = useState<string | null>(null);

  const baseUrl = API_CONFIG.baseURL.replace(/\/$/, "");

  const loadReports = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch(`${baseUrl}/live-reports`, { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const json = await resp.json();
      setReports((json.data?.reports ?? []) as LiveReport[]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load verification queue.");
    } finally {
      setLoading(false);
    }
  }, [baseUrl]);

  useEffect(() => {
    void loadReports();
  }, [loadReports]);

  const handleDecision = async (id: string, decision: "verify" | "dispute" | "reject") => {
    setBusyId(id);
    setError(null);
    try {
      const resp = await fetch(`${baseUrl}/live-reports/${id}/verify`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision }),
      });
      if (!resp.ok) throw new Error(`Verification failed (HTTP ${resp.status}).`);
      await loadReports();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update report.");
    } finally {
      setBusyId(null);
    }
  };

  const counts = useMemo(() => {
    return {
      all: reports.length,
      pending: reports.filter((r) => ["submitted", "pending_verification", "ai_analyzing"].includes(r.workflow_status)).length,
      verified: reports.filter((r) => r.workflow_status === "verified").length,
      rejected: reports.filter((r) => r.workflow_status === "rejected" || r.workflow_status === "disputed").length,
    };
  }, [reports]);

  const visible = useMemo(() => {
    if (filter === "pending") {
      return reports.filter((r) => ["submitted", "pending_verification", "ai_analyzing"].includes(r.workflow_status));
    }
    if (filter === "verified") {
      return reports.filter((r) => r.workflow_status === "verified");
    }
    if (filter === "rejected") {
      return reports.filter((r) => r.workflow_status === "rejected" || r.workflow_status === "disputed");
    }
    return reports;
  }, [reports, filter]);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Panchayat Admin · Live Queue"
        title="Field Verification Queue"
        description="Review citizen-submitted road reports directly from Supabase PostgreSQL. Approving a report updates live analytics and strengthens routing confidence."
        actions={
          <div className="flex items-center gap-2">
            <Badge variant={error ? "danger" : "emerald"} className="h-8 gap-1.5 rounded-md px-2.5 text-xs font-medium">
              <Database className="h-3.5 w-3.5" />
              {error ? "Backend Unreachable" : "Live Database Connected"}
            </Badge>
            <Button variant="outline" size="sm" onClick={() => void loadReports()} disabled={loading} className="h-8 gap-1.5 cursor-pointer">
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

      <div className="grid gap-3 sm:grid-cols-4">
        {(
          [
            ["all", "Total Reports", counts.all],
            ["pending", "Pending Review", counts.pending],
            ["verified", "Verified", counts.verified],
            ["rejected", "Disputed / Rejected", counts.rejected],
          ] as const
        ).map(([key, label, value]) => (
          <button
            key={key}
            type="button"
            onClick={() => setFilter(key)}
            className={`rounded-xl border p-4 text-left transition cursor-pointer ${
              filter === key
                ? "border-emerald-600 bg-emerald-50/70 shadow-xs"
                : "border-[var(--gr-border)] bg-[var(--gr-surface)] hover:border-emerald-300"
            }`}
          >
            <p className="text-xs font-medium text-[var(--gr-text-muted)]">{label}</p>
            <p className="mt-1 font-mono text-2xl font-extrabold text-[var(--gr-text)]">{value}</p>
          </button>
        ))}
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <ShieldCheck className="h-4 w-4 text-emerald-600" />
            Reports Queue ({visible.length})
          </CardTitle>
          <CardDescription>
            Every action persists immediately to the Supabase <code>reports</code> table.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {loading && reports.length === 0 ? (
            <div className="flex items-center justify-center py-12 text-sm text-[var(--gr-text-muted)]">
              <Loader2 className="mr-2 h-5 w-5 animate-spin text-emerald-600" />
              Loading live verification queue…
            </div>
          ) : visible.length === 0 ? (
            <p className="py-10 text-center text-sm text-[var(--gr-text-muted)]">
              No reports match this filter.
            </p>
          ) : (
            visible.map((r) => {
              const isBusy = busyId === r.id;
              return (
                <div
                  key={r.id}
                  className="flex flex-col gap-3 rounded-xl border border-[var(--gr-border)] bg-[var(--gr-surface-muted)]/40 p-4 md:flex-row md:items-center md:justify-between"
                >
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant={r.issue_category === "waterlogging" || r.issue_category === "obstruction" ? "danger" : r.issue_category === "normal" ? "emerald" : "warning"}>
                        {labelize(r.issue_category)}
                      </Badge>
                      <span className="text-xs font-bold text-[var(--gr-text)]">
                        {r.village_name}, {r.village_state}
                      </span>
                      <Badge
                        variant={
                          r.verification_status === "confirmed"
                            ? "emerald"
                            : r.verification_status === "rejected"
                              ? "danger"
                              : r.verification_status === "disputed"
                                ? "warning"
                                : "info"
                        }
                      >
                        {labelize(r.verification_status)}
                      </Badge>
                    </div>
                    <p className="text-xs leading-relaxed text-[var(--gr-text-secondary)]">
                      {r.description}
                    </p>
                    <div className="flex flex-wrap items-center gap-3 text-[11px] text-[var(--gr-text-muted)]">
                      {r.landmark_text ? (
                        <span className="inline-flex items-center gap-1">
                          <MapPin className="h-3 w-3" /> {r.landmark_text}
                        </span>
                      ) : null}
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3 w-3" />
                        {r.observed_at ? new Date(r.observed_at).toLocaleString() : "—"}
                      </span>
                    </div>
                  </div>

                  <div className="flex shrink-0 flex-wrap gap-2">
                    <Button
                      size="sm"
                      disabled={isBusy || r.workflow_status === "verified"}
                      onClick={() => void handleDecision(r.id, "verify")}
                      className="gap-1.5 bg-emerald-600 text-white hover:bg-emerald-500 cursor-pointer"
                    >
                      {isBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
                      Verify
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={isBusy || r.workflow_status === "disputed"}
                      onClick={() => void handleDecision(r.id, "dispute")}
                      className="gap-1.5 cursor-pointer"
                    >
                      <AlertTriangle className="h-3.5 w-3.5 text-amber-600" />
                      Dispute
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={isBusy || r.workflow_status === "rejected"}
                      onClick={() => void handleDecision(r.id, "reject")}
                      className="gap-1.5 cursor-pointer"
                    >
                      <XCircle className="h-3.5 w-3.5 text-rose-600" />
                      Reject
                    </Button>
                  </div>
                </div>
              );
            })
          )}
        </CardContent>
      </Card>
    </div>
  );
}
