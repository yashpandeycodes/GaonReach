/**
 * Explicit DTO -> UI model adapters separating canonical backend shapes
 * from existing GaonReach frontend presentation components.
 */

import {
  fromCanonicalWorkflowStatus,
  type CanonicalVehicleCategory,
} from "@/lib/contracts/enums";
import type {
  CanonicalReportSummary,
  CanonicalRouteCalculateResponse,
  CanonicalRouteItem,
} from "@/lib/contracts/types";
import type {
  DemoRouteResult,
  RouteLocationOption,
  RouteOption,
  RouteWarning,
  VehicleKey,
} from "@/lib/demo-routing";
import type { CitizenReport, ReportCategory } from "@/lib/mock-reports";

const KNOWN_CATEGORIES = new Set<ReportCategory>([
  "waterlogging",
  "pothole",
  "obstruction",
  "muddy",
  "damage",
  "narrow",
]);

/**
 * Converts a canonical backend route item into the UI RouteOption model.
 * IMPORTANT: Preserves `estimated_duration_s: null` as `etaMinutes: null`.
 * Never fabricates an ETA when the backend omits it.
 */
export function adaptCanonicalRouteItem(
  item: CanonicalRouteItem,
  index: number,
): RouteOption {
  const warnings: RouteWarning[] = [
    ...item.warnings.map((msg, i) => ({
      id: `${item.route_id}-warn-${i}`,
      roadCode: item.segment_ids[0] ?? "ROUTE",
      roadName: item.label,
      kind: "warning" as const,
      severity: "warning" as const,
      message: msg,
    })),
    ...item.uncertainty_flags.map((flag, i) => ({
      id: `${item.route_id}-unc-${i}`,
      roadCode: flag.includes(":") ? flag.split(":")[1] : "CHECK",
      roadName: item.label,
      kind: "unknown" as const,
      severity: "info" as const,
      message: flag.replace(/_/g, " "),
    })),
  ];

  const hasRestrictions = item.restrictions.length > 0;
  const overallStatus: RouteOption["overallStatus"] = hasRestrictions
    ? "restricted"
    : warnings.length > 0
      ? "caution"
      : "passable";

  return {
    id: item.route_id,
    rank: index,
    label: item.label,
    isPrimary: item.role === "primary",
    roadIds: item.segment_ids,
    roadCodes: item.segment_ids,
    roadNames: item.segment_ids,
    coordinates: item.geometry.coordinates,
    distanceKm: Number((item.total_distance_m / 1000).toFixed(2)),
    etaMinutes:
      item.estimated_duration_s === null
        ? null
        : Math.max(1, Math.round(item.estimated_duration_s / 60)),
    criticalCount: item.restrictions.length,
    warningCount: item.warnings.length,
    unknownCount: item.uncertainty_flags.length,
    restrictedCount: item.restrictions.length,
    overallStatus,
    warnings,
    isDemo: true,
  };
}

export function adaptCanonicalRouteResponse(
  resp: CanonicalRouteCalculateResponse,
  origin: RouteLocationOption,
  destination: RouteLocationOption,
  vehicle: VehicleKey | CanonicalVehicleCategory,
): DemoRouteResult {
  const uiVehicle: VehicleKey =
    vehicle === "two_wheeler"
      ? "two-wheeler"
      : vehicle === "fire_truck"
        ? "truck"
        : vehicle;

  const items: CanonicalRouteItem[] = [];
  if (resp.recommended_route) items.push(resp.recommended_route);
  items.push(...resp.alternatives);

  if (items.length === 0) {
    return {
      status: "unreachable",
      reason:
        resp.warnings[0] ||
        resp.reason_code ||
        "No feasible route returned by the routing service.",
      origin,
      destination,
      vehicle: uiVehicle,
    };
  }

  return {
    status: "ok",
    origin,
    destination,
    vehicle: uiVehicle,
    routes: items.map((item, idx) => adaptCanonicalRouteItem(item, idx)),
    isDemo: true,
  };
}

export function adaptCanonicalReportSummary(
  summary: CanonicalReportSummary,
): CitizenReport {
  const category: ReportCategory = KNOWN_CATEGORIES.has(
    summary.issue_category as ReportCategory,
  )
    ? (summary.issue_category as ReportCategory)
    : "damage";

  return {
    id: summary.report_id,
    villageId: summary.village_id,
    villageName: summary.village_id,
    roadCode: summary.segment_id ?? "UNMAPPED",
    roadName: summary.segment_id ?? "Reported Segment",
    landmark: "",
    category,
    severity: "medium",
    status: fromCanonicalWorkflowStatus(summary.workflow_status),
    description: summary.description,
    submittedAt: summary.observed_at,
    updatedAt: summary.created_at ?? summary.observed_at,
    submittedBy: "Community Reporter",
    coordinates: null,
    attachments: [],
    timeline: [
      {
        id: `tl-${summary.report_id}`,
        label: "Report Recorded",
        timestamp: summary.observed_at,
        detail: `Workflow: ${summary.workflow_status} · Verification: ${summary.verification_status}`,
        state: "completed",
      },
    ],
    isMine: false,
    isMock: true,
  };
}
