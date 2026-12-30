"use client";

import { useMemo, useState } from "react";
import { ChevronDown, MapPin } from "lucide-react";
import {
  DEMO_VILLAGES,
  ROAD_CONDITION_META,
  summarizeRoads,
  type RoadCondition,
} from "@/lib/demo-roads";
import {
  getRouteLocations,
  type DemoRouteResult,
  type VehicleKey,
} from "@/lib/demo-routing";
import { adaptCanonicalRouteResponse } from "@/lib/contracts/adapters";
import { calculateRoutes, normalizeApiError } from "@/services";
import { useAppStore } from "@/store/app-store";
import { useNotifications } from "@/hooks/use-notifications";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { RoadIntelligenceMap } from "@/components/emergency/road-intelligence-map";
import { RoadDetailPanel } from "@/components/emergency/road-detail-panel";
import {
  RoutePlannerPanel,
  type RoutePlannerPhase,
} from "@/components/emergency/route-planner-panel";
import { cn } from "@/lib/utils";

type FilterOption = RoadCondition | "all";

export function VillageRoadIntelligence() {
  const setActiveVillageName = useAppStore((state) => state.setActiveVillageName);
  const { notify } = useNotifications();

  const [villageId, setVillageId] = useState<string>(DEMO_VILLAGES[0].id);
  const [conditionFilter, setConditionFilter] = useState<FilterOption>("all");
  const [selectedRoadId, setSelectedRoadId] = useState<string | null>(
    DEMO_VILLAGES[0].roads[0]?.id ?? null,
  );

  const activeVillage = useMemo(
    () => DEMO_VILLAGES.find((v) => v.id === villageId) ?? DEMO_VILLAGES[0],
    [villageId],
  );

  const routeLocations = useMemo(
    () => getRouteLocations(activeVillage),
    [activeVillage],
  );

  // Route planning state
  const [vehicle, setVehicle] = useState<VehicleKey>("ambulance");
  const [originId, setOriginId] = useState<string>(
    () => getRouteLocations(DEMO_VILLAGES[0])[0]?.id ?? "",
  );
  const [destinationId, setDestinationId] = useState<string>(
    () => getRouteLocations(DEMO_VILLAGES[0])[1]?.id ?? "",
  );
  const [avoidRestricted, setAvoidRestricted] = useState<boolean>(false);
  const [routePhase, setRoutePhase] = useState<RoutePlannerPhase>("idle");
  const [routeResult, setRouteResult] = useState<DemoRouteResult | null>(null);
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(null);
  const [routeError, setRouteError] = useState<string | null>(null);

  const summary = useMemo(() => summarizeRoads(activeVillage.roads), [activeVillage.roads]);

  const filteredRoads = useMemo(() => {
    if (conditionFilter === "all") return activeVillage.roads;
    return activeVillage.roads.filter((r) => r.condition === conditionFilter);
  }, [activeVillage.roads, conditionFilter]);

  const selectedRoad = useMemo(
    () => filteredRoads.find((r) => r.id === selectedRoadId) ?? null,
    [filteredRoads, selectedRoadId],
  );

  const handleFilterChange = (nextFilter: FilterOption) => {
    setConditionFilter(nextFilter);
    const matching =
      nextFilter === "all"
        ? activeVillage.roads
        : activeVillage.roads.filter((r) => r.condition === nextFilter);
    if (!matching.some((r) => r.id === selectedRoadId)) {
      setSelectedRoadId(matching[0]?.id ?? null);
    }
  };

  const handleVillageChange = (nextId: string) => {
    const next = DEMO_VILLAGES.find((v) => v.id === nextId);
    if (!next) return;
    const nextLocs = getRouteLocations(next);
    setVillageId(next.id);
    setConditionFilter("all");
    setSelectedRoadId(next.roads[0]?.id ?? null);
    setOriginId(nextLocs[0]?.id ?? "");
    setDestinationId(nextLocs[1]?.id ?? nextLocs[0]?.id ?? "");
    setRouteResult(null);
    setSelectedRouteId(null);
    setRoutePhase("idle");
    setRouteError(null);
    setActiveVillageName(next.name);
    notify({
      title: `Loaded ${next.name} (Demo)`,
      message: `${next.roads.length} illustrative road segments displayed.`,
      variant: "info",
    });
  };

  const handleCalculateRoutes = async (overrideAvoid?: boolean) => {
    const avoid = overrideAvoid ?? avoidRestricted;
    setRoutePhase("calculating");
    setRouteError(null);

    try {
      const response = await calculateRoutes({
        village: activeVillage,
        originId,
        destinationId,
        vehicle,
        avoidRestricted: avoid,
      });

      const origin = routeLocations.find((l) => l.id === originId);
      const destination = routeLocations.find((l) => l.id === destinationId);

      const nextResult: DemoRouteResult =
        response.mode === "mock"
          ? response.result
          : origin && destination
            ? adaptCanonicalRouteResponse(response.result, origin, destination, vehicle)
            : { status: "invalid", reason: "Select valid origin and destination locations." };

      setRouteResult(nextResult);

      if (nextResult.status === "ok") {
        setSelectedRouteId(nextResult.routes[0]?.id ?? null);
        setRoutePhase("success");
        notify({
          title: `Found ${nextResult.routes.length} demo route${nextResult.routes.length === 1 ? "" : "s"}`,
          message: `From ${nextResult.origin.label} to ${nextResult.destination.label} (${vehicle.replace("-", " ")}).`,
          variant: "success",
        });
      } else if (nextResult.status === "invalid") {
        setSelectedRouteId(null);
        setRoutePhase("invalid");
      } else {
        setSelectedRouteId(null);
        setRoutePhase("unreachable");
      }
    } catch (err) {
      const normalized = normalizeApiError(err);
      setSelectedRouteId(null);
      setRouteError(
        normalized.status === 401
          ? "Sign-in required to access this routing endpoint (401)."
          : normalized.status === 403
            ? "Permission denied for this route request (403)."
            : normalized.message,
      );
      setRoutePhase("error");
    }
  };

  const handleSwapLocations = () => {
    const prevOrigin = originId;
    setOriginId(destinationId);
    setDestinationId(prevOrigin);
    setRouteResult(null);
    setSelectedRouteId(null);
    setRoutePhase("idle");
  };

  const handleResetRoutes = () => {
    setVehicle("ambulance");
    setOriginId(routeLocations[0]?.id ?? "");
    setDestinationId(routeLocations[1]?.id ?? routeLocations[0]?.id ?? "");
    setAvoidRestricted(false);
    setRouteResult(null);
    setSelectedRouteId(null);
    setRoutePhase("idle");
    setRouteError(null);
  };

  const handleAvoidRestrictedChange = (avoid: boolean) => {
    setAvoidRestricted(avoid);
    if (routePhase === "success" || routePhase === "unreachable") {
      handleCalculateRoutes(avoid);
    }
  };

  const activeRoutes = routeResult?.status === "ok" ? routeResult.routes : [];
  const originLocation = routeResult?.status === "ok" ? routeResult.origin : null;
  const destinationLocation = routeResult?.status === "ok" ? routeResult.destination : null;

  return (
    <div className="space-y-4">
      <PageHeader
        eyebrow="Emergency Access · Illustrative Demo"
        title="Village Road Intelligence"
        description="Interactive last-mile road accessibility overview highlighting illustrative condition status and vehicle passability."
        className="pb-4"
        actions={
          <div className="flex flex-wrap items-center gap-2.5">
            <Badge variant="warning" className="h-8 rounded-md px-2.5 text-xs font-medium">
              Demo Data
            </Badge>
            <label className="relative inline-flex items-center">
              <span className="sr-only">Select demo village</span>
              <MapPin
                aria-hidden="true"
                className="pointer-events-none absolute left-3 h-3.5 w-3.5 text-[var(--gr-emerald-600)]"
              />
              <select
                value={villageId}
                onChange={(e) => handleVillageChange(e.target.value)}
                className="h-9 appearance-none rounded-lg border border-[var(--gr-border-strong)] bg-[var(--gr-surface)] pr-9 pl-9 text-xs font-semibold text-[var(--gr-navy-900)] shadow-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gr-focus-ring)]/70 cursor-pointer"
              >
                {DEMO_VILLAGES.map((village) => (
                  <option key={village.id} value={village.id}>
                    {village.label}
                  </option>
                ))}
              </select>
              <ChevronDown
                aria-hidden="true"
                className="pointer-events-none absolute right-2.5 h-3.5 w-3.5 text-[var(--gr-text-muted)]"
              />
            </label>
          </div>
        }
      />

      {/* Emergency route-planning interface */}
      <RoutePlannerPanel
        locations={routeLocations}
        originId={originId}
        destinationId={destinationId}
        vehicle={vehicle}
        avoidRestricted={avoidRestricted}
        phase={routePhase}
        result={routeResult}
        selectedRouteId={selectedRouteId}
        errorMessage={routeError}
        onOriginChange={(id) => {
          setOriginId(id);
          if (routePhase !== "idle") setRoutePhase("idle");
        }}
        onDestinationChange={(id) => {
          setDestinationId(id);
          if (routePhase !== "idle") setRoutePhase("idle");
        }}
        onSwap={handleSwapLocations}
        onVehicleChange={(nextVehicle) => {
          setVehicle(nextVehicle);
          setRouteResult(null);
          setSelectedRouteId(null);
          setRoutePhase("idle");
        }}
        onAvoidRestrictedChange={handleAvoidRestrictedChange}
        onCalculate={() => handleCalculateRoutes()}
        onReset={handleResetRoutes}
        onSelectRoute={setSelectedRouteId}
      />

      {/* Restrained summary metrics & condition filter strip */}
      <div className="flex flex-col gap-3 rounded-xl border border-[var(--gr-border)] bg-[var(--gr-surface)] px-4 py-3 shadow-[var(--gr-shadow-xs)] md:flex-row md:items-center md:justify-between">
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
          <div className="inline-flex items-center gap-2">
            <span className="font-display text-lg font-bold leading-none tabular-nums text-[var(--gr-navy-900)]">
              {summary.total}
            </span>
            <span className="text-xs font-medium text-[var(--gr-text-muted)]">
              Mapped segments
            </span>
          </div>
          <div className="inline-flex items-center gap-1.5">
            <span
              aria-hidden="true"
              className="h-2 w-2 shrink-0 rounded-full"
              style={{ backgroundColor: ROAD_CONDITION_META.good.color }}
            />
            <span className="font-display text-lg font-bold leading-none tabular-nums text-[var(--gr-forest-800)]">
              {summary.good}
            </span>
            <span className="text-xs font-medium text-[var(--gr-text-muted)]">Good</span>
          </div>
          <div className="inline-flex items-center gap-1.5">
            <span
              aria-hidden="true"
              className="h-2 w-2 shrink-0 rounded-full"
              style={{ backgroundColor: ROAD_CONDITION_META.warning.color }}
            />
            <span className="font-display text-lg font-bold leading-none tabular-nums text-amber-700">
              {summary.warning}
            </span>
            <span className="text-xs font-medium text-[var(--gr-text-muted)]">Warning</span>
          </div>
          <div className="inline-flex items-center gap-1.5">
            <span
              aria-hidden="true"
              className="h-2 w-2 shrink-0 rounded-full"
              style={{ backgroundColor: ROAD_CONDITION_META.critical.color }}
            />
            <span className="font-display text-lg font-bold leading-none tabular-nums text-red-700">
              {summary.critical}
            </span>
            <span className="text-xs font-medium text-[var(--gr-text-muted)]">Critical</span>
          </div>
          <div className="inline-flex items-center gap-1.5">
            <span
              aria-hidden="true"
              className="h-2 w-2 shrink-0 rounded-full"
              style={{ backgroundColor: ROAD_CONDITION_META.unknown.color }}
            />
            <span className="font-display text-lg font-bold leading-none tabular-nums text-slate-600">
              {summary.unknown}
            </span>
            <span className="text-xs font-medium text-[var(--gr-text-muted)]">Unknown</span>
          </div>
        </div>

        {/* Compact condition filter */}
        <div
          role="group"
          aria-label="Filter road segments by condition"
          className="inline-flex flex-wrap items-center gap-1 rounded-lg border border-[var(--gr-border)] bg-[var(--gr-surface-muted)] p-0.5"
        >
          {(["all", "good", "warning", "critical", "unknown"] as FilterOption[]).map((opt) => {
            const active = conditionFilter === opt;
            const label = opt === "all" ? "All" : ROAD_CONDITION_META[opt].shortLabel;
            return (
              <button
                key={opt}
                type="button"
                aria-pressed={active}
                onClick={() => handleFilterChange(opt)}
                className={cn(
                  "rounded-md px-2.5 py-1 text-[11px] font-semibold transition-colors cursor-pointer",
                  active
                    ? "bg-[var(--gr-surface)] text-[var(--gr-forest-800)] shadow-[var(--gr-shadow-xs)]"
                    : "text-[var(--gr-text-muted)] hover:text-[var(--gr-navy-900)]",
                )}
              >
                {label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Map-first responsive workspace */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-stretch">
        <div className="min-w-0 flex-1">
          <RoadIntelligenceMap
            village={activeVillage}
            selectedRoadId={selectedRoadId}
            onSelectRoad={setSelectedRoadId}
            conditionFilter={conditionFilter}
            routes={activeRoutes}
            selectedRouteId={selectedRouteId}
            originLocation={originLocation}
            destinationLocation={destinationLocation}
          />
        </div>
        <div className="w-full shrink-0 lg:w-[340px] xl:w-[360px]">
          <RoadDetailPanel selectedRoad={selectedRoad} />
        </div>
      </div>

      {/* Full-width scannable road segments selector */}
      <section className="overflow-hidden rounded-xl border border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]">
        <div className="flex items-center justify-between border-b border-[var(--gr-border)]/80 px-4 py-2.5">
          <h2 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
            Road Segments ({filteredRoads.length})
          </h2>
          <span className="text-[11px] text-[var(--gr-text-muted)]">
            Click any segment to highlight on map
          </span>
        </div>
        {filteredRoads.length === 0 ? (
          <div className="p-4">
            <EmptyState
              title="No matching road segments"
              description="No demo segments match the selected condition filter."
              actionLabel="Reset filter"
              onAction={() => handleFilterChange("all")}
            />
          </div>
        ) : (
          <div className="grid gap-2 p-3 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
            {filteredRoads.map((road) => {
              const active = selectedRoad?.id === road.id;
              return (
                <button
                  key={road.id}
                  type="button"
                  onClick={() => setSelectedRoadId(road.id)}
                  className={cn(
                    "flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-left text-xs transition-colors cursor-pointer",
                    active
                      ? "border-[var(--gr-emerald-500)]/50 bg-[var(--gr-emerald-50)] text-[var(--gr-forest-900)]"
                      : "border-[var(--gr-border)] bg-[var(--gr-bg)]/45 text-[var(--gr-text-primary)] hover:border-[var(--gr-border-strong)] hover:bg-[var(--gr-surface-hover)]",
                  )}
                >
                  <span className="flex min-w-0 items-center gap-2">
                    <span
                      aria-hidden="true"
                      className="h-2 w-2 shrink-0 rounded-full"
                      style={{ backgroundColor: ROAD_CONDITION_META[road.condition].color }}
                    />
                    <span className="truncate font-medium">{road.name}</span>
                  </span>
                  <span className="shrink-0 font-mono text-[10.5px] text-[var(--gr-text-muted)]">
                    {road.code}
                  </span>
                </button>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
