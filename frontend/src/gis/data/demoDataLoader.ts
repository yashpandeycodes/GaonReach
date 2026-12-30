import type {
  FacilityCollection,
  LandmarkCollection,
  ObservationsDocument,
  ResidentialAccessCollection,
  RoadNodeCollection,
  RoadSegmentCollection,
  ScenarioOverlayConfig,
  VillageMetadata,
  VillageNetworkData,
} from "../types";

/**
 * Normalizes raw JSON datasets (from API responses, static imports, or test fixtures)
 * into a typed ``VillageNetworkData`` object. Does NOT assume ``datasets/gis/`` is
 * served from Next.js ``public/``.
 */
export function normalizeVillageNetwork(raw: {
  village: VillageMetadata;
  nodes: RoadNodeCollection;
  roads: RoadSegmentCollection;
  facilities: FacilityCollection;
  landmarks: LandmarkCollection;
  residentialAccess: ResidentialAccessCollection;
  observations?: ObservationsDocument;
  criticalSegmentIds?: string[];
}): VillageNetworkData {
  return {
    village: raw.village,
    nodes: raw.nodes,
    roads: raw.roads,
    facilities: raw.facilities,
    landmarks: raw.landmarks,
    residentialAccess: raw.residentialAccess,
    observations: raw.observations,
    criticalSegmentIds: raw.criticalSegmentIds ?? [],
  };
}

export function normalizeScenarioConfig(
  raw: Record<string, unknown>,
): ScenarioOverlayConfig {
  return {
    scenario_id: String(raw.scenario_id ?? "SC-CUSTOM"),
    village_id: typeof raw.village_id === "string" ? raw.village_id : undefined,
    name: String(raw.name ?? "Custom Scenario"),
    scenario_type:
      typeof raw.scenario_type === "string" ? raw.scenario_type : "custom_closure",
    is_simulation: true,
    provenance: "simulated",
    description: typeof raw.description === "string" ? raw.description : undefined,
    explanation: typeof raw.explanation === "string" ? raw.explanation : undefined,
    affected_segments: Array.isArray(raw.affected_segments)
      ? (raw.affected_segments as ScenarioOverlayConfig["affected_segments"])
      : [],
    disconnected_node_ids: Array.isArray(raw.disconnected_node_ids)
      ? (raw.disconnected_node_ids as string[])
      : undefined,
    disconnected_facility_ids: Array.isArray(raw.disconnected_facility_ids)
      ? (raw.disconnected_facility_ids as string[])
      : undefined,
  };
}
