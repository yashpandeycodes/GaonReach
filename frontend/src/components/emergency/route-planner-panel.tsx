"use client";

import {
  AlertTriangle,
  Ambulance,
  ArrowLeftRight,
  Bike,
  Car,
  CheckCircle2,
  Clock,
  Info,
  Navigation,
  RotateCcw,
  Route,
  Ruler,
  ShieldAlert,
  Truck,
} from "lucide-react";
import { VEHICLE_CATEGORIES } from "@/lib/constants";
import type {
  DemoRouteResult,
  RouteLocationOption,
  VehicleKey,
} from "@/lib/demo-routing";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { LoadingState } from "@/components/ui/loading-state";
import { cn } from "@/lib/utils";

export type RoutePlannerPhase =
  | "idle"
  | "calculating"
  | "success"
  | "unreachable"
  | "invalid"
  | "error";

interface RoutePlannerPanelProps {
  locations: RouteLocationOption[];
  originId: string;
  destinationId: string;
  vehicle: VehicleKey;
  avoidRestricted: boolean;
  phase: RoutePlannerPhase;
  result: DemoRouteResult | null;
  selectedRouteId: string | null;
  errorMessage: string | null;
  onOriginChange: (id: string) => void;
  onDestinationChange: (id: string) => void;
  onSwap: () => void;
  onVehicleChange: (vehicle: VehicleKey) => void;
  onAvoidRestrictedChange: (avoid: boolean) => void;
  onCalculate: () => void;
  onReset: () => void;
  onSelectRoute: (routeId: string) => void;
}

const VEHICLE_ICONS: Record<VehicleKey, typeof Bike> = {
  "two-wheeler": Bike,
  car: Car,
  ambulance: Ambulance,
  truck: Truck,
};

export function RoutePlannerPanel({
  locations,
  originId,
  destinationId,
  vehicle,
  avoidRestricted,
  phase,
  result,
  selectedRouteId,
  errorMessage,
  onOriginChange,
  onDestinationChange,
  onSwap,
  onVehicleChange,
  onAvoidRestrictedChange,
  onCalculate,
  onReset,
  onSelectRoute,
}: RoutePlannerPanelProps) {
  const routes = result && result.status === "ok" ? result.routes : [];
  const activeRoute =
    routes.find((r) => r.id === selectedRouteId) ?? routes[0] ?? null;

  return (
    <Card className="border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]">
      <CardContent className="space-y-4 p-4 sm:p-5">
        {/* Top control row */}
        <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
          {/* Vehicle selector */}
          <div className="space-y-1.5">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
              Emergency Vehicle
            </span>
            <div
              role="group"
              aria-label="Select emergency vehicle"
              className="grid grid-cols-2 gap-1.5 sm:flex sm:flex-wrap"
            >
              {VEHICLE_CATEGORIES.map((v) => {
                const key = v.id as VehicleKey;
                const Icon = VEHICLE_ICONS[key];
                const active = vehicle === key;
                return (
                  <button
                    key={v.id}
                    type="button"
                    aria-pressed={active}
                    onClick={() => onVehicleChange(key)}
                    className={cn(
                      "inline-flex h-9 items-center justify-center gap-1.5 rounded-lg border px-3 text-xs font-semibold transition-colors cursor-pointer",
                      active
                        ? "border-[var(--gr-forest-800)] bg-[var(--gr-forest-800)] text-white"
                        : "border-[var(--gr-border)] bg-[var(--gr-bg)] text-[var(--gr-text-secondary)] hover:border-[var(--gr-border-strong)] hover:text-[var(--gr-navy-900)]",
                    )}
                  >
                    <Icon className="h-3.5 w-3.5 shrink-0" />
                    <span className="truncate">{v.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

          <Badge variant="warning" className="self-start rounded-md px-2.5 py-1 text-[11px] font-medium lg:self-auto">
            Illustrative Demo Routing
          </Badge>
        </div>

        {/* Origin / Swap / Destination / Actions */}
        <div className="grid gap-3 md:grid-cols-12 md:items-end">
          <label className="space-y-1 md:col-span-4">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
              Origin
            </span>
            <select
              aria-label="Select origin location"
              value={originId}
              onChange={(e) => onOriginChange(e.target.value)}
              className="h-9.5 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white px-3 text-xs font-semibold text-[var(--gr-navy-900)]"
            >
              {locations.map((loc) => (
                <option key={loc.id} value={loc.id}>
                  {loc.label}
                </option>
              ))}
            </select>
          </label>

          <div className="flex justify-center md:col-span-1">
            <Button
              type="button"
              variant="outline"
              size="icon"
              aria-label="Swap origin and destination"
              title="Swap origin and destination"
              onClick={onSwap}
              className="h-9.5 w-9.5"
            >
              <ArrowLeftRight className="h-4 w-4" />
            </Button>
          </div>

          <label className="space-y-1 md:col-span-4">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
              Destination
            </span>
            <select
              aria-label="Select destination location"
              value={destinationId}
              onChange={(e) => onDestinationChange(e.target.value)}
              className="h-9.5 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white px-3 text-xs font-semibold text-[var(--gr-navy-900)]"
            >
              {locations.map((loc) => (
                <option key={loc.id} value={loc.id}>
                  {loc.label}
                </option>
              ))}
            </select>
          </label>

          <div className="flex gap-2 md:col-span-3">
            <Button
              type="button"
              variant="emerald"
              size="sm"
              className="h-9.5 flex-1"
              onClick={onCalculate}
              disabled={phase === "calculating"}
            >
              <Navigation className="h-3.5 w-3.5" />
              Find Routes
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="h-9.5"
              onClick={onReset}
              aria-label="Reset route planner"
              title="Reset route planner"
            >
              <RotateCcw className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>

        {/* Landmark shortcuts + Avoid restricted toggle */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--gr-border)]/70 pt-3">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[11px] font-medium text-[var(--gr-text-muted)]">
              Quick destination:
            </span>
            {locations.map((loc) => (
              <button
                key={loc.id}
                type="button"
                onClick={() => onDestinationChange(loc.id)}
                className={cn(
                  "rounded-md border px-2 py-0.5 text-[11px] font-medium transition-colors cursor-pointer",
                  destinationId === loc.id
                    ? "border-[var(--gr-emerald-500)]/50 bg-[var(--gr-emerald-50)] text-[var(--gr-forest-800)]"
                    : "border-[var(--gr-border)] bg-[var(--gr-bg)] text-[var(--gr-text-secondary)] hover:bg-[var(--gr-surface-hover)]",
                )}
              >
                {loc.label}
              </button>
            ))}
          </div>

          <label className="inline-flex items-center gap-2 text-xs font-medium text-[var(--gr-text-secondary)] cursor-pointer select-none">
            <input
              type="checkbox"
              checked={avoidRestricted}
              onChange={(e) => onAvoidRestrictedChange(e.target.checked)}
              className="h-3.5 w-3.5 accent-[var(--gr-emerald-600)]"
            />
            Avoid restricted segments
          </label>
        </div>

        {/* State output area */}
        {phase === "calculating" ? (
          <LoadingState
            variant="inline"
            label="Evaluating demo road graph and vehicle accessibility..."
          />
        ) : phase === "invalid" ? (
          <div className="flex items-start gap-2 rounded-lg border border-[var(--gr-warning-border)] bg-[var(--gr-warning-bg)] px-3 py-2.5 text-xs text-[var(--gr-warning-fg)]">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{result?.status === "invalid" ? result.reason : "Select valid distinct origin and destination locations."}</span>
          </div>
        ) : phase === "error" ? (
          <ErrorState
            title="Demo route calculation failed"
            message={errorMessage ?? "An unexpected error occurred while evaluating the road graph."}
            onRetry={onCalculate}
          />
        ) : phase === "unreachable" ? (
          <EmptyState
            title="No passable demo route found"
            description={
              result?.status === "unreachable"
                ? result.reason
                : "No valid path exists for the selected vehicle and restrictions."
            }
            actionLabel="Allow fallback paths"
            onAction={() => onAvoidRestrictedChange(false)}
          />
        ) : phase === "success" && routes.length > 0 ? (
          <div className="space-y-3 border-t border-[var(--gr-border)]/70 pt-3">
            {/* Route comparison cards */}
            <div className="grid gap-2.5 md:grid-cols-3">
              {routes.map((route) => {
                const active = activeRoute?.id === route.id;
                return (
                  <button
                    key={route.id}
                    type="button"
                    onClick={() => onSelectRoute(route.id)}
                    className={cn(
                      "rounded-lg border p-3 text-left transition-all cursor-pointer",
                      active
                        ? "border-[var(--gr-emerald-500)] bg-[var(--gr-emerald-50)]/60 ring-1 ring-inset ring-[var(--gr-emerald-500)]/30"
                        : "border-[var(--gr-border)] bg-[var(--gr-bg)]/50 hover:border-[var(--gr-border-strong)] hover:bg-[var(--gr-surface-hover)]",
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--gr-navy-900)]">
                        <Route className={cn("h-3.5 w-3.5", active ? "text-[var(--gr-emerald-600)]" : "text-[var(--gr-text-muted)]")} />
                        {route.label}
                      </span>
                      <Badge
                        variant={
                          route.overallStatus === "passable"
                            ? "emerald"
                            : route.overallStatus === "caution"
                              ? "warning"
                              : "danger"
                        }
                      >
                        {route.overallStatus}
                      </Badge>
                    </div>

                    <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
                      <span className="inline-flex items-center gap-1 font-mono font-semibold text-[var(--gr-navy-900)]">
                        <Ruler className="h-3 w-3 text-[var(--gr-text-muted)]" />
                        {route.distanceKm.toFixed(2)} km
                      </span>
                      <span className="inline-flex items-center gap-1 font-mono text-[var(--gr-text-secondary)]">
                        <Clock className="h-3 w-3 text-[var(--gr-text-muted)]" />
                        {route.etaMinutes !== null ? `~${route.etaMinutes} min (demo)` : "ETA N/A"}
                      </span>
                    </div>

                    <p className="mt-1.5 truncate font-mono text-[10.5px] text-[var(--gr-text-muted)]">
                      {route.roadCodes.join(" → ")}
                    </p>

                    <div className="mt-2 flex flex-wrap gap-1.5 text-[10.5px]">
                      {route.criticalCount > 0 ? (
                        <span className="rounded bg-[var(--gr-danger-bg)] px-1.5 py-0.5 font-semibold text-[var(--gr-danger-fg)]">
                          {route.criticalCount} critical
                        </span>
                      ) : null}
                      {route.restrictedCount > 0 ? (
                        <span className="rounded bg-[var(--gr-danger-bg)] px-1.5 py-0.5 font-semibold text-[var(--gr-danger-fg)]">
                          {route.restrictedCount} restricted
                        </span>
                      ) : null}
                      {route.warningCount > 0 ? (
                        <span className="rounded bg-[var(--gr-warning-bg)] px-1.5 py-0.5 font-semibold text-[var(--gr-warning-fg)]">
                          {route.warningCount} warning
                        </span>
                      ) : null}
                      {route.criticalCount === 0 && route.restrictedCount === 0 && route.warningCount === 0 ? (
                        <span className="inline-flex items-center gap-1 rounded bg-[var(--gr-emerald-50)] px-1.5 py-0.5 font-semibold text-emerald-800">
                          <CheckCircle2 className="h-3 w-3" />
                          Clear demo corridor
                        </span>
                      ) : null}
                    </div>
                  </button>
                );
              })}
            </div>

            {/* Selected route safety warnings */}
            {activeRoute && activeRoute.warnings.length > 0 ? (
              <div className="rounded-lg border border-[var(--gr-warning-border)] bg-[var(--gr-warning-bg)]/55 p-3">
                <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-warning-fg)]">
                  <ShieldAlert className="h-3.5 w-3.5" />
                  Route Safety Warnings — {activeRoute.label} ({activeRoute.warnings.length})
                </div>
                <ul className="space-y-1">
                  {activeRoute.warnings.map((w) => (
                    <li
                      key={w.id}
                      className="flex items-start gap-2 text-xs text-[var(--gr-text-secondary)]"
                    >
                      <span className="shrink-0 rounded bg-white px-1.5 py-0.5 font-mono text-[10.5px] font-semibold text-[var(--gr-navy-900)] border border-[var(--gr-border)]">
                        {w.roadCode}
                      </span>
                      <span>{w.message}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}

            <p className="flex items-center gap-1.5 text-[11px] text-[var(--gr-text-muted)]">
              <Info className="h-3.5 w-3.5 shrink-0" />
              Illustrative demo routing derived from shared DEMO_VILLAGES vertices — not real emergency dispatch or navigation advice.
            </p>
          </div>
        ) : (
          <p className="text-xs text-[var(--gr-text-muted)]">
            Choose an emergency vehicle, origin, and destination, then click <strong>Find Routes</strong> to preview demo path alternatives and road warnings.
          </p>
        )}
      </CardContent>
    </Card>
  );
}
