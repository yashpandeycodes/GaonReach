"use client";

import { useMemo, useState } from "react";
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
  Ambulance,
  CheckCircle2,
  Clock,
  FileText,
  MapPin,
  RotateCcw,
  Route,
} from "lucide-react";
import { DEMO_VILLAGES, summarizeRoads } from "@/lib/demo-roads";
import {
  REPORT_CATEGORY_META,
  summarizeReports,
  type ReportCategory,
} from "@/lib/mock-reports";
import {
  buildCategoryBreakdown,
  buildConditionDistribution,
  buildReportTrendSeries,
  buildSeverityBreakdown,
  buildVerificationOutcome,
  buildVillageComparison,
  getFilteredReports,
  getFilteredRoads,
  type DateRangeFilter,
} from "@/lib/analytics-helpers";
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
import { cn } from "@/lib/utils";

const CATEGORIES = Object.keys(REPORT_CATEGORY_META) as ReportCategory[];

const TOOLTIP_STYLE = {
  backgroundColor: "#0b1426",
  border: "1px solid #1a2d4f",
  borderRadius: "8px",
  color: "#f8fafc",
  fontSize: "12px",
  padding: "8px 10px",
} as const;

export function AnalyticsDashboard() {
  const [villageId, setVillageId] = useState<string>("all");
  const [dateRange, setDateRange] = useState<DateRangeFilter>("all");
  const [categoryFilter, setCategoryFilter] = useState<ReportCategory | "all">("all");

  const roads = useMemo(() => getFilteredRoads(villageId), [villageId]);
  const reports = useMemo(
    () => getFilteredReports(villageId, dateRange, categoryFilter),
    [villageId, dateRange, categoryFilter],
  );

  const roadSummary = useMemo(() => summarizeRoads(roads), [roads]);
  const reportSummary = useMemo(() => summarizeReports(reports), [reports]);

  const conditionDist = useMemo(() => buildConditionDistribution(roads), [roads]);
  const villageComparison = useMemo(() => buildVillageComparison(reports), [reports]);
  const trendSeries = useMemo(() => buildReportTrendSeries(reports), [reports]);
  const categoryBreakdown = useMemo(() => buildCategoryBreakdown(reports), [reports]);
  const severityBreakdown = useMemo(() => buildSeverityBreakdown(reports), [reports]);
  const outcomeDistribution = useMemo(() => buildVerificationOutcome(reports), [reports]);
  const criticalRoads = useMemo(
    () => roads.filter((r) => r.condition === "critical"),
    [roads],
  );

  const hasActiveFilters =
    villageId !== "all" || dateRange !== "all" || categoryFilter !== "all";

  const resetFilters = () => {
    setVillageId("all");
    setDateRange("all");
    setCategoryFilter("all");
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Panchayat Intelligence · Analytics"
        title="Road Intelligence Analytics"
        description="Operational metrics, road-condition comparisons, and reporting trends derived directly from available demo datasets."
        actions={
          <Badge variant="warning" className="h-8 rounded-md px-2.5 text-xs font-medium">
            Demo Datasets Only
          </Badge>
        }
      />

      {/* Filter bar */}
      <div className="flex flex-col gap-3 rounded-xl border border-[var(--gr-border)] bg-[var(--gr-surface)] p-3.5 shadow-[var(--gr-shadow-xs)] md:flex-row md:items-center md:justify-between">
        <div className="grid flex-1 gap-2.5 sm:grid-cols-3">
          <label className="relative">
            <span className="sr-only">Filter by village</span>
            <MapPin className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-[var(--gr-emerald-600)]" />
            <select
              aria-label="Filter analytics by village"
              value={villageId}
              onChange={(e) => setVillageId(e.target.value)}
              className="h-9 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white pr-3 pl-9 text-xs font-medium text-[var(--gr-navy-900)]"
            >
              <option value="all">All Demo Villages</option>
              {DEMO_VILLAGES.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.name}
                </option>
              ))}
            </select>
          </label>

          <select
            aria-label="Filter reports by date range"
            value={dateRange}
            onChange={(e) => setDateRange(e.target.value as DateRangeFilter)}
            className="h-9 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white px-3 text-xs font-medium text-[var(--gr-navy-900)]"
          >
            <option value="all">All Demo Dates</option>
            <option value="3d">Dec 28 – Dec 30 (3 Days)</option>
            <option value="7d">Dec 24 – Dec 30 (7 Days)</option>
          </select>

          <select
            aria-label="Filter reports by category"
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value as ReportCategory | "all")}
            className="h-9 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white px-3 text-xs font-medium text-[var(--gr-navy-900)]"
          >
            <option value="all">All Report Categories</option>
            {CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>
                {REPORT_CATEGORY_META[cat].label}
              </option>
            ))}
          </select>
        </div>

        <Button
          variant="outline"
          size="sm"
          disabled={!hasActiveFilters}
          onClick={resetFilters}
          className="h-9 shrink-0"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset Filters
        </Button>
      </div>

      {/* Overview KPI strip (Road segments + Reports) */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
        {[
          { label: "Total Roads", value: roadSummary.total, tone: "text-[var(--gr-navy-900)]", icon: Route },
          { label: "Good Roads", value: roadSummary.good, tone: "text-[var(--gr-emerald-600)]", dot: "#10b981" },
          { label: "Warning Roads", value: roadSummary.warning, tone: "text-amber-700", dot: "#e9a23b" },
          { label: "Critical Roads", value: roadSummary.critical, tone: "text-red-700", dot: "#ef4444" },
          { label: "Total Reports", value: reportSummary.total, tone: "text-[var(--gr-navy-900)]", icon: FileText },
          { label: "Pending", value: reportSummary.pending, tone: "text-amber-700", icon: Clock },
          { label: "Verified", value: reportSummary.verified, tone: "text-[var(--gr-emerald-600)]", icon: CheckCircle2 },
        ].map((kpi) => {
          const Icon = kpi.icon;
          return (
            <Card
              key={kpi.label}
              className="border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]"
            >
              <CardContent className="p-3.5">
                <div className="flex items-center justify-between gap-1">
                  <p className="truncate text-[11px] font-medium text-[var(--gr-text-muted)]">
                    {kpi.label}
                  </p>
                  {kpi.dot ? (
                    <span
                      aria-hidden="true"
                      className="h-2 w-2 shrink-0 rounded-full"
                      style={{ backgroundColor: kpi.dot }}
                    />
                  ) : Icon ? (
                    <Icon className="h-3.5 w-3.5 shrink-0 text-[var(--gr-text-muted)]" />
                  ) : null}
                </div>
                <p className={cn("mt-1.5 font-display text-2xl font-bold tabular-nums leading-none", kpi.tone)}>
                  {kpi.value}
                </p>
              </CardContent>
            </Card>
          );
        })}
      </div>

      {/* Road Condition Analytics */}
      <section className="grid gap-4 lg:grid-cols-12">
        <Card className="border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)] lg:col-span-5">
          <CardHeader className="pb-2">
            <CardTitle className="text-[16px] text-[var(--gr-navy-900)]">
              Road Condition Distribution
            </CardTitle>
            <CardDescription className="text-xs">
              Share of {roadSummary.total} mapped demo road segments by condition.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="relative h-[240px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={conditionDist}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={62}
                    outerRadius={92}
                    paddingAngle={2}
                  >
                    {conditionDist.map((entry) => (
                      <Cell key={entry.key} fill={entry.color} stroke="none" />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={TOOLTIP_STYLE}
                    itemStyle={{ color: "#f8fafc" }}
                    formatter={(value, name) => [`${value ?? 0} segments`, String(name)]}
                  />
                </PieChart>
              </ResponsiveContainer>
              <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                <span className="font-display text-2xl font-bold tabular-nums text-[var(--gr-navy-900)]">
                  {roadSummary.total}
                </span>
                <span className="text-[11px] font-medium text-[var(--gr-text-muted)]">
                  Segments
                </span>
              </div>
            </div>

            <div className="mt-2 grid grid-cols-2 gap-2">
              {conditionDist.map((item) => (
                <div
                  key={item.key}
                  className="flex items-center justify-between rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)]/55 px-3 py-1.5 text-xs"
                >
                  <span className="inline-flex items-center gap-1.5 font-medium text-[var(--gr-navy-900)]">
                    <span
                      aria-hidden="true"
                      className="h-2.5 w-2.5 rounded-full"
                      style={{ backgroundColor: item.color }}
                    />
                    {item.name}
                  </span>
                  <span className="font-mono text-[11px] font-semibold text-[var(--gr-text-secondary)]">
                    {item.value} ({item.pct}%)
                  </span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        <Card className="border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)] lg:col-span-7">
          <CardHeader className="pb-2">
            <CardTitle className="text-[16px] text-[var(--gr-navy-900)]">
              Road Conditions Across Villages
            </CardTitle>
            <CardDescription className="text-xs">
              Direct comparison of mapped segment counts across Anandapur (V-001), Rampur, and Devpur demo clusters.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="h-[300px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={villageComparison} margin={{ top: 10, right: 16, left: -12, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#dce4e1" vertical={false} />
                  <XAxis dataKey="name" tick={{ fill: "#415165", fontSize: 12 }} axisLine={{ stroke: "#dce4e1" }} />
                  <YAxis allowDecimals={false} tick={{ fill: "#64748b", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Bar dataKey="good" name="Good" fill="#10b981" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="warning" name="Warning" fill="#e9a23b" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="critical" name="Critical" fill="#ef4444" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="unknown" name="Unknown" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      </section>

      {/* Reporting Analytics */}
      <section className="grid gap-4 lg:grid-cols-2">
        <Card className="border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]">
          <CardHeader className="pb-2">
            <CardTitle className="text-[16px] text-[var(--gr-navy-900)]">
              Citizen Report Trends
            </CardTitle>
            <CardDescription className="text-xs">
              Daily submission count from the filtered mock reports ({reportSummary.total} total).
            </CardDescription>
          </CardHeader>
          <CardContent>
            {trendSeries.length === 0 ? (
              <EmptyState
                title="No reports in current filter"
                description="Reset filters to view mock submission trends."
                actionLabel="Reset filters"
                onAction={resetFilters}
              />
            ) : (
              <div className="h-[240px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={trendSeries} margin={{ top: 10, right: 16, left: -16, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#dce4e1" vertical={false} />
                    <XAxis dataKey="date" tick={{ fill: "#415165", fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fill: "#64748b", fontSize: 11 }} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Area
                      type="monotone"
                      dataKey="reports"
                      name="Reports"
                      stroke="#0f3d32"
                      strokeWidth={2}
                      fill="#10b981"
                      fillOpacity={0.2}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]">
          <CardHeader className="pb-2">
            <CardTitle className="text-[16px] text-[var(--gr-navy-900)]">
              Reports by Issue Category
            </CardTitle>
            <CardDescription className="text-xs">
              Distribution of reported road issues across categories.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {categoryBreakdown.length === 0 ? (
              <EmptyState
                title="No category data"
                description="Adjust filters to view report categories."
              />
            ) : (
              <div className="h-[240px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={categoryBreakdown}
                    layout="vertical"
                    margin={{ top: 4, right: 20, left: 20, bottom: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#dce4e1" horizontal={false} />
                    <XAxis type="number" allowDecimals={false} tick={{ fill: "#64748b", fontSize: 11 }} />
                    <YAxis
                      type="category"
                      dataKey="name"
                      width={108}
                      tick={{ fill: "#415165", fontSize: 11 }}
                    />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Bar dataKey="count" name="Reports" fill="#0f3d32" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]">
          <CardHeader className="pb-2">
            <CardTitle className="text-[16px] text-[var(--gr-navy-900)]">
              Reports by Severity
            </CardTitle>
            <CardDescription className="text-xs">
              Breakdown of filtered citizen reports by reported severity level.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {reports.length === 0 ? (
              <EmptyState title="No severity data" description="Reset filters to view data." />
            ) : (
              <div className="h-[240px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={severityBreakdown} margin={{ top: 10, right: 16, left: -16, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#dce4e1" vertical={false} />
                    <XAxis dataKey="name" tick={{ fill: "#415165", fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fill: "#64748b", fontSize: 11 }} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Bar dataKey="count" name="Reports" radius={[4, 4, 0, 0]}>
                      {severityBreakdown.map((entry) => (
                        <Cell key={entry.key} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]">
          <CardHeader className="pb-2">
            <CardTitle className="text-[16px] text-[var(--gr-navy-900)]">
              Verification Outcomes
            </CardTitle>
            <CardDescription className="text-xs">
              Verified, pending, and rejected shares for the filtered reports.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {reports.length === 0 ? (
              <EmptyState title="No verification data" description="Reset filters to view data." />
            ) : (
              <div className="grid gap-4 sm:grid-cols-2 sm:items-center">
                <div className="h-[220px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={outcomeDistribution}
                        dataKey="value"
                        nameKey="name"
                        cx="50%"
                        cy="50%"
                        innerRadius={50}
                        outerRadius={78}
                        paddingAngle={2}
                      >
                        {outcomeDistribution.map((entry) => (
                          <Cell key={entry.key} fill={entry.color} stroke="none" />
                        ))}
                      </Pie>
                      <Tooltip contentStyle={TOOLTIP_STYLE} itemStyle={{ color: "#f8fafc" }} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
                <div className="space-y-2.5">
                  {outcomeDistribution.map((item) => (
                    <div
                      key={item.key}
                      className="rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)]/55 px-3 py-2"
                    >
                      <div className="flex items-center justify-between text-xs">
                        <span className="inline-flex items-center gap-1.5 font-medium text-[var(--gr-navy-900)]">
                          <span
                            className="h-2.5 w-2.5 rounded-full"
                            style={{ backgroundColor: item.color }}
                          />
                          {item.name}
                        </span>
                        <span className="font-mono text-[11px] font-semibold text-[var(--gr-text-secondary)]">
                          {item.value} ({item.pct}%)
                        </span>
                      </div>
                      <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[var(--gr-surface-muted)]">
                        <div
                          className="h-full rounded-full transition-all"
                          style={{ width: `${item.pct}%`, backgroundColor: item.color }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </section>

      {/* Dark analytical Village Comparison section */}
      <section className="rounded-xl border border-[var(--gr-emerald-500)]/25 bg-[linear-gradient(135deg,var(--gr-navy-700)_0%,var(--gr-forest-800)_55%,var(--gr-forest-700)_100%)] p-5 text-[var(--gr-text-inverse)] sm:p-6">
        <div className="mb-4 flex flex-col gap-1 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[var(--gr-emerald-400)]">
              Village Comparison
            </p>
            <h2 className="mt-0.5 font-display text-lg font-bold text-white">
              Anandapur (V-001), Rampur &amp; Devpur Demo Clusters
            </h2>
          </div>
          <span className="text-xs text-slate-400">
            Report volume reflects current date &amp; category filters
          </span>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          {villageComparison.map((v) => (
            <div
              key={v.id}
              className="space-y-3 rounded-lg border border-white/10 bg-[var(--gr-navy-950)]/45 p-4"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="font-display text-base font-semibold text-white">{v.fullName}</h3>
                  <p className="text-xs text-slate-400">{v.totalRoads} mapped demo segments</p>
                </div>
                <span className="rounded-md border border-emerald-400/25 bg-emerald-500/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-emerald-200">
                  {v.reportVolume} reports
                </span>
              </div>

              <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-white/10">
                <div style={{ width: `${v.goodPct}%`, backgroundColor: "#10b981" }} title={`Good: ${v.goodPct}%`} />
                <div style={{ width: `${v.warningPct}%`, backgroundColor: "#e9a23b" }} title={`Warning: ${v.warningPct}%`} />
                <div style={{ width: `${v.criticalPct}%`, backgroundColor: "#ef4444" }} title={`Critical: ${v.criticalPct}%`} />
                <div style={{ width: `${v.unknownPct}%`, backgroundColor: "#94a3b8" }} title={`Unknown: ${v.unknownPct}%`} />
              </div>

              <div className="grid grid-cols-4 gap-2 text-xs">
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-slate-400">Good</p>
                  <p className="font-mono font-semibold text-emerald-300">{v.goodPct}%</p>
                </div>
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-slate-400">Warning</p>
                  <p className="font-mono font-semibold text-amber-300">{v.warningPct}%</p>
                </div>
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-slate-400">Critical</p>
                  <p className="font-mono font-semibold text-red-300">{v.criticalPct}%</p>
                </div>
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-slate-400">Unknown</p>
                  <p className="font-mono font-semibold text-slate-300">{v.unknownPct}%</p>
                </div>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Critical Infrastructure Insights */}
      <section className="space-y-3">
        <div className="flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 text-[var(--gr-danger-fg)]" />
          <h2 className="font-display text-lg font-bold text-[var(--gr-navy-900)]">
            Critical Infrastructure Insights ({criticalRoads.length})
          </h2>
        </div>

        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
          {criticalRoads.map((road) => (
            <Card
              key={road.id}
              className="border-[var(--gr-danger-border)]/80 bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]"
            >
              <CardHeader className="pb-2">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="font-mono text-[11px] font-semibold text-[var(--gr-danger-fg)]">
                      {road.code}
                    </span>
                    <CardTitle className="mt-0.5 text-[15px] text-[var(--gr-navy-900)]">
                      {road.name}
                    </CardTitle>
                  </div>
                  <Badge variant="danger">Critical</Badge>
                </div>
                <p className="text-xs text-[var(--gr-text-muted)]">{road.villageName}</p>
              </CardHeader>
              <CardContent className="space-y-2.5 text-xs">
                <p className="leading-relaxed text-[var(--gr-text-secondary)]">{road.summary}</p>
                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--gr-border)]/70 pt-2.5">
                  <span className="font-mono text-[11px] text-[var(--gr-text-muted)]">
                    {road.lengthKm.toFixed(1)} km · {road.surfaceType}
                  </span>
                  <span className="inline-flex items-center gap-1 rounded border border-[var(--gr-danger-border)] bg-[var(--gr-danger-bg)] px-2 py-0.5 text-[10.5px] font-semibold text-[var(--gr-danger-fg)]">
                    <Ambulance className="h-3 w-3" />
                    Ambulance: {road.vehicleAccess.ambulance}
                  </span>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      </section>
    </div>
  );
}
