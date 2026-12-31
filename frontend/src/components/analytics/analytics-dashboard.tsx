"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  Clock,
  Database,
  FileText,
  Loader2,
  MapPin,
  RefreshCw,
  Route,
  Waves,
} from "lucide-react";
import { API_CONFIG } from "@/services/api-client";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";

interface NamedCount {
  name: string;
  value: number;
}

interface VillageRow {
  id: string;
  name: string;
  segment_count: number;
  good_count: number;
  warning_count: number;
  critical_count: number;
  unknown_count: number;
  report_count: number;
}

interface TrendPoint {
  day: string;
  reports: number;
}

interface LiveAnalyticsPayload {
  source: string;
  generated_at: string;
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
  condition_distribution: NamedCount[];
  surface_distribution: NamedCount[];
  report_categories: NamedCount[];
  verification_outcomes: NamedCount[];
  villages: VillageRow[];
  report_trend: TrendPoint[];
}

const TOOLTIP_STYLE = {
  backgroundColor: "#0b1426",
  border: "1px solid #1a2d4f",
  borderRadius: "8px",
  color: "#f8fafc",
  fontSize: "12px",
  padding: "8px 10px",
} as const;

const CONDITION_COLORS: Record<string, string> = {
  normal: "#10b981",
  potholes: "#f59e0b",
  damaged: "#f97316",
  muddy: "#a16207",
  waterlogging: "#ef4444",
  obstruction: "#dc2626",
  unknown: "#64748b",
};

const PALETTE = ["#0ea5e9", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#64748b"];

function formatLabel(raw: string): string {
  return raw.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function AnalyticsDashboard() {
  const [data, setData] = useState<LiveAnalyticsPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const baseUrl = API_CONFIG.baseURL.replace(/\/$/, "");

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch(`${baseUrl}/live-analytics/summary`, {
        cache: "no-store",
      });
      if (!resp.ok) {
        throw new Error(`Analytics API returned HTTP ${resp.status}.`);
      }
      const json = await resp.json();
      setData(json.data as LiveAnalyticsPayload);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to connect to the live analytics backend.",
      );
    } finally {
      setLoading(false);
    }
  }, [baseUrl]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  const totals = data?.totals;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Panchayat Intelligence · Live Analytics"
        title="Road Intelligence Analytics"
        description="Operational metrics, road-condition distributions, and citizen reporting activity queried live from Supabase PostgreSQL & PostGIS."
        actions={
          <div className="flex items-center gap-2">
            <Badge
              variant={error ? "danger" : "emerald"}
              className="h-8 gap-1.5 rounded-md px-2.5 text-xs font-medium"
            >
              <Database className="h-3.5 w-3.5" />
              {error ? "Backend Unreachable" : "Live Database Connected"}
            </Badge>
            <Button
              variant="outline"
              size="sm"
              onClick={() => void loadAnalytics()}
              disabled={loading}
              className="h-8 gap-1.5 cursor-pointer"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </Button>
          </div>
        }
      />

      {error ? (
        <Card className="border-rose-200 bg-rose-50">
          <CardContent className="flex items-center gap-3 py-5 text-sm text-rose-800">
            <AlertTriangle className="h-5 w-5 shrink-0 text-rose-600" />
            <div>
              <p className="font-semibold">Live analytics unavailable</p>
              <p className="text-xs text-rose-700">{error}</p>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {loading && !data ? (
        <div className="flex min-h-[280px] flex-col items-center justify-center gap-3 rounded-xl border border-[var(--gr-border)] bg-[var(--gr-surface)]">
          <Loader2 className="h-7 w-7 animate-spin text-emerald-600" />
          <p className="text-sm text-[var(--gr-text-muted)]">
            Querying live road &amp; report metrics from PostgreSQL…
          </p>
        </div>
      ) : null}

      {data && totals ? (
        <>
          {/* Live KPI Grid */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard
              icon={<MapPin className="h-4 w-4 text-emerald-600" />}
              label="Monitored Villages"
              value={totals.villages}
              hint="Active in PostGIS database"
            />
            <KpiCard
              icon={<Route className="h-4 w-4 text-sky-600" />}
              label="Road Segments"
              value={totals.road_segments}
              hint={`${totals.bridges} bridges · ${totals.facilities} facilities`}
            />
            <KpiCard
              icon={<Waves className="h-4 w-4 text-amber-600" />}
              label="Flood-Prone Segments"
              value={totals.flood_prone_segments}
              hint="Flagged for monsoon priority"
            />
            <KpiCard
              icon={<FileText className="h-4 w-4 text-indigo-600" />}
              label="Citizen Reports"
              value={totals.reports}
              hint={`${totals.pending_reports} pending · ${totals.verified_reports} verified`}
            />
          </div>

          {/* Primary Charts */}
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Road Condition Distribution</CardTitle>
                <CardDescription>
                  Baseline condition status across all mapped segments in Supabase.
                </CardDescription>
              </CardHeader>
              <CardContent className="h-[280px]">
                {data.condition_distribution.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={data.condition_distribution.map((d) => ({
                          name: formatLabel(d.name),
                          raw: d.name,
                          value: d.value,
                        }))}
                        dataKey="value"
                        nameKey="name"
                        cx="50%"
                        cy="50%"
                        innerRadius={58}
                        outerRadius={92}
                        paddingAngle={2}
                      >
                        {data.condition_distribution.map((entry, idx) => (
                          <Cell
                            key={entry.name}
                            fill={CONDITION_COLORS[entry.name] ?? PALETTE[idx % PALETTE.length]}
                          />
                        ))}
                      </Pie>
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Legend />
                    </PieChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState
                    icon={<Route className="h-5 w-5" />}
                    title="No road segments found"
                    description="Seed or import village road segments to view condition distribution."
                  />
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Road Surface Breakdown</CardTitle>
                <CardDescription>
                  Physical surface types stored in `road_segments`.
                </CardDescription>
              </CardHeader>
              <CardContent className="h-[280px]">
                {data.surface_distribution.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={data.surface_distribution.map((d) => ({
                        name: formatLabel(d.name),
                        value: d.value,
                      }))}
                      margin={{ top: 8, right: 16, left: -12, bottom: 8 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Bar dataKey="value" name="Segments" fill="#0ea5e9" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState
                    icon={<Building2 className="h-5 w-5" />}
                    title="No surface data available"
                    description="Surface attributes will appear once road segments are loaded."
                  />
                )}
              </CardContent>
            </Card>
          </div>

          {/* Live Citizen Reports Charts */}
          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle>Citizen Report Trend</CardTitle>
                <CardDescription>
                  Daily submissions recorded in the live `reports` table.
                </CardDescription>
              </CardHeader>
              <CardContent className="h-[260px]">
                {data.report_trend.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={data.report_trend}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="day" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Area
                        type="monotone"
                        dataKey="reports"
                        name="Reports"
                        stroke="#10b981"
                        fill="#10b981"
                        fillOpacity={0.2}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState
                    icon={<Clock className="h-5 w-5" />}
                    title="No citizen reports yet"
                    description="Submit a road condition report from Citizen Reports to populate live trends."
                  />
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Verification Outcomes</CardTitle>
                <CardDescription>
                  Human verification breakdown of submitted reports.
                </CardDescription>
              </CardHeader>
              <CardContent className="h-[260px]">
                {data.verification_outcomes.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={data.verification_outcomes.map((d) => ({
                        name: formatLabel(d.name),
                        value: d.value,
                      }))}
                      layout="vertical"
                      margin={{ top: 4, right: 16, left: 10, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                      <YAxis type="category" dataKey="name" width={110} tick={{ fontSize: 10 }} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Bar dataKey="value" name="Reports" fill="#10b981" radius={[0, 6, 6, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState
                    icon={<CheckCircle2 className="h-5 w-5" />}
                    title="No verifications yet"
                    description="Verified and pending reports will appear here automatically."
                  />
                )}
              </CardContent>
            </Card>
          </div>

          {/* Live Village Comparison */}
          <Card>
            <CardHeader>
              <CardTitle>Monitored Areas Overview</CardTitle>
              <CardDescription>
                Live segment &amp; report totals per area from Supabase PostgreSQL.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {data.villages.length > 0 ? (
                <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                  {data.villages.map((v) => {
                    const total = Math.max(1, v.segment_count);
                    const goodPct = Math.round((v.good_count / total) * 100);
                    const warnPct = Math.round((v.warning_count / total) * 100);
                    const critPct = Math.round((v.critical_count / total) * 100);
                    const unkPct = Math.max(0, 100 - goodPct - warnPct - critPct);
                    return (
                      <div
                        key={v.id}
                        className="rounded-xl border border-[var(--gr-border)] bg-[var(--gr-surface-muted)]/50 p-4 space-y-3"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <p className="font-display text-base font-bold text-[var(--gr-text)]">
                              {v.name}
                            </p>
                            <p className="text-xs text-[var(--gr-text-muted)]">
                              {v.segment_count} mapped segments
                            </p>
                          </div>
                          <Badge variant="muted" className="text-[11px]">
                            {v.report_count} reports
                          </Badge>
                        </div>
                        <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-slate-200">
                          <div style={{ width: `${goodPct}%` }} className="bg-emerald-500" />
                          <div style={{ width: `${warnPct}%` }} className="bg-amber-400" />
                          <div style={{ width: `${critPct}%` }} className="bg-rose-500" />
                          <div style={{ width: `${unkPct}%` }} className="bg-slate-400" />
                        </div>
                        <div className="grid grid-cols-4 gap-1 text-[10px]">
                          <span>
                            <strong className="text-emerald-700">{goodPct}%</strong> Good
                          </span>
                          <span>
                            <strong className="text-amber-700">{warnPct}%</strong> Warn
                          </span>
                          <span>
                            <strong className="text-rose-700">{critPct}%</strong> Crit
                          </span>
                          <span>
                            <strong className="text-slate-600">{unkPct}%</strong> Unk
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <EmptyState
                  icon={<MapPin className="h-5 w-5" />}
                  title="No villages in database"
                  description="Add village geometries to Supabase to see live comparisons."
                />
              )}
            </CardContent>
          </Card>

          <p className="text-right text-[11px] text-[var(--gr-text-muted)]">
            Source: <code>{data.source}</code> · Updated{" "}
            {new Date(data.generated_at).toLocaleString()}
          </p>
        </>
      ) : null}
    </div>
  );
}

function KpiCard({
  icon,
  label,
  value,
  hint,
}: {
  icon: React.ReactNode;
  label: string;
  value: number;
  hint: string;
}) {
  return (
    <Card className="border-[var(--gr-border)] bg-white shadow-[var(--gr-shadow-xs)] transition-all duration-200 hover:-translate-y-0.5 hover:border-[var(--gr-border-strong)] hover:shadow-[var(--gr-shadow-sm)]">
      <CardContent className="space-y-1.5 px-4 py-3.5">
        <div className="flex items-center justify-between gap-2">
          <span className="truncate text-[10.5px] font-semibold uppercase leading-none tracking-wider text-[var(--gr-text-muted)]">
            {label}
          </span>
          <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-[var(--gr-surface-muted)]">
            {icon}
          </span>
        </div>
        <p className="font-display text-2xl font-bold leading-none tracking-tight tabular-nums text-[var(--gr-navy-900)]">
          {value}
        </p>
        <p className="text-[11px] text-[var(--gr-text-muted)]">{hint}</p>
      </CardContent>
    </Card>
  );
}
