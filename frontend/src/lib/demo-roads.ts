import { CANONICAL_V001_VILLAGE } from "@/lib/canonical-village";

/**
 * Illustrative DEMO road-network datasets for Milestone 3 (Village Road Intelligence).
 * All coordinates, inspections, and accessibility statuses are synthetic demo data
 * — NOT live, official, or field-verified information.
 *
 * Designed to swap cleanly with Member 2's API contracts in later integration phases.
 */

export type RoadCondition = "good" | "warning" | "critical" | "unknown";

export type VehicleAccessStatus = "passable" | "caution" | "restricted" | "unknown";

export interface RoadVehicleAccess {
  twoWheeler: VehicleAccessStatus;
  car: VehicleAccessStatus;
  ambulance: VehicleAccessStatus;
  truck: VehicleAccessStatus;
}

export interface RoadSegment {
  id: string;
  code: string;
  name: string;
  condition: RoadCondition;
  lengthKm: number;
  surfaceType: string;
  widthMeters: number | null;
  lastInspected: string;
  summary: string;
  vehicleAccess: RoadVehicleAccess;
  coordinates: [number, number][]; // [lng, lat]
  isDemo: true;
}

export interface VillageLandmark {
  id: string;
  name: string;
  kind: "village" | "health" | "school" | "hub";
  coordinates: [number, number]; // [lng, lat]
}

export interface DemoVillageDataset {
  id: string;
  name: string;
  label: string;
  region: string;
  center: [number, number];
  bounds: [[number, number], [number, number]]; // [[swLng, swLat], [neLng, neLat]]
  footprint: [number, number][]; // Subtle polygon zone
  landmarks: VillageLandmark[];
  roads: RoadSegment[];
  isDemo: true;
}

export const ROAD_CONDITION_META: Record<
  RoadCondition,
  { label: string; shortLabel: string; color: string; description: string }
> = {
  good: {
    label: "Good Condition",
    shortLabel: "Good",
    color: "#10b981",
    description: "Clear surface suitable for routine access.",
  },
  warning: {
    label: "Moderate / Warning",
    shortLabel: "Warning",
    color: "#e9a23b",
    description: "Partial narrowing, mud, or surface wear reported.",
  },
  critical: {
    label: "Critical / Restricted",
    shortLabel: "Critical",
    color: "#ef4444",
    description: "Severe waterlogging, obstruction, or damage risk.",
  },
  unknown: {
    label: "Unknown / Unverified",
    shortLabel: "Unknown",
    color: "#94a3b8",
    description: "No recent illustrative observation available.",
  },
};

export const DEMO_VILLAGES: DemoVillageDataset[] = [
  CANONICAL_V001_VILLAGE,
  {
    id: "rampur-demo",
    name: "Rampur Pilot Cluster",
    label: "Rampur Pilot Cluster (Demo)",
    region: "Sample Block · Illustrative",
    center: [78.962, 21.148],
    bounds: [
      [78.943, 21.135],
      [78.981, 21.161],
    ],
    footprint: [
      [78.95, 21.141],
      [78.972, 21.14],
      [78.976, 21.152],
      [78.966, 21.157],
      [78.951, 21.155],
      [78.947, 21.147],
      [78.95, 21.141],
    ],
    landmarks: [
      { id: "lm-rampur-main", name: "Rampur Gram", kind: "village", coordinates: [78.961, 21.148] },
      { id: "lm-phc", name: "Primary Health Center", kind: "health", coordinates: [78.972, 21.151] },
      { id: "lm-school", name: "Govt. High School", kind: "school", coordinates: [78.954, 21.152] },
      { id: "lm-tola", name: "East Tola", kind: "hub", coordinates: [78.971, 21.142] },
      { id: "lm-chowk", name: "West Chowk", kind: "hub", coordinates: [78.949, 21.145] },
    ],
    roads: [
      {
        id: "rd-rmp-01",
        code: "RMP-01",
        name: "Main Approach Road",
        condition: "good",
        lengthKm: 1.8,
        surfaceType: "Paved Asphalt",
        widthMeters: 5.5,
        lastInspected: "2026-12-18",
        summary: "Clear two-lane approach connecting the highway junction to Rampur central chowk.",
        vehicleAccess: { twoWheeler: "passable", car: "passable", ambulance: "passable", truck: "passable" },
        coordinates: [
          [78.945, 21.143],
          [78.951, 21.145],
          [78.957, 21.147],
          [78.962, 21.148],
        ],
        isDemo: true,
      },
      {
        id: "rd-rmp-02",
        code: "RMP-02",
        name: "PHC Connector Link",
        condition: "good",
        lengthKm: 1.2,
        surfaceType: "Concrete (CC)",
        widthMeters: 4.8,
        lastInspected: "2026-12-20",
        summary: "Firm concrete corridor linking the central square to the Primary Health Center.",
        vehicleAccess: { twoWheeler: "passable", car: "passable", ambulance: "passable", truck: "caution" },
        coordinates: [
          [78.962, 21.148],
          [78.967, 21.1495],
          [78.972, 21.151],
          [78.976, 21.153],
        ],
        isDemo: true,
      },
      {
        id: "rd-rmp-03",
        code: "RMP-03",
        name: "School Lane North",
        condition: "warning",
        lengthKm: 0.9,
        surfaceType: "Gravel / Macadam",
        widthMeters: 3.4,
        lastInspected: "2026-12-12",
        summary: "Uneven shoulder and partial surface rutting near the school gate culvert.",
        vehicleAccess: { twoWheeler: "passable", car: "caution", ambulance: "caution", truck: "restricted" },
        coordinates: [
          [78.962, 21.148],
          [78.958, 21.151],
          [78.954, 21.1525],
          [78.951, 21.155],
        ],
        isDemo: true,
      },
      {
        id: "rd-rmp-04",
        code: "RMP-04",
        name: "Low-Lying Nala Crossing",
        condition: "critical",
        lengthKm: 0.7,
        surfaceType: "Unpaved / Mud",
        widthMeters: 2.9,
        lastInspected: "2026-12-26",
        summary: "Simulated waterlogging and soft mud banks restrict four-wheel emergency entry.",
        vehicleAccess: { twoWheeler: "caution", car: "restricted", ambulance: "restricted", truck: "restricted" },
        coordinates: [
          [78.962, 21.148],
          [78.964, 21.1445],
          [78.9675, 21.1425],
          [78.971, 21.142],
        ],
        isDemo: true,
      },
      {
        id: "rd-rmp-05",
        code: "RMP-05",
        name: "East Tola Bypass",
        condition: "good",
        lengthKm: 1.4,
        surfaceType: "Paved Asphalt",
        widthMeters: 4.5,
        lastInspected: "2026-12-19",
        summary: "Higher-elevation bypass connecting PHC directly to East Tola settlements.",
        vehicleAccess: { twoWheeler: "passable", car: "passable", ambulance: "passable", truck: "caution" },
        coordinates: [
          [78.972, 21.151],
          [78.974, 21.147],
          [78.973, 21.1435],
          [78.971, 21.142],
        ],
        isDemo: true,
      },
      {
        id: "rd-rmp-06",
        code: "RMP-06",
        name: "West Canal Service Track",
        condition: "warning",
        lengthKm: 1.1,
        surfaceType: "Compacted Earth",
        widthMeters: 3.1,
        lastInspected: "2026-12-10",
        summary: "Narrow embankment path; usable in dry weather with caution for wider vehicles.",
        vehicleAccess: { twoWheeler: "passable", car: "caution", ambulance: "restricted", truck: "restricted" },
        coordinates: [
          [78.949, 21.145],
          [78.95, 21.1495],
          [78.952, 21.152],
          [78.954, 21.1525],
        ],
        isDemo: true,
      },
      {
        id: "rd-rmp-07",
        code: "RMP-07",
        name: "South Farm Trail",
        condition: "unknown",
        lengthKm: 0.8,
        surfaceType: "Unverified Track",
        widthMeters: null,
        lastInspected: "No recent demo record",
        summary: "Insufficient illustrative observations to confirm width or surface passability.",
        vehicleAccess: { twoWheeler: "unknown", car: "unknown", ambulance: "unknown", truck: "unknown" },
        coordinates: [
          [78.951, 21.145],
          [78.955, 21.1405],
          [78.961, 21.1385],
          [78.9675, 21.1425],
        ],
        isDemo: true,
      },
      {
        id: "rd-rmp-08",
        code: "RMP-08",
        name: "Market Inner Loop",
        condition: "critical",
        lengthKm: 0.5,
        surfaceType: "Brick / Damaged",
        widthMeters: 2.5,
        lastInspected: "2026-12-27",
        summary: "Severe surface subsidence and encroachment narrowing clearance below ambulance width.",
        vehicleAccess: { twoWheeler: "passable", car: "restricted", ambulance: "restricted", truck: "restricted" },
        coordinates: [
          [78.957, 21.147],
          [78.959, 21.1445],
          [78.964, 21.1445],
        ],
        isDemo: true,
      },
      {
        id: "rd-rmp-09",
        code: "RMP-09",
        name: "North Ridge Feeder",
        condition: "good",
        lengthKm: 1.5,
        surfaceType: "Paved Asphalt",
        widthMeters: 4.2,
        lastInspected: "2026-12-22",
        summary: "Well-drained northern feeder offering alternative access to the school sector.",
        vehicleAccess: { twoWheeler: "passable", car: "passable", ambulance: "passable", truck: "caution" },
        coordinates: [
          [78.951, 21.155],
          [78.959, 21.157],
          [78.967, 21.156],
          [78.972, 21.151],
        ],
        isDemo: true,
      },
      {
        id: "rd-rmp-10",
        code: "RMP-10",
        name: "East Culvert Spur",
        condition: "warning",
        lengthKm: 0.6,
        surfaceType: "Gravel",
        widthMeters: 3.3,
        lastInspected: "2026-12-14",
        summary: "Minor aggregate washout reported near the eastern drainage channel.",
        vehicleAccess: { twoWheeler: "passable", car: "caution", ambulance: "caution", truck: "restricted" },
        coordinates: [
          [78.971, 21.142],
          [78.975, 21.1405],
          [78.978, 21.139],
        ],
        isDemo: true,
      },
    ],
    isDemo: true,
  },
  {
    id: "devpur-demo",
    name: "Devpur Valley Cluster",
    label: "Devpur Valley Cluster (Demo)",
    region: "Sample Block · Illustrative",
    center: [79.028, 21.186],
    bounds: [
      [79.01, 21.174],
      [79.046, 21.198],
    ],
    footprint: [
      [79.016, 21.179],
      [79.039, 21.178],
      [79.041, 21.191],
      [79.031, 21.195],
      [79.015, 21.192],
      [79.016, 21.179],
    ],
    landmarks: [
      { id: "lm-dev-main", name: "Devpur Center", kind: "village", coordinates: [79.028, 21.186] },
      { id: "lm-dev-sub", name: "Sub-Health Post", kind: "health", coordinates: [79.037, 21.188] },
      { id: "lm-dev-sch", name: "Primary School", kind: "school", coordinates: [79.02, 21.19] },
      { id: "lm-dev-ham", name: "Upper Hamlet", kind: "hub", coordinates: [79.034, 21.18] },
    ],
    roads: [
      {
        id: "rd-dvp-01",
        code: "DVP-01",
        name: "Valley Trunk Road",
        condition: "good",
        lengthKm: 2.1,
        surfaceType: "Paved Asphalt",
        widthMeters: 5.2,
        lastInspected: "2026-12-21",
        summary: "Primary paved spine traversing Devpur from the western bridge to the health post.",
        vehicleAccess: { twoWheeler: "passable", car: "passable", ambulance: "passable", truck: "passable" },
        coordinates: [
          [79.013, 21.184],
          [79.021, 21.185],
          [79.028, 21.186],
          [79.037, 21.188],
        ],
        isDemo: true,
      },
      {
        id: "rd-dvp-02",
        code: "DVP-02",
        name: "School Slope Track",
        condition: "warning",
        lengthKm: 0.9,
        surfaceType: "Gravel / Steep",
        widthMeters: 3.6,
        lastInspected: "2026-12-11",
        summary: "Moderate gradient with loose gravel sections; slow passage advised.",
        vehicleAccess: { twoWheeler: "passable", car: "caution", ambulance: "caution", truck: "restricted" },
        coordinates: [
          [79.028, 21.186],
          [79.024, 21.189],
          [79.02, 21.1905],
          [79.017, 21.192],
        ],
        isDemo: true,
      },
      {
        id: "rd-dvp-03",
        code: "DVP-03",
        name: "Stream Causeway",
        condition: "critical",
        lengthKm: 0.6,
        surfaceType: "Submerged Causeway",
        widthMeters: 2.8,
        lastInspected: "2026-12-28",
        summary: "Illustrative seasonal overflow damages edge barrier; unsuitable for ambulances.",
        vehicleAccess: { twoWheeler: "caution", car: "restricted", ambulance: "restricted", truck: "restricted" },
        coordinates: [
          [79.028, 21.186],
          [79.031, 21.182],
          [79.034, 21.18],
        ],
        isDemo: true,
      },
      {
        id: "rd-dvp-04",
        code: "DVP-04",
        name: "Ridge Detour Road",
        condition: "good",
        lengthKm: 1.3,
        surfaceType: "Concrete (CC)",
        widthMeters: 4.4,
        lastInspected: "2026-12-23",
        summary: "Reliable detour connecting Upper Hamlet to the Sub-Health Post.",
        vehicleAccess: { twoWheeler: "passable", car: "passable", ambulance: "passable", truck: "caution" },
        coordinates: [
          [79.034, 21.18],
          [79.038, 21.1835],
          [79.037, 21.188],
        ],
        isDemo: true,
      },
      {
        id: "rd-dvp-05",
        code: "DVP-05",
        name: "Forest Boundary Lane",
        condition: "unknown",
        lengthKm: 1.0,
        surfaceType: "Unverified Track",
        widthMeters: null,
        lastInspected: "No recent demo record",
        summary: "Unverified edge corridor awaiting illustrative field review.",
        vehicleAccess: { twoWheeler: "unknown", car: "unknown", ambulance: "unknown", truck: "unknown" },
        coordinates: [
          [79.02, 21.1905],
          [79.029, 21.1935],
          [79.037, 21.188],
        ],
        isDemo: true,
      },
    ],
    isDemo: true,
  },
];

export function summarizeRoads(roads: RoadSegment[]) {
  return roads.reduce(
    (acc, road) => {
      acc.total += 1;
      acc[road.condition] += 1;
      return acc;
    },
    { total: 0, good: 0, warning: 0, critical: 0, unknown: 0 },
  );
}
