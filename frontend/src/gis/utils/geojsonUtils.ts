import type { FeatureCollection, LineString } from "geojson";
import type {
  RoadObservation,
  RoadSegmentCollection,
  RoadSegmentFeature,
  VillageNetworkData,
} from "../types";
import type { RouteOverlayItem } from "../types/route.types";
import type { ScenarioOverlayConfig } from "../types/map.types";

/**
 * Enrich road segment properties with latest observation metadata and
 * critical-segment flags without mutating the source FeatureCollection.
 */
export function buildEnrichedRoadsGeoJSON(
  roads: RoadSegmentCollection,
  observations: RoadObservation[] | undefined,
  criticalSegmentIds: string[] | undefined,
): FeatureCollection<LineString, Record<string, unknown>> {
  const criticalSet = new Set(criticalSegmentIds ?? []);
  const latestObsBySeg = new Map<string, RoadObservation>();

  if (observations) {
    for (const obs of observations) {
      const prev = latestObsBySeg.get(obs.segment_id);
      if (!prev || obs.observed_at > prev.observed_at) {
        latestObsBySeg.set(obs.segment_id, obs);
      }
    }
  }

  return {
    type: "FeatureCollection",
    features: roads.features.map((feat) => {
      const p = feat.properties;
      const obs = latestObsBySeg.get(p.id);
      const effectiveCondition = obs?.condition ?? p.condition ?? "unknown";
      const verificationState = obs?.verification_state ?? p.verification_status ?? "unverified";
      const isNarrow = p.width_m !== null && p.width_m < 2.5;

      return {
        type: "Feature",
        geometry: feat.geometry,
        properties: {
          ...p,
          effective_condition: effectiveCondition,
          latest_observation_id: obs?.observation_id ?? null,
          latest_observed_at: obs?.observed_at ?? null,
          latest_observation_desc: obs?.description ?? null,
          effective_verification: verificationState,
          evidence_source: obs?.source_type ?? p.source,
          is_critical: criticalSet.has(p.id),
          is_narrow: isNarrow,
        },
      };
    }),
  };
}

export function buildRoutesGeoJSON(
  routes: RouteOverlayItem[],
): FeatureCollection<LineString, Record<string, unknown>> {
  return {
    type: "FeatureCollection",
    features: routes.map((route) => ({
      type: "Feature",
      geometry: route.geometry,
      properties: {
        id: route.id,
        label: route.label,
        role: route.role,
        total_distance_m: route.totalDistanceM ?? null,
        is_fixture: Boolean(route.isFixture),
        is_simulated: Boolean(route.isSimulated),
        explanation: route.explanation ?? null,
      },
    })),
  };
}

export function buildSimulationRoadsGeoJSON(
  roads: RoadSegmentCollection,
  scenario: ScenarioOverlayConfig | null | undefined,
): FeatureCollection<LineString, Record<string, unknown>> {
  if (!scenario || !scenario.affected_segments?.length) {
    return { type: "FeatureCollection", features: [] };
  }

  const affectedMap = new Map(
    scenario.affected_segments.map((item) => [item.segment_id, item]),
  );

  return {
    type: "FeatureCollection",
    features: roads.features
      .filter((feat) => affectedMap.has(feat.properties.id))
      .map((feat) => {
        const aff = affectedMap.get(feat.properties.id)!;
        return {
          type: "Feature",
          geometry: feat.geometry,
          properties: {
            id: feat.properties.id,
            name: feat.properties.name,
            sim_condition: aff.condition,
            sim_closed: Boolean(aff.closed),
            sim_severity: aff.severity ?? "unknown",
            sim_reason: aff.reason ?? "Simulated restriction",
            scenario_id: scenario.scenario_id,
            scenario_name: scenario.name,
          },
        };
      }),
  };
}

/**
 * Assemble a connected LineString from ordered actual Phase 1 road segment IDs.
 * Used strictly for visualising connected preview fixtures (never straight lines).
 */
export function buildFixtureLineStringFromSegments(
  network: VillageNetworkData,
  segmentIds: string[],
): LineString | null {
  const segMap = new Map<string, RoadSegmentFeature>(
    network.roads.features.map((f) => [f.properties.id, f]),
  );
  const coords: Array<[number, number]> = [];

  for (const segId of segmentIds) {
    const feat = segMap.get(segId);
    if (!feat) return null;
    const segCoords = feat.geometry.coordinates as Array<[number, number]>;
    if (coords.length === 0) {
      coords.push(...segCoords);
      continue;
    }
    const last = coords[coords.length - 1];
    const startMatch = last[0] === segCoords[0][0] && last[1] === segCoords[0][1];
    const endMatch =
      last[0] === segCoords[segCoords.length - 1][0] &&
      last[1] === segCoords[segCoords.length - 1][1];

    if (startMatch) {
      coords.push(...segCoords.slice(1));
    } else if (endMatch) {
      coords.push(...[...segCoords].reverse().slice(1));
    } else {
      // Reverse already pushed prefix if first segment was oriented backwards
      if (coords.length > 1) {
        const first = coords[0];
        const firstStart = first[0] === segCoords[0][0] && first[1] === segCoords[0][1];
        const firstEnd =
          first[0] === segCoords[segCoords.length - 1][0] &&
          first[1] === segCoords[segCoords.length - 1][1];
        if (firstStart) {
          coords.reverse();
          coords.push(...segCoords.slice(1));
          continue;
        }
        if (firstEnd) {
          coords.reverse();
          coords.push(...[...segCoords].reverse().slice(1));
          continue;
        }
      }
      return null;
    }
  }

  return coords.length >= 2 ? { type: "LineString", coordinates: coords } : null;
}

export function isValidVillageNetwork(data: unknown): data is VillageNetworkData {
  if (!data || typeof data !== "object") return false;
  const candidate = data as Partial<VillageNetworkData>;
  return Boolean(
    candidate.village &&
      candidate.nodes?.type === "FeatureCollection" &&
      Array.isArray(candidate.nodes.features) &&
      candidate.roads?.type === "FeatureCollection" &&
      Array.isArray(candidate.roads.features) &&
      candidate.facilities?.type === "FeatureCollection" &&
      candidate.landmarks?.type === "FeatureCollection" &&
      candidate.residentialAccess?.type === "FeatureCollection",
  );
}
