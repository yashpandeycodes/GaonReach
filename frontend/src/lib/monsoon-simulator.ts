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
  rainfallMmHr: number;
  description: string;
}

export const RAINFALL_PRESETS: RainfallPreset[] = [
  {
    id: "dry",
    label: "Baseline",
    rainfallMmHr: 0,
    description: "No simulated rainfall (matches baseline demo data).",
  },
  {
    id: "light",
    label: "Light",
    rainfallMmHr: 15,
    description: "Light drizzle causing mild softening on unpaved tracks.",
  },
  {
    id: "moderate",
    label: "Moderate",
    rainfallMmHr: 40,
    description: "Steady rain impacting gravel, mud, and low-lying crossings.",
  },
  {
    id: "heavy",
    label: "Heavy",
    rainfallMmHr: 75,
    description: "Heavy monsoon downpour causing widespread waterlogging risk.",
  },
  {
    id: "extreme",
    label: "Extreme",
    rainfallMmHr: 110,
    description: "Severe cloudburst scenario restricting vulnerable corridors.",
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
  rainfallMmHr: number,
  simulatedStatus: AccessibilityStatus,
  baselineStatus: AccessibilityStatus,
): string {
  if (rainfallMmHr <= 0) {
    return "Baseline demo condition with no simulated rainfall applied.";
  }
  const surface = road.surfaceType;
  if (simulatedStatus === "inaccessible" && baselineStatus !== "inaccessible") {
    return `Simulated ${rainfallMmHr} mm/hr rainfall pushes ${surface.toLowerCase()} corridor past safe passability threshold.`;
  }
  if (simulatedStatus === "inaccessible") {
    return `Already critical at baseline; simulated ${rainfallMmHr} mm/hr rain compounds waterlogging/damage risk.`;
  }
  if (simulatedStatus === "partial" && baselineStatus === "accessible") {
    return `Elevated ${rainfallMmHr} mm/hr rainfall introduces surface caution on ${surface.toLowerCase()}.`;
  }
  if (simulatedStatus === "partial") {
    return `Remains partially passable with caution under ${rainfallMmHr} mm/hr rainfall.`;
  }
  return `Durable ${surface.toLowerCase()} corridor maintains simulated passability at ${rainfallMmHr} mm/hr.`;
}

export function simulateRoad(
  road: RoadSegment,
  rainfallMmHr: number,
): SimulatedRoadResult {
  const baselineStatus = getBaselineStatus(road);
  const clampedRain = Math.max(0, Math.min(120, rainfallMmHr));
  // Normalize strictly onto 0..1 across the full 0..120 mm/hr slider range
  const rainFactor = clampedRain / 120;
  const surfaceSensitivity = getSurfaceSensitivity(road.surfaceType);
  const baseRisk = getConditionBaseRisk(road.condition);

  const rawScore =
    clampedRain === 0
      ? baseRisk
      : baseRisk + rainFactor * surfaceSensitivity * (100 - baseRisk);
  const riskScore = Math.round(Math.max(0, Math.min(100, rawScore)));

  let simulatedStatus: AccessibilityStatus = baselineStatus;
  if (clampedRain > 0) {
    if (riskScore >= 72) simulatedStatus = "inaccessible";
    else if (riskScore >= 38) simulatedStatus = "partial";
    else simulatedStatus = "accessible";
  }

  // Ensure rainfall never improves a road above baseline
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
    clampedRain >= 75 && surfaceSensitivity >= 0.55 ? 1 : 0;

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
      simulatedStatus === "inaccessible" ? 2 : degradationSteps + (clampedRain >= 40 ? 1 : 0),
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
    riskReason: buildRiskReason(road, clampedRain, simulatedStatus, baselineStatus),
    simulatedVehicles,
  };
}

export function runVillageSimulation(
  village: DemoVillageDataset,
  rainfallMmHr: number,
): SimulatedRoadResult[] {
  return village.roads.map((road) => simulateRoad(road, rainfallMmHr));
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
    const res = runVillageSimulation(village, preset.rainfallMmHr);
    const sum = summarizeSimulation(res);
    return {
      presetId: preset.id,
      scenario: preset.label,
      rainfallMmHr: preset.rainfallMmHr,
      accessible: sum.simulated.accessible,
      partial: sum.simulated.partial,
      inaccessible: sum.simulated.inaccessible,
      accessiblePct: sum.simulated.accessiblePct,
    };
  });
}

export function getRainfallLabel(rainfallMmHr: number): string {
  if (rainfallMmHr <= 0) return "Baseline (Dry)";
  if (rainfallMmHr < 25) return "Light Rainfall";
  if (rainfallMmHr < 60) return "Moderate Rainfall";
  if (rainfallMmHr < 95) return "Heavy Monsoon";
  return "Extreme Cloudburst";
}
