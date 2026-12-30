/**
 * Deterministic, ILLUSTRATIVE Monsoon Reachability Simulation model.
 * Uses DEMO_VILLAGES road attributes (condition, surface type, width, vehicle access)
 * to model how simulated rainfall intensity affects passability.
 *
 * NOT a real weather forecast, hydraulic model, or official flood-risk map.
 */

import type {
  DemoVillageDataset,
  RoadSegment,
  RoadVehicleAccess,
  VehicleAccessStatus,
  VillageLandmark,
} from "@/lib/demo-roads";

export type RainfallPresetId = "dry" | "light" | "moderate" | "heavy" | "extreme";

export type AccessibilityStatus = "accessible" | "partial" | "inaccessible";

export type FloodRiskLevel = "low" | "moderate" | "high" | "severe";

export interface RainfallPreset {
  id: RainfallPresetId;
  label: string;
  severity: number; // Synthetic severity index (0-100)
  description: string;
}

export const RAINFALL_PRESETS: RainfallPreset[] = [
  {
    id: "dry",
    label: "Baseline",
    severity: 0,
    description: "No simulated monsoon stress (baseline demo data).",
  },
  {
    id: "light",
    label: "Light",
    severity: 20,
    description: "Light synthetic stress causing mild softening on unpaved tracks.",
  },
  {
    id: "moderate",
    label: "Moderate",
    severity: 45,
    description: "Moderate synthetic stress impacting gravel, mud, and low-lying crossings.",
  },
  {
    id: "heavy",
    label: "Heavy",
    severity: 70,
    description: "Heavy synthetic stress causing widespread waterlogging risk.",
  },
  {
    id: "extreme",
    label: "Extreme",
    severity: 95,
    description: "Extreme synthetic stress restricting vulnerable corridors.",
  },
];

export const ACCESSIBILITY_META: Record<
  AccessibilityStatus,
  { label: string; shortLabel: string; color: string }
> = {
  accessible: {
    label: "Accessible",
    shortLabel: "Accessible",
    color: "#10b981",
  },
  partial: {
    label: "Partially Accessible",
    shortLabel: "Partial",
    color: "#e9a23b",
  },
  inaccessible: {
    label: "Inaccessible",
    shortLabel: "Inaccessible",
    color: "#ef4444",
  },
};

export interface SimulatedRoadResult {
  road: RoadSegment;
  baselineStatus: AccessibilityStatus;
  simulatedStatus: AccessibilityStatus;
  worsened: boolean;
  newlyInaccessible: boolean;
  floodRisk: FloodRiskLevel;
  riskScore: number; // 0-100 deterministic index
  riskReason: string;
  simulatedVehicles: RoadVehicleAccess;
}

export interface AtRiskLandmark {
  landmark: VillageLandmark;
  affectedRoads: string[];
  severity: "warning" | "critical";
}

function getBaselineStatus(road: RoadSegment): AccessibilityStatus {
  if (road.condition === "critical") return "inaccessible";
  if (road.condition === "warning" || road.condition === "unknown") return "partial";
  return "accessible";
}

function getSurfaceSensitivity(surfaceType: string): number {
  const s = surfaceType.toLowerCase();
  if (s.includes("causeway") || s.includes("mud")) return 1.0;
  if (s.includes("brick") || s.includes("damaged") || s.includes("earth")) return 0.78;
  if (s.includes("unverified")) return 0.72;
  if (s.includes("gravel") || s.includes("macadam")) return 0.56;
  if (s.includes("concrete")) return 0.22;
  if (s.includes("asphalt") || s.includes("paved")) return 0.28;
  return 0.5;
}

function getConditionBaseRisk(condition: RoadSegment["condition"]): number {
  if (condition === "critical") return 68;
  if (condition === "warning") return 34;
  if (condition === "unknown") return 28;
  return 8;
}

function degradeVehicleAccess(
  status: VehicleAccessStatus,
  steps: number,
): VehicleAccessStatus {
  if (steps <= 0 || status === "restricted") return status;
  if (status === "unknown") return steps >= 2 ? "restricted" : "caution";
  if (status === "passable") return steps >= 2 ? "restricted" : "caution";
  return "restricted";
}

function buildRiskReason(
  road: RoadSegment,
  severity: number,
  simulatedStatus: AccessibilityStatus,
  baselineStatus: AccessibilityStatus,
): string {
  if (severity <= 0) {
    return "Baseline demo condition with no simulated monsoon severity applied.";
  }
  const surface = road.surfaceType;
  if (simulatedStatus === "inaccessible" && baselineStatus !== "inaccessible") {
    return `Synthetic severity ${severity}/100 pushes ${surface.toLowerCase()} corridor past safe passability threshold.`;
  }
  if (simulatedStatus === "inaccessible") {
    return `Already critical at baseline; synthetic severity ${severity}/100 compounds waterlogging/damage risk.`;
  }
  if (simulatedStatus === "partial" && baselineStatus === "accessible") {
    return `Elevated synthetic severity (${severity}/100) introduces surface caution on ${surface.toLowerCase()}.`;
  }
  if (simulatedStatus === "partial") {
    return `Remains partially passable with caution at synthetic severity ${severity}/100.`;
  }
  return `Durable ${surface.toLowerCase()} corridor maintains simulated passability at severity ${severity}/100.`;
}

export function simulateRoad(
  road: RoadSegment,
  severity: number,
): SimulatedRoadResult {
  const baselineStatus = getBaselineStatus(road);
  // Genuine synthetic severity scale (0-100)
  const clampedSeverity = Math.max(0, Math.min(100, severity));
  const severityFactor = clampedSeverity / 100;
  const surfaceSensitivity = getSurfaceSensitivity(road.surfaceType);
  const baseRisk = getConditionBaseRisk(road.condition);

  const rawScore =
    clampedSeverity === 0
      ? baseRisk
      : baseRisk + severityFactor * surfaceSensitivity * (100 - baseRisk);
  const riskScore = Math.round(Math.max(0, Math.min(100, rawScore)));

  let simulatedStatus: AccessibilityStatus = baselineStatus;
  if (clampedSeverity > 0) {
    if (riskScore >= 72) simulatedStatus = "inaccessible";
    else if (riskScore >= 38) simulatedStatus = "partial";
    else simulatedStatus = "accessible";
  }

  // Ensure higher severity never improves a road above baseline
  const rank: Record<AccessibilityStatus, number> = {
    accessible: 0,
    partial: 1,
    inaccessible: 2,
  };
  if (rank[simulatedStatus] < rank[baselineStatus]) {
    simulatedStatus = baselineStatus;
  }

  const floodRisk: FloodRiskLevel =
    riskScore >= 80
      ? "severe"
      : riskScore >= 60
        ? "high"
        : riskScore >= 35
          ? "moderate"
          : "low";

  const degradationSteps = rank[simulatedStatus] - rank[baselineStatus];
  const heavyDegrade =
    clampedSeverity >= 70 && surfaceSensitivity >= 0.55 ? 1 : 0;

  const simulatedVehicles: RoadVehicleAccess = {
    twoWheeler: degradeVehicleAccess(
      road.vehicleAccess.twoWheeler,
      simulatedStatus === "inaccessible" ? Math.max(1, degradationSteps) : degradationSteps,
    ),
    car: degradeVehicleAccess(
      road.vehicleAccess.car,
      simulatedStatus === "inaccessible" ? 2 : degradationSteps + heavyDegrade,
    ),
    ambulance: degradeVehicleAccess(
      road.vehicleAccess.ambulance,
      simulatedStatus === "inaccessible" ? 2 : degradationSteps + heavyDegrade,
    ),
    truck: degradeVehicleAccess(
      road.vehicleAccess.truck,
      simulatedStatus === "inaccessible" ? 2 : degradationSteps + (clampedSeverity >= 45 ? 1 : 0),
    ),
  };

  return {
    road,
    baselineStatus,
    simulatedStatus,
    worsened: rank[simulatedStatus] > rank[baselineStatus],
    newlyInaccessible:
      baselineStatus !== "inaccessible" && simulatedStatus === "inaccessible",
    floodRisk,
    riskScore,
    riskReason: buildRiskReason(road, clampedSeverity, simulatedStatus, baselineStatus),
    simulatedVehicles,
  };
}

export function runVillageSimulation(
  village: DemoVillageDataset,
  severity: number,
): SimulatedRoadResult[] {
  return village.roads.map((road) => simulateRoad(road, severity));
}

export function summarizeSimulation(results: SimulatedRoadResult[]) {
  const total = results.length;
  const baseline = { accessible: 0, partial: 0, inaccessible: 0 };
  const simulated = { accessible: 0, partial: 0, inaccessible: 0 };
  const newlyInaccessible: SimulatedRoadResult[] = [];
  let worsenedCount = 0;

  for (const item of results) {
    baseline[item.baselineStatus] += 1;
    simulated[item.simulatedStatus] += 1;
    if (item.worsened) worsenedCount += 1;
    if (item.newlyInaccessible) newlyInaccessible.push(item);
  }

  const pct = (n: number) => (total > 0 ? Math.round((n / total) * 100) : 0);

  return {
    total,
    baseline: {
      ...baseline,
      accessiblePct: pct(baseline.accessible),
      partialPct: pct(baseline.partial),
      inaccessiblePct: pct(baseline.inaccessible),
    },
    simulated: {
      ...simulated,
      accessiblePct: pct(simulated.accessible),
      partialPct: pct(simulated.partial),
      inaccessiblePct: pct(simulated.inaccessible),
    },
    worsenedCount,
    newlyInaccessible,
  };
}

export function findAtRiskLandmarks(
  village: DemoVillageDataset,
  results: SimulatedRoadResult[],
): AtRiskLandmark[] {
  const affected: AtRiskLandmark[] = [];

  for (const lm of village.landmarks) {
    const [lmLng, lmLat] = lm.coordinates;
    const nearby = results.filter((res) =>
      res.road.coordinates.some(([lng, lat]) => {
        const dLng = lng - lmLng;
        const dLat = lat - lmLat;
        return Math.sqrt(dLng * dLng + dLat * dLat) <= 0.0055;
      }),
    );

    const inaccessibleNearby = nearby.filter(
      (r) => r.simulatedStatus === "inaccessible",
    );
    const partialNearby = nearby.filter((r) => r.simulatedStatus === "partial");

    if (inaccessibleNearby.length > 0) {
      affected.push({
        landmark: lm,
        affectedRoads: inaccessibleNearby.map((r) => r.road.code),
        severity: "critical",
      });
    } else if (partialNearby.length >= 2) {
      affected.push({
        landmark: lm,
        affectedRoads: partialNearby.map((r) => r.road.code),
        severity: "warning",
      });
    }
  }

  return affected;
}

export function buildScenarioComparison(village: DemoVillageDataset) {
  return RAINFALL_PRESETS.map((preset) => {
    const res = runVillageSimulation(village, preset.severity);
    const sum = summarizeSimulation(res);
    return {
      presetId: preset.id,
      scenario: preset.label,
      severity: preset.severity,
      accessible: sum.simulated.accessible,
      partial: sum.simulated.partial,
      inaccessible: sum.simulated.inaccessible,
      accessiblePct: sum.simulated.accessiblePct,
    };
  });
}

export function getRainfallLabel(severity: number): string {
  if (severity <= 0) return "Baseline (Dry)";
  if (severity < 30) return "Light Severity";
  if (severity < 60) return "Moderate Severity";
  if (severity < 85) return "Heavy Severity";
  return "Extreme Severity";
}
