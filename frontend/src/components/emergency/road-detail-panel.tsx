"use client";

import {
  Ambulance,
  Bike,
  Calendar,
  Car,
  Info,
  Ruler,
  Truck,
} from "lucide-react";
import {
  ROAD_CONDITION_META,
  type RoadCondition,
  type RoadSegment,
  type VehicleAccessStatus,
} from "@/lib/demo-roads";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";

interface RoadDetailPanelProps {
  selectedRoad: RoadSegment | null;
}

const CONDITION_BADGE_VARIANT: Record<
  RoadCondition,
  "emerald" | "warning" | "danger" | "muted"
> = {
  good: "emerald",
  warning: "warning",
  critical: "danger",
  unknown: "muted",
};

const ACCESS_LABEL: Record<VehicleAccessStatus, { text: string; className: string }> = {
  passable: {
    text: "Passable",
    className: "border-emerald-200 bg-[var(--gr-emerald-50)] text-emerald-800",
  },
  caution: {
    text: "Caution",
    className: "border-[var(--gr-warning-border)] bg-[var(--gr-warning-bg)] text-[var(--gr-warning-fg)]",
  },
  restricted: {
    text: "Restricted",
    className: "border-[var(--gr-danger-border)] bg-[var(--gr-danger-bg)] text-[var(--gr-danger-fg)]",
  },
  unknown: {
    text: "Unknown",
    className: "border-[var(--gr-border)] bg-[var(--gr-surface-muted)] text-[var(--gr-text-muted)]",
  },
};

export function RoadDetailPanel({
  selectedRoad,
}: RoadDetailPanelProps) {
  return (
    <Card className="flex h-full flex-col border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]">
        <CardHeader className="border-b border-[var(--gr-border)]/80 pb-3.5">
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <p className="font-mono text-[11px] font-medium text-[var(--gr-text-muted)]">
                {selectedRoad ? selectedRoad.code : "No segment selected"}
              </p>
              <CardTitle className="mt-0.5 truncate text-[16px] text-[var(--gr-navy-900)]">
                {selectedRoad ? selectedRoad.name : "Select a road segment"}
              </CardTitle>
            </div>
            {selectedRoad ? (
              <Badge
                variant={CONDITION_BADGE_VARIANT[selectedRoad.condition]}
                className="shrink-0"
              >
                {ROAD_CONDITION_META[selectedRoad.condition].shortLabel}
              </Badge>
            ) : null}
          </div>
        </CardHeader>

        <CardContent className="space-y-4 pt-4">
          {selectedRoad ? (
            <>
              {/* Demo disclosure banner */}
              <div className="flex items-start gap-2 rounded-lg border border-[var(--gr-warning-border)] bg-[var(--gr-warning-bg)]/70 px-3 py-2 text-[11px] leading-relaxed text-[var(--gr-warning-fg)]">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span>
                  Illustrative <strong>demo data</strong> — not live, verified, or official routing advice.
                </span>
              </div>

              {/* Technical metrics */}
              <dl className="grid grid-cols-2 gap-2.5">
                <div className="rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)]/60 p-2.5">
                  <dt className="flex items-center gap-1 text-[10.5px] font-medium uppercase tracking-wider text-[var(--gr-text-muted)]">
                    <Ruler className="h-3 w-3" />
                    Length (Demo)
                  </dt>
                  <dd className="mt-1 font-mono text-sm font-semibold text-[var(--gr-navy-900)]">
                    {selectedRoad.lengthKm.toFixed(1)} km
                  </dd>
                </div>

                <div className="rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)]/60 p-2.5">
                  <dt className="text-[10.5px] font-medium uppercase tracking-wider text-[var(--gr-text-muted)]">
                    Est. Width
                  </dt>
                  <dd className="mt-1 font-mono text-sm font-semibold text-[var(--gr-navy-900)]">
                    {selectedRoad.widthMeters ? `${selectedRoad.widthMeters.toFixed(1)} m` : "Unknown"}
                  </dd>
                </div>

                <div className="col-span-2 rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)]/60 px-3 py-2">
                  <dt className="text-[10.5px] font-medium uppercase tracking-wider text-[var(--gr-text-muted)]">
                    Surface Type
                  </dt>
                  <dd className="mt-0.5 text-xs font-semibold text-[var(--gr-navy-900)]">
                    {selectedRoad.surfaceType}
                  </dd>
                </div>

                <div className="col-span-2 flex items-center justify-between rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)]/60 px-3 py-2">
                  <dt className="flex items-center gap-1.5 text-[11px] font-medium text-[var(--gr-text-muted)]">
                    <Calendar className="h-3.5 w-3.5" />
                    Last Inspected (Demo)
                  </dt>
                  <dd className="font-mono text-[11px] font-medium text-[var(--gr-text-secondary)]">
                    {selectedRoad.lastInspected}
                  </dd>
                </div>
              </dl>

              {/* Condition summary */}
              <div className="space-y-1">
                <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
                  Condition Summary
                </h4>
                <p className="text-xs leading-relaxed text-[var(--gr-text-secondary)]">
                  {selectedRoad.summary}
                </p>
              </div>

              {/* Vehicle accessibility matrix */}
              <div className="space-y-2">
                <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
                  Vehicle Accessibility (Demo)
                </h4>
                <div className="grid grid-cols-2 gap-2">
                  {[
                    { key: "twoWheeler", label: "Two-Wheeler", icon: Bike, status: selectedRoad.vehicleAccess.twoWheeler },
                    { key: "car", label: "Car / Jeep", icon: Car, status: selectedRoad.vehicleAccess.car },
                    { key: "ambulance", label: "Ambulance", icon: Ambulance, status: selectedRoad.vehicleAccess.ambulance },
                    { key: "truck", label: "Heavy", icon: Truck, status: selectedRoad.vehicleAccess.truck },
                  ].map((item) => {
                    const Icon = item.icon;
                    const meta = ACCESS_LABEL[item.status];
                    return (
                      <div
                        key={item.key}
                        className={cn(
                          "flex flex-col gap-0.5 rounded-md border px-2.5 py-2 text-[11px]",
                          meta.className,
                        )}
                      >
                        <span className="inline-flex items-center gap-1.5 font-medium opacity-90">
                          <Icon className="h-3.5 w-3.5 shrink-0" />
                          <span className="truncate">{item.label}</span>
                        </span>
                        <span className="pl-5 text-[11.5px] font-semibold leading-tight">
                          {meta.text}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            </>
          ) : (
            <p className="py-4 text-center text-xs text-[var(--gr-text-muted)]">
              Click any road line on the map or pick a segment below to inspect illustrative details.
            </p>
          )}
        </CardContent>
      </Card>
  );
}
