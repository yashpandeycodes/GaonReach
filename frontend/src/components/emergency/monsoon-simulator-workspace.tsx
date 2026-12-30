"use client";

import { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  Ambulance,
  Bike,
  Car,
  CloudRain,
  Info,
  MapPin,
  Play,
  RotateCcw,
  Truck,
} from "lucide-react";
import { DEMO_VILLAGES, type VehicleAccessStatus } from "@/lib/demo-roads";
import {
  ACCESSIBILITY_META,
  RAINFALL_PRESETS,
  buildScenarioComparison,
  findAtRiskLandmarks,
  getRainfallLabel,
  runVillageSimulation,
  summarizeSimulation,
} from "@/lib/monsoon-simulator";
import { useAppStore } from "@/store/app-store";
import { useNotifications } from "@/hooks/use-notifications";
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
import { MonsoonSimulatorMap } from "@/components/emergency/monsoon-simulator-map";
import { cn } from "@/lib/utils";

const ACCESS_CHIP: Record<VehicleAccessStatus, { label: string; className: string }> = {
  passable: { label: "Passable", className: "border-emerald-200 bg-[var(--gr-emerald-50)] text-emerald-800" },
  caution: { label: "Caution", className: "border-[var(--gr-warning-border)] bg-[var(--gr-warning-bg)] text-[var(--gr-warning-fg)]" },
  restricted: { label: "Restricted", className: "border-[var(--gr-danger-border)] bg-[var(--gr-danger-bg)] text-[var(--gr-danger-fg)]" },
  unknown: { label: "Unknown", className: "border-[var(--gr-border)] bg-[var(--gr-surface-muted)] text-[var(--gr-text-muted)]" },
};

const TOOLTIP_STYLE = {
  backgroundColor: "#0b1426",
  border: "1px solid #1a2d4f",
  borderRadius: "8px",
  color: "#f8fafc",
  fontSize: "12px",
} as const;

export function MonsoonSimulatorWorkspace() {
  const setActiveVillageName = useAppStore((state) => state.setActiveVillageName);
  const { notify } = useNotifications();

  const [villageId, setVillageId] = useState<string>(DEMO_VILLAGES[0].id);
  const [severity, setSeverity] = useState<number>(70); // Default Heavy synthetic severity (0-100)
  const [selectedRoadId, setSelectedRoadId] = useState<string | null>(
    DEMO_VILLAGES[0].roads[0]?.id ?? null,
  );

  const village = useMemo(
    () => DEMO_VILLAGES.find((v) => v.id === villageId) ?? DEMO_VILLAGES[0],
    [villageId],
  );

  const results = useMemo(
    () => runVillageSimulation(village, severity),
    [village, severity],
  );

  const summary = useMemo(() => summarizeSimulation(results), [results]);
  const atRiskLandmarks = useMemo(
    () => findAtRiskLandmarks(village, results),
    [village, results],
  );
  const scenarioComparison = useMemo(
    () => buildScenarioComparison(village),
    [village],
  );

  const selectedResult = useMemo(
    () => results.find((r) => r.road.id === selectedRoadId) ?? results[0] ?? null,
    [results, selectedRoadId],
  );

  const handleVillageChange = (nextId: string) => {
    const next = DEMO_VILLAGES.find((v) => v.id === nextId);
    if (!next) return;
    setVillageId(next.id);
    setSelectedRoadId(next.roads[0]?.id ?? null);
    setActiveVillageName(next.name);
  };

  const handleRunSimulation = () => {
    notify({
      title: `Simulated ${getRainfallLabel(severity)} (${severity}/100)`,
      message: `${summary.simulated.inaccessible} inaccessible, ${summary.newlyInaccessible.length} newly restricted in ${village.name} (demo model).`,
      variant: summary.newlyInaccessible.length > 0 ? "warning" : "success",
    });
  };

  const handleReset = () => {
    setSeverity(0);
    notify({
      title: "Simulation reset to baseline",
      message: "Showing dry baseline demo conditions (severity 0/100).",
      variant: "info",
    });
  };

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Flagship Innovation · Illustrative Simulation"
        title="Monsoon Reachability Simulator"
        description="Explore how simulated rainfall intensity impacts last-mile road accessibility and emergency vehicle passability."
        actions={
          <Badge variant="warning" className="h-8 rounded-md px-2.5 text-xs font-medium">
            Illustrative Demo Simulation
          </Badge>
        }
      />

      {/* Simulation Controls Bar */}
      <Card className="border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]">
        <CardContent className="space-y-4 p-4 sm:p-5">
          <div className="grid gap-4 lg:grid-cols-12 lg:items-end">
            {/* Village selector */}
            <label className="space-y-1.5 lg:col-span-3">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--gr-navy-900)]">
                <MapPin className="h-3.5 w-3.5 text-[var(--gr-emerald-600)]" />
                Pilot Village (Demo)
              </span>
              <select
                aria-label="Select village for simulation"
                value={villageId}
                onChange={(e) => handleVillageChange(e.target.value)}
                className="h-9.5 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white px-3 text-xs font-semibold text-[var(--gr-navy-900)]"
              >
                {DEMO_VILLAGES.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.name}
                  </option>
                ))}
              </select>
            </label>

            {/* Synthetic severity slider (0-100) */}
            <div className="space-y-2 lg:col-span-5">
              <div className="flex items-center justify-between gap-2 text-xs">
                <span className="inline-flex items-center gap-1.5 font-semibold text-[var(--gr-navy-900)]">
                  <CloudRain className="h-3.5 w-3.5 text-[var(--gr-emerald-600)]" />
                  Synthetic Monsoon Severity
                </span>
                <span className="rounded-md bg-[var(--gr-surface-muted)] px-2 py-0.5 font-mono text-[11px] font-semibold text-[var(--gr-forest-800)]">
                  {severity}/100 · {getRainfallLabel(severity)}
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={100}
                step={5}
                value={severity}
                aria-label="Synthetic monsoon severity (0 to 100)"
                onChange={(e) => setSeverity(Number(e.target.value))}
                className="h-2 w-full cursor-pointer appearance-none rounded-lg bg-[var(--gr-surface-muted)] accent-[var(--gr-emerald-600)]"
              />
            </div>

            {/* Run & Reset */}
            <div className="flex flex-wrap gap-2 lg:col-span-4 lg:justify-end">
              <Button variant="emerald" size="sm" onClick={handleRunSimulation}>
                <Play className="h-3.5 w-3.5" />
                Run Simulation
              </Button>
              <Button variant="outline" size="sm" onClick={handleReset}>
                <RotateCcw className="h-3.5 w-3.5" />
                Reset
              </Button>
            </div>
          </div>

          {/* Preset buttons */}
          <div className="flex flex-wrap items-center gap-2 border-t border-[var(--gr-border)]/70 pt-3">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
              Presets:
            </span>
            {RAINFALL_PRESETS.map((preset) => {
              const active = severity === preset.severity;
              return (
                <button
                  key={preset.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setSeverity(preset.severity)}
                  className={cn(
                    "rounded-md border px-2.5 py-1 text-xs font-semibold transition-colors cursor-pointer",
                    active
                      ? "border-[var(--gr-forest-800)] bg-[var(--gr-forest-800)] text-white"
                      : "border-[var(--gr-border)] bg-[var(--gr-bg)] text-[var(--gr-text-secondary)] hover:border-[var(--gr-border-strong)] hover:text-[var(--gr-navy-900)]",
                  )}
                >
                  {preset.label}{" "}
                  <span className={cn("font-mono text-[10.5px]", active ? "text-emerald-200" : "text-[var(--gr-text-muted)]")}>
                    {preset.severity}
                  </span>
                </button>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Accessibility Analysis KPI Strip */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[
          {
            label: "Accessible Roads",
            value: summary.simulated.accessible,
            pct: summary.simulated.accessiblePct,
            delta: summary.simulated.accessible - summary.baseline.accessible,
            color: "#10b981",
            tone: "text-[var(--gr-emerald-600)]",
          },
          {
            label: "Partially Accessible",
            value: summary.simulated.partial,
            pct: summary.simulated.partialPct,
            delta: summary.simulated.partial - summary.baseline.partial,
            color: "#e9a23b",
            tone: "text-amber-700",
          },
          {
            label: "Inaccessible Roads",
            value: summary.simulated.inaccessible,
            pct: summary.simulated.inaccessiblePct,
            delta: summary.simulated.inaccessible - summary.baseline.inaccessible,
            color: "#ef4444",
            tone: "text-red-700",
          },
          {
            label: "Newly Inaccessible",
            value: summary.newlyInaccessible.length,
            pct: null,
            delta: null,
            color: "#0f3d32",
            tone: "text-[var(--gr-navy-900)]",
          },
        ].map((kpi) => (
          <Card
            key={kpi.label}
            className="border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]"
          >
            <CardContent className="p-4">
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs font-medium text-[var(--gr-text-muted)]">{kpi.label}</p>
                <span
                  aria-hidden="true"
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: kpi.color }}
                />
              </div>
              <div className="mt-1.5 flex items-baseline gap-2">
                <span className={cn("font-display text-2xl font-bold tabular-nums", kpi.tone)}>
                  {kpi.value}
                </span>
                {kpi.pct !== null ? (
                  <span className="font-mono text-xs font-semibold text-[var(--gr-text-muted)]">
                    {kpi.pct}%
                  </span>
                ) : (
                  <span className="text-[11px] text-[var(--gr-text-muted)]">
                    vs baseline
                  </span>
                )}
              </div>
              {kpi.delta !== null && kpi.delta !== 0 ? (
                <p className="mt-1 text-[11px] font-medium text-[var(--gr-text-secondary)]">
                  {kpi.delta > 0 ? `+${kpi.delta}` : kpi.delta} from baseline ({summary.total} total)
                </p>
              ) : (
                <p className="mt-1 text-[11px] text-[var(--gr-text-muted)]">
                  {kpi.delta === 0 ? "No change from baseline" : `${summary.worsenedCount} worsened overall`}
                </p>
              )}
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Map + Selected Road Simulated Detail Panel */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-stretch">
        <div className="min-w-0 flex-1">
          <MonsoonSimulatorMap
            village={village}
            results={results}
            atRiskLandmarks={atRiskLandmarks}
            selectedRoadId={selectedRoadId}
            onSelectRoad={setSelectedRoadId}
            severity={severity}
          />
        </div>

        <div className="w-full shrink-0 lg:w-[360px] xl:w-[380px]">
          {selectedResult ? (
            <Card className="flex h-full flex-col border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]">
              <CardHeader className="space-y-2 border-b border-[var(--gr-border)]/80 pb-3.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold text-[var(--gr-emerald-600)]">
                    {selectedResult.road.code}
                  </span>
                  <Badge
                    variant={
                      selectedResult.simulatedStatus === "accessible"
                        ? "emerald"
                        : selectedResult.simulatedStatus === "partial"
                          ? "warning"
                          : "danger"
                    }
                  >
                    {ACCESSIBILITY_META[selectedResult.simulatedStatus].label}
                  </Badge>
                </div>
                <CardTitle className="text-[16px] text-[var(--gr-navy-900)]">
                  {selectedResult.road.name}
                </CardTitle>
                <p className="text-xs text-[var(--gr-text-muted)]">
                  {selectedResult.road.surfaceType} · {selectedResult.road.lengthKm.toFixed(1)} km
                </p>
              </CardHeader>

              <CardContent className="space-y-4 pt-4">
                <div className="flex items-start gap-2 rounded-lg border border-[var(--gr-warning-border)] bg-[var(--gr-warning-bg)]/70 px-3 py-2 text-[11px] text-[var(--gr-warning-fg)]">
                  <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  <span>
                    Deterministic <strong>demo estimate</strong> — not a real flood forecast.
                  </span>
                </div>

                {/* Baseline vs Simulated comparison */}
                <div className="grid grid-cols-2 gap-2.5 text-xs">
                  <div className="rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)]/60 p-2.5">
                    <p className="text-[10.5px] uppercase tracking-wider text-[var(--gr-text-muted)]">
                      Baseline
                    </p>
                    <p className="mt-1 font-semibold text-[var(--gr-navy-900)]">
                      {ACCESSIBILITY_META[selectedResult.baselineStatus].shortLabel}
                    </p>
                  </div>
                  <div className="rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)]/60 p-2.5">
                    <p className="text-[10.5px] uppercase tracking-wider text-[var(--gr-text-muted)]">
                      Flood Risk Index
                    </p>
                    <p className="mt-1 font-mono font-semibold text-[var(--gr-navy-900)]">
                      {selectedResult.riskScore}/100 ({selectedResult.floodRisk})
                    </p>
                  </div>
                </div>

                <div className="space-y-1">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
                    Simulation Explanation
                  </p>
                  <p className="text-xs leading-relaxed text-[var(--gr-text-secondary)]">
                    {selectedResult.riskReason}
                  </p>
                </div>

                {/* Vehicle-specific accessibility */}
                <div className="space-y-2">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
                    Simulated Vehicle Accessibility
                  </p>
                  <div className="grid grid-cols-2 gap-2">
                    {[
                      { key: "twoWheeler", label: "Two-Wheeler", icon: Bike, status: selectedResult.simulatedVehicles.twoWheeler },
                      { key: "car", label: "Car / Jeep", icon: Car, status: selectedResult.simulatedVehicles.car },
                      { key: "ambulance", label: "Ambulance", icon: Ambulance, status: selectedResult.simulatedVehicles.ambulance },
                      { key: "truck", label: "Heavy", icon: Truck, status: selectedResult.simulatedVehicles.truck },
                    ].map((item) => {
                      const Icon = item.icon;
                      const chip = ACCESS_CHIP[item.status];
                      return (
                        <div
                          key={item.key}
                          className={cn("flex flex-col gap-0.5 rounded-md border px-2.5 py-2 text-[11px]", chip.className)}
                        >
                          <span className="inline-flex items-center gap-1.5 font-medium">
                            <Icon className="h-3.5 w-3.5 shrink-0" />
                            {item.label}
                          </span>
                          <span className="pl-5 font-semibold">{chip.label}</span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </CardContent>
            </Card>
          ) : null}
        </div>
      </div>

      {/* Scenario Comparison Chart & Alerts/Insights */}
      <div className="grid gap-4 lg:grid-cols-12">
        <Card className="border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)] lg:col-span-7">
          <CardHeader className="pb-2">
            <CardTitle className="text-[16px] text-[var(--gr-navy-900)]">
              Rainfall Scenario Comparison
            </CardTitle>
            <CardDescription className="text-xs">
              How road accessibility degrades in {village.name} across all demo rainfall levels.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="h-[260px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={scenarioComparison} margin={{ top: 10, right: 16, left: -12, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#dce4e1" vertical={false} />
                  <XAxis dataKey="scenario" tick={{ fill: "#415165", fontSize: 12 }} />
                  <YAxis allowDecimals={false} tick={{ fill: "#64748b", fontSize: 11 }} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Bar dataKey="accessible" name="Accessible" stackId="a" fill="#10b981" />
                  <Bar dataKey="partial" name="Partial" stackId="a" fill="#e9a23b" />
                  <Bar dataKey="inaccessible" name="Inaccessible" stackId="a" fill="#ef4444" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card className="border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)] lg:col-span-5">
          <CardHeader className="pb-2">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-[var(--gr-danger-fg)]" />
              <CardTitle className="text-[16px] text-[var(--gr-navy-900)]">
                Alerts &amp; Connectivity Insights
              </CardTitle>
            </div>
            <CardDescription className="text-xs">
              Newly inaccessible roads and landmarks near affected corridors.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="space-y-1.5">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
                Newly Inaccessible Segments ({summary.newlyInaccessible.length})
              </p>
              {summary.newlyInaccessible.length === 0 ? (
                <p className="rounded-lg border border-dashed border-[var(--gr-border-strong)] bg-[var(--gr-bg)]/50 px-3 py-2 text-xs text-[var(--gr-text-muted)]">
                  No additional segments become inaccessible at severity {severity}/100.
                </p>
              ) : (
                <div className="flex flex-wrap gap-1.5">
                  {summary.newlyInaccessible.map((item) => (
                    <button
                      key={item.road.id}
                      type="button"
                      onClick={() => setSelectedRoadId(item.road.id)}
                      className="rounded-md border border-[var(--gr-danger-border)] bg-[var(--gr-danger-bg)] px-2.5 py-1 text-[11px] font-semibold text-[var(--gr-danger-fg)] hover:bg-red-100 cursor-pointer"
                    >
                      {item.road.code} · {item.road.name}
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div className="space-y-1.5 border-t border-[var(--gr-border)]/70 pt-3">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
                At-Risk Landmarks ({atRiskLandmarks.length})
              </p>
              {atRiskLandmarks.length === 0 ? (
                <p className="text-xs text-[var(--gr-text-muted)]">
                  No landmarks flagged at this intensity.
                </p>
              ) : (
                <div className="max-h-[220px] overflow-auto rounded-lg border border-[var(--gr-border)]">
                  <table className="w-full border-collapse text-left text-xs">
                    <thead className="sticky top-0 z-10 bg-[var(--gr-surface-muted)]/95 text-[10.5px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)] backdrop-blur-sm">
                      <tr>
                        <th className="px-3 py-2">Landmark</th>
                        <th className="w-24 px-3 py-2">Risk</th>
                        <th className="px-3 py-2 text-right">Affected Roads</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--gr-border)]/60">
                      {atRiskLandmarks.map((entry) => (
                        <tr
                          key={entry.landmark.id}
                          className="transition-colors hover:bg-[var(--gr-surface-hover)]"
                        >
                          <td className="px-3 py-2 font-medium text-[var(--gr-text-primary)]">
                            {entry.landmark.name}
                          </td>
                          <td className="px-3 py-2">
                            <span
                              className={cn(
                                "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-semibold capitalize",
                                entry.severity === "critical"
                                  ? "border-[var(--gr-danger-border)] bg-[var(--gr-danger-bg)] text-[var(--gr-danger-fg)]"
                                  : "border-[var(--gr-warning-border)] bg-[var(--gr-warning-bg)] text-[var(--gr-warning-fg)]",
                              )}
                            >
                              {entry.severity}
                            </span>
                          </td>
                          <td className="px-3 py-2 text-right font-mono text-[10.5px] text-[var(--gr-text-secondary)]">
                            {entry.affectedRoads.join(", ")}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
