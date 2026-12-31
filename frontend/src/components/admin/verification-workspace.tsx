"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Clock,
  Database,
  Loader2,
  Lock,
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
  photo_url?: string | null;
}

const SESSION_TOKEN_KEY = "gaonreach_access_token";

function labelize(s: string) {
  return s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function VerificationWorkspace() {
  const [reports, setReports] = useState<LiveReport[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [authRequired, setAuthRequired] = useState(false);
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
    const token =
      typeof window !== "undefined" ? window.sessionStorage.getItem(SESSION_TOKEN_KEY) : null;

    if (!token) {
      setAuthRequired(true);
      setError("Administrator sign-in required to verify, dispute, or reject reports.");
      return;
    }

    setBusyId(id);
    setError(null);
    setAuthRequired(false);
    try {
      const resp = await fetch(`${baseUrl}/live-reports/${id}/verify`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ decision }),
      });
      if (resp.status === 401 || resp.status === 403) {
        setAuthRequired(true);
        throw new Error(
          resp.status === 401
            ? "Valid Administrator session token required (HTTP 401)."
            : "Only active Panchayat Administrators can verify reports (HTTP 403).",
        );
      }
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
      <header className="flex flex-col gap-4 border-b border-[var(--gr-border)]/80 pb-5 lg:flex-row lg:items-end lg:justify-between">
        <div className="max-w-2xl space-y-2">
          <div className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-[var(--gr-emerald-600)]">
            <span className="h-1.5 w-1.5 rounded-full bg-[var(--gr-emerald-500)]" />
            Panchayat Admin · JWT Protected Queue
          </div>
          <h1 className="font-display text-2xl font-bold leading-[1.15] tracking-[-0.025em] text-[var(--gr-navy-900)] sm:text-[32px]">
            Field Verification Queue
          </h1>
          <p className="text-[13.5px] leading-relaxed text-[var(--gr-text-secondary)]">
            Inspect citizen-submitted road photographs and descriptions directly from{" "}
            <span className="font-medium text-[var(--gr-navy-900)]">Supabase PostgreSQL</span>. Verification actions require an active Administrator JWT.
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          <Badge variant={error && !authRequired ? "danger" : "emerald"} className="h-8 gap-1.5 rounded-md px-2.5 text-xs font-medium">
            <Database className="h-3.5 w-3.5" />
            {error && !authRequired ? "Backend Unreachable" : "Live Database · Auth Protected"}
          </Badge>
          <Button variant="outline" size="sm" onClick={() => void loadReports()} disabled={loading} className="h-8 gap-1.5 cursor-pointer">
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
        </div>
      </header>

      <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50/80 px-4 py-3 text-xs text-amber-900">
        <Lock className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
        <p>
          <strong>Verification access notice:</strong> Only authorized{" "}
          <strong>Panchayat Administrators</strong> can verify, dispute, or reject reports.
          Citizens and Emergency Responders have read-only access to this queue.
        </p>
      </div>

      {error ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
          <span className="inline-flex items-center gap-2">
            {authRequired ? (
              <Lock className="h-4 w-4 shrink-0" />
            ) : (
              <AlertTriangle className="h-4 w-4 shrink-0" />
            )}
            <span>{error}</span>
          </span>
          {authRequired ? (
            <Link
              href="/login"
              className="rounded-md bg-rose-700 px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-rose-600"
            >
              Sign in as Administrator
            </Link>
          ) : null}
        </div>
      ) : null}

      <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        {(
          [
            {
              key: "all",
              label: "Total Reports",
              value: counts.all,
              hint: "All community submissions",
              dot: "bg-[var(--gr-navy-700)]",
              iconBg: "bg-[var(--gr-surface-muted)] text-[var(--gr-navy-700)]",
              icon: Database,
            },
            {
              key: "pending",
              label: "Pending Review",
              value: counts.pending,
              hint: "Awaiting admin decision",
              dot: "bg-amber-500",
              iconBg: "bg-amber-50 text-amber-600",
              icon: AlertTriangle,
            },
            {
              key: "verified",
              label: "Verified",
              value: counts.verified,
              hint: "Confirmed in database",
              dot: "bg-emerald-500",
              iconBg: "bg-emerald-50 text-emerald-600",
              icon: CheckCircle2,
            },
            {
              key: "rejected",
              label: "Disputed / Rejected",
              value: counts.rejected,
              hint: "Flagged or declined",
              dot: "bg-rose-500",
              iconBg: "bg-rose-50 text-rose-600",
              icon: XCircle,
            },
          ] as const
        ).map((tile) => {
          const Icon = tile.icon;
          const isActive = filter === tile.key;
          return (
            <button
              key={tile.key}
              type="button"
              onClick={() => setFilter(tile.key)}
              className={`group relative overflow-hidden rounded-xl border bg-white px-3.5 py-3 text-left shadow-[var(--gr-shadow-xs)] transition-all cursor-pointer ${
                isActive
                  ? "border-emerald-500/60 ring-1 ring-inset ring-emerald-500/20 shadow-[var(--gr-shadow-sm)]"
                  : "border-[var(--gr-border)] hover:-translate-y-0.5 hover:border-[var(--gr-border-strong)] hover:shadow-[var(--gr-shadow-sm)]"
              }`}
            >
              {isActive ? (
                <span
                  aria-hidden="true"
                  className="absolute inset-x-0 top-0 h-[2px] bg-[linear-gradient(90deg,var(--gr-navy-700)_0%,var(--gr-emerald-500)_100%)]"
                />
              ) : null}
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex min-w-0 items-center gap-1.5 text-[10.5px] font-semibold uppercase leading-none tracking-wider text-[var(--gr-text-muted)]">
                  <span aria-hidden="true" className={`h-1.5 w-1.5 shrink-0 rounded-full ${tile.dot}`} />
                  <span className="truncate">{tile.label}</span>
                </span>
                <span className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-md ${tile.iconBg}`}>
                  <Icon className="h-3.5 w-3.5" />
                </span>
              </div>
              <p className="mt-1.5 font-display text-2xl font-bold leading-none tracking-tight tabular-nums text-[var(--gr-navy-900)]">
                {tile.value}
              </p>
              <div className="mt-1 flex items-center justify-between gap-2">
                <span className="text-[10.5px] text-[var(--gr-text-muted)]">{tile.hint}</span>
                {isActive ? (
                  <span className="text-[10px] font-semibold uppercase tracking-wide text-emerald-600">
                    Active
                  </span>
                ) : null}
              </div>
            </button>
          );
        })}
      </div>

      <Card className="overflow-hidden border-[var(--gr-border)] bg-white shadow-[var(--gr-shadow-xs)]">
        <CardHeader className="border-b border-[var(--gr-border)]/70 pb-4">
          <CardTitle className="flex items-center gap-2 text-[15.5px] font-semibold tracking-tight text-[var(--gr-navy-900)]">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg border border-emerald-200/80 bg-emerald-50 text-emerald-700">
              <ShieldCheck className="h-4 w-4" />
            </span>
            Reports Queue
            <span className="rounded-md bg-[var(--gr-surface-muted)] px-1.5 py-0.5 font-mono text-[11px] font-medium text-[var(--gr-text-secondary)]">
              {visible.length}
            </span>
          </CardTitle>
          <CardDescription className="text-xs text-[var(--gr-text-muted)]">
            Citizens cannot verify their own reports — every decision requires a verified Administrator JWT token.
          </CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          {loading && reports.length === 0 ? (
            <div className="flex items-center justify-center py-12 text-sm text-[var(--gr-text-muted)]">
              <Loader2 className="mr-2 h-5 w-5 animate-spin text-emerald-600" />
              Loading live verification queue…
            </div>
          ) : visible.length === 0 ? (
            <p className="py-12 text-center text-sm text-[var(--gr-text-muted)]">
              No reports match this filter.
            </p>
          ) : (
            <div className="divide-y divide-[var(--gr-border)]/70">
              {visible.map((r) => {
                const isBusy = busyId === r.id;
                return (
                  <div
                    key={r.id}
                    className="flex flex-col gap-4 px-5 py-4 transition-colors hover:bg-[var(--gr-bg)]/60 md:flex-row md:items-center md:justify-between"
                  >
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-start">
                    {r.photo_url ? (
                      <a
                        href={`${baseUrl}${r.photo_url}`}
                        target="_blank"
                        rel="noreferrer"
                        className="shrink-0"
                        title="Open full-size road photo"
                      >
                        <img
                          src={`${baseUrl}${r.photo_url}`}
                          alt={`Submitted road photo for ${r.village_name}`}
                          onError={(e) => {
                            e.currentTarget.style.display = "none";
                          }}
                          className="h-24 w-36 rounded-lg border border-[var(--gr-border)] object-cover transition hover:opacity-90"
                        />
                      </a>
                    ) : (
                      <div className="flex h-24 w-36 shrink-0 flex-col items-center justify-center gap-1 rounded-lg border border-dashed border-[var(--gr-border-strong)] bg-[var(--gr-surface)] text-[10px] text-[var(--gr-text-muted)]">
                        <Camera className="h-4 w-4 opacity-50" />
                        No photo attached
                      </div>
                    )}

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
            })}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
