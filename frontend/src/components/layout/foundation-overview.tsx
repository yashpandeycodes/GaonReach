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
      <PageHeader
        eyebrow="GaonReach · Command Center"
        title="National Rural Reachability Overview"
        description="Live operational snapshot connected directly to Supabase PostgreSQL, OpenStreetMap routing, Open-Meteo weather, and AI passability intelligence."
        actions={
          <div className="flex items-center gap-2">
            <Badge variant={error ? "danger" : "emerald"} className="h-8 gap-1.5 rounded-md px-2.5 text-xs font-medium">
              <Database className="h-3.5 w-3.5" />
              {error ? "Backend Unreachable" : "Live Database Connected"}
            </Badge>
            <Button variant="outline" size="sm" onClick={() => void loadSummary()} disabled={loading} className="h-8 gap-1.5 cursor-pointer">
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </Button>
          </div>
        }
      />

      {loading && !summary ? (
        <div className="flex items-center justify-center rounded-xl border border-[var(--gr-border)] bg-[var(--gr-surface)] py-12 text-sm text-[var(--gr-text-muted)]">
          <Loader2 className="mr-2 h-5 w-5 animate-spin text-emerald-600" />
          Loading live operational metrics…
        </div>
      ) : t ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatTile icon={<MapPin className="h-4 w-4 text-emerald-600" />} label="Monitored Villages" value={t.villages} sub="Live in Supabase PostGIS" />
          <StatTile icon={<Route className="h-4 w-4 text-sky-600" />} label="Road Segments" value={t.road_segments} sub={`${t.flood_prone_segments} flood-prone · ${t.bridges} bridges`} />
          <StatTile icon={<Activity className="h-4 w-4 text-indigo-600" />} label="Total Reports" value={t.reports} sub={`${t.pending_reports} pending verification`} />
          <StatTile icon={<CheckCircle2 className="h-4 w-4 text-emerald-600" />} label="Verified Reports" value={t.verified_reports} sub={`${t.facilities} essential facilities`} />
        </div>
      ) : null}

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {WORKSPACES.map((w) => {
          const Icon = w.icon;
          return (
            <Link key={w.href} href={w.href} className="group block">
              <Card className="h-full transition hover:border-emerald-400 hover:shadow-md">
                <CardHeader>
                  <div className="mb-2 inline-flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
                    <Icon className="h-4.5 w-4.5" />
                  </div>
                  <CardTitle className="flex items-center justify-between text-base">
                    {w.title}
                    <ArrowRight className="h-4 w-4 text-slate-400 transition group-hover:translate-x-0.5 group-hover:text-emerald-600" />
                  </CardTitle>
                  <CardDescription className="text-xs leading-relaxed">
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
    <Card>
      <CardContent className="p-4 space-y-1.5">
        <div className="flex items-center justify-between text-xs text-[var(--gr-text-muted)]">
          <span className="font-medium">{label}</span>
          {icon}
        </div>
        <p className="font-mono text-3xl font-extrabold text-[var(--gr-text)]">{value}</p>
        <p className="text-[11px] text-[var(--gr-text-muted)]">{sub}</p>
      </CardContent>
    </Card>
  );
}
