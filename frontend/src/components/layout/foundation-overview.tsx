"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Ambulance,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  CloudRain,
  Database,
  FileText,
  Loader2,
  MapPin,
  RefreshCw,
  Route,
  ShieldCheck,
} from "lucide-react";
import { API_CONFIG } from "@/services/api-client";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface LiveSummary {
  totals: {
    villages: number;
    road_segments: number;
    flood_prone_segments: number;
    bridges: number;
    facilities: number;
    reports: number;
    pending_reports: number;
    verified_reports: number;
  };
  generated_at: string;
}

const WORKSPACES = [
  {
    href: "/emergency",
    title: "Emergency Route Intelligence",
    desc: "Pan-India OSRM routing with real bypass detours, vehicle passability, road restrictions, and evidence uncertainty.",
    icon: Ambulance,
  },
  {
    href: "/reports",
    title: "Citizen Road Reports",
    desc: "Submit and browse live road-condition reports persisted in Supabase PostgreSQL & PostGIS.",
    icon: FileText,
  },
  {
    href: "/verification",
    title: "Verification Queue",
    desc: "Review, verify, dispute, or reject community submissions with instant database persistence.",
    icon: ShieldCheck,
  },
  {
    href: "/analytics",
    title: "Road Intelligence Analytics",
    desc: "Live condition distributions, surface breakdowns, and daily report trends from PostgreSQL.",
    icon: BarChart3,
  },
  {
    href: "/monsoon",
    title: "Monsoon Simulator",
    desc: "Test rainfall intensity and bridge-closure scenarios across villages with flood-zone overlays.",
    icon: CloudRain,
  },
  {
    href: "/live-map",
    title: "Live India Explore Map",
    desc: "Explore India's mapped road network, live Open-Meteo weather, and monitoring layers.",
    icon: MapPin,
  },
] as const;

export function FoundationOverview() {
  const [summary, setSummary] = useState<LiveSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const baseUrl = API_CONFIG.baseURL.replace(/\/$/, "");

  const loadSummary = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch(`${baseUrl}/live-analytics/summary`, { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const json = await resp.json();
      setSummary(json.data as LiveSummary);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backend unreachable.");
    } finally {
      setLoading(false);
    }
  }, [baseUrl]);

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  const t = summary?.totals;

  return (
    <div className="space-y-6">
      <header className="flex flex-col gap-4 border-b border-[var(--gr-border)]/80 pb-5 lg:flex-row lg:items-end lg:justify-between">
        <div className="max-w-2xl space-y-2">
          <div className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-[var(--gr-emerald-600)]">
            <span className="h-1.5 w-1.5 rounded-full bg-[var(--gr-emerald-500)]" />
            GaonReach · Command Center
          </div>
          <h1 className="font-display text-2xl font-bold leading-[1.15] tracking-[-0.025em] text-[var(--gr-navy-900)] sm:text-[32px]">
            National Rural Reachability Overview
          </h1>
          <p className="text-[13.5px] leading-relaxed text-[var(--gr-text-secondary)]">
            Live operational snapshot connected directly to{" "}
            <span className="font-medium text-[var(--gr-navy-900)]">Supabase PostgreSQL</span>,{" "}
            <span className="font-medium text-[var(--gr-navy-900)]">OpenStreetMap</span> routing,{" "}
            <span className="font-medium text-[var(--gr-navy-900)]">Open-Meteo</span> weather, and AI passability intelligence.
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          <Badge variant={error ? "danger" : "emerald"} className="h-8 gap-1.5 rounded-md px-2.5 text-xs font-medium">
            <Database className="h-3.5 w-3.5" />
            {error ? "Backend Unreachable" : "Live Database Connected"}
          </Badge>
          <Button variant="outline" size="sm" onClick={() => void loadSummary()} disabled={loading} className="h-8 gap-1.5 cursor-pointer">
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
        </div>
      </header>

      {loading && !summary ? (
        <div className="flex items-center justify-center rounded-xl border border-[var(--gr-border)] bg-[var(--gr-surface)] py-12 text-sm text-[var(--gr-text-muted)]">
          <Loader2 className="mr-2 h-5 w-5 animate-spin text-emerald-600" />
          Loading live operational metrics…
        </div>
      ) : t ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatTile icon={<MapPin className="h-4 w-4 text-emerald-600" />} label="Monitored Villages" value={t.villages} sub="Live in Supabase PostGIS" />
          <StatTile icon={<Route className="h-4 w-4 text-sky-600" />} label="Road Segments" value={t.road_segments} sub={`${t.flood_prone_segments} flood-prone · ${t.bridges} ${t.bridges === 1 ? "bridge" : "bridges"}`} />
          <StatTile icon={<Activity className="h-4 w-4 text-indigo-600" />} label="Total Reports" value={t.reports} sub={`${t.pending_reports} pending verification`} />
          <StatTile icon={<CheckCircle2 className="h-4 w-4 text-emerald-600" />} label="Verified Reports" value={t.verified_reports} sub={`${t.facilities} essential facilities`} />
        </div>
      ) : null}

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {WORKSPACES.map((w) => {
          const Icon = w.icon;
          return (
            <Link key={w.href} href={w.href} className="group block">
              <Card className="relative h-full overflow-hidden border-[var(--gr-border)] bg-white shadow-[var(--gr-shadow-xs)] transition-all duration-200 hover:-translate-y-0.5 hover:border-emerald-400/70 hover:shadow-[var(--gr-shadow-md)]">
                <div
                  aria-hidden="true"
                  className="h-[2px] w-full bg-[linear-gradient(90deg,var(--gr-navy-700)_0%,var(--gr-emerald-500)_100%)] opacity-0 transition-opacity duration-200 group-hover:opacity-100"
                />
                <CardHeader className="space-y-2.5 p-5">
                  <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-emerald-200/70 bg-emerald-50 text-emerald-700 transition-colors group-hover:border-emerald-300 group-hover:bg-emerald-100/70">
                    <Icon className="h-4.5 w-4.5" />
                  </div>
                  <CardTitle className="flex items-center justify-between font-display text-[15.5px] font-semibold tracking-tight text-[var(--gr-navy-900)]">
                    {w.title}
                    <ArrowRight className="h-4 w-4 shrink-0 text-slate-400 transition-all duration-200 group-hover:translate-x-1 group-hover:text-emerald-600" />
                  </CardTitle>
                  <CardDescription className="text-xs leading-relaxed text-[var(--gr-text-secondary)]">
                    {w.desc}
                  </CardDescription>
                </CardHeader>
              </Card>
            </Link>
          );
        })}
      </div>
    </div>
  );
}

function StatTile({
  icon,
  label,
  value,
  sub,
}: {
  icon: React.ReactNode;
  label: string;
  value: number;
  sub: string;
}) {
  return (
    <Card className="border-[var(--gr-border)] bg-white shadow-[var(--gr-shadow-xs)] transition-all duration-200 hover:border-[var(--gr-border-strong)] hover:shadow-[var(--gr-shadow-sm)]">
      <CardContent className="space-y-2 p-4 sm:p-5">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
            {label}
          </span>
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[var(--gr-surface-muted)]">
            {icon}
          </span>
        </div>
        <p className="font-display text-3xl font-bold tracking-tight tabular-nums text-[var(--gr-navy-900)]">
          {value}
        </p>
        <p className="text-[11.5px] text-[var(--gr-text-muted)]">{sub}</p>
      </CardContent>
    </Card>
  );
}
