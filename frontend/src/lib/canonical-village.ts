/**
 * Canonical adapter loading Member 4's real synthetic `V-001` dataset
 * (Anandapur Demo Village, Odisha) into Member 1's `DemoVillageDataset` shape.
 *
 * Source files copied read-only from `origin/feature/gis-routing`:
 *   datasets/gis/synthetic/{village.json, roads.geojson, facilities.geojson, landmarks.geojson, vehicle_profiles.json}
 */

import villageRaw from "@/lib/canonical-data/village.json";
import roadsRaw from "@/lib/canonical-data/roads.json";
import facilitiesRaw from "@/lib/canonical-data/facilities.json";
import landmarksRaw from "@/lib/canonical-data/landmarks.json";
import type {
  DemoVillageDataset,
  RoadCondition,
  RoadSegment,
  RoadVehicleAccess,
  VehicleAccessStatus,
  VillageLandmark,
} from "@/lib/demo-roads";

interface RawRoadFeature {
  type: "Feature";
  geometry: {
    type: "LineString";
    coordinates: [number, number][];
  };
  properties: {
    id: string;
    name: string;
    length_m: number;
    width_m: number | null;
    surface: string | null;
    condition: string;
    road_type?: string;
    is_bridge?: boolean;
    waterlogging_prone?: boolean;
    observed_at?: string | null;
  };
}

interface RawPointFeature {
  type: "Feature";
  geometry: {
    type: "Point";
    coordinates: [number, number];
  };
  properties: {
    id: string;
    name: string;
    category: string;
  };
}

function mapCondition(raw: string): RoadCondition {
  if (raw === "normal") return "good";
  if (raw === "potholes" || raw === "muddy") return "warning";
  if (raw === "damaged" || raw === "waterlogging" || raw === "obstruction") {
    return "critical";
  }
  return "unknown";
}

function formatSurface(raw: string | null): string {
  switch (raw) {
    case "paved":
      return "Paved Asphalt";
    case "concrete":
      return "Concrete (CC)";
    case "gravel":
      return "Gravel";
    case "dirt":
      return "Unpaved / Dirt";
    case "mixed":
      return "Mixed Surface";
    default:
      return "Unknown Surface";
  }
}

/**
 * Computes illustrative vehicle accessibility using Member 4's canonical
 * clearance thresholds (`vehicle_profiles.json`):
 *   two_wheeler: 1.2m | car: 2.3m | ambulance: 2.5m | fire_truck (heavy slot): 3.5m
 */
function computeVehicleAccess(
  widthM: number | null,
  condition: string,
  surface: string | null,
): RoadVehicleAccess {
  const evaluate = (minWidthM: number, allowDirt: boolean): VehicleAccessStatus => {
    if (condition === "unknown") return "unknown";
    if (condition === "obstruction" || condition === "waterlogging" || condition === "damaged") {
      return "restricted";
    }
    if (widthM !== null && widthM < minWidthM) return "restricted";
    if (surface === "dirt" && !allowDirt) return "caution";
    if (condition === "muddy" || condition === "potholes") return "caution";
    return "passable";
  };

  return {
    twoWheeler: evaluate(1.2, true),
    car: evaluate(2.3, false),
    ambulance: evaluate(2.5, false),
    truck: evaluate(3.5, false),
  };
}

function buildCanonicalLandmarks(): VillageLandmark[] {
  const facs = (facilitiesRaw as unknown as { features: RawPointFeature[] }).features;
  const lms = (landmarksRaw as unknown as { features: RawPointFeature[] }).features;

  const pickKind = (cat: string): VillageLandmark["kind"] => {
    if (cat === "health_centre") return "health";
    if (cat === "school" || cat === "child_care") return "school";
    if (cat === "government_office" || cat === "emergency_assembly") return "village";
    return "hub";
  };

  return [
    ...facs.map((f) => ({
      id: f.properties.id,
      name: f.properties.name,
      kind: pickKind(f.properties.category),
      coordinates: f.geometry.coordinates,
    })),
    ...lms.slice(0, 5).map((l) => ({
      id: l.properties.id,
      name: l.properties.name,
      kind: "hub" as const,
      coordinates: l.geometry.coordinates,
    })),
  ];
}

function buildCanonicalRoads(): RoadSegment[] {
  const features = (roadsRaw as unknown as { features: RawRoadFeature[] }).features;

  return features.map((feat) => {
    const p = feat.properties;
    const condition = mapCondition(p.condition);
    const notes: string[] = [];
    if (p.is_bridge) notes.push("Bridge segment");
    if (p.waterlogging_prone) notes.push("Waterlogging-prone");
    if (p.road_type) notes.push(p.road_type.replace(/_/g, " "));

    const suffix = notes.length > 0 ? ` (${notes.join(", ")})` : "";
    const summary =
      p.condition === "normal"
        ? `Canonical V-001 synthetic segment in baseline normal condition${suffix}.`
        : `Canonical V-001 synthetic segment flagged as "${p.condition}"${suffix}.`;

    return {
      id: p.id,
      code: p.id,
      name: p.name,
      condition,
      lengthKm: Number((p.length_m / 1000).toFixed(2)),
      surfaceType: formatSurface(p.surface),
      widthMeters: p.width_m,
      lastInspected: p.observed_at ? p.observed_at.slice(0, 10) : "2026-12-30",
      summary,
      vehicleAccess: computeVehicleAccess(p.width_m, p.condition, p.surface),
      coordinates: feat.geometry.coordinates,
      isDemo: true,
    };
  });
}

const bbox = villageRaw.bounding_box;

export const CANONICAL_V001_VILLAGE: DemoVillageDataset = {
  id: villageRaw.village_id,
  name: villageRaw.name,
  label: `${villageRaw.name} (${villageRaw.village_id})`,
  region: `${villageRaw.state}, ${villageRaw.country} · Synthetic`,
  center: villageRaw.center as [number, number],
  bounds: [
    [bbox.min_lon, bbox.min_lat],
    [bbox.max_lon, bbox.max_lat],
  ],
  footprint: [
    [bbox.min_lon, bbox.min_lat],
    [bbox.max_lon, bbox.min_lat],
    [bbox.max_lon, bbox.max_lat],
    [bbox.min_lon, bbox.max_lat],
    [bbox.min_lon, bbox.min_lat],
  ],
  landmarks: buildCanonicalLandmarks(),
  roads: buildCanonicalRoads(),
  isDemo: true,
};
