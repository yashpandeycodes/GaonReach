import type { LngLat, SelectedLocation } from "../types/map.types";
import type { RoadNodeCollection } from "../types/road.types";

const EARTH_RADIUS_M = 6371008.8;

/**
 * Great-circle Haversine distance in metres between two WGS84 [lon, lat] pairs.
 */
export function haversineDistanceM(a: LngLat, b: LngLat): number {
  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const dLat = toRad(b[1] - a[1]);
  const dLon = toRad(b[0] - a[0]);
  const lat1 = toRad(a[1]);
  const lat2 = toRad(b[1]);

  const sinDLat = Math.sin(dLat / 2);
  const sinDLon = Math.sin(dLon / 2);
  const h =
    sinDLat * sinDLat +
    Math.cos(lat1) * Math.cos(lat2) * sinDLon * sinDLon;
  return 2 * EARTH_RADIUS_M * Math.asin(Math.min(1, Math.sqrt(h)));
}

export function formatDistanceM(distanceM: number | undefined | null): string {
  if (distanceM === undefined || distanceM === null || !Number.isFinite(distanceM)) {
    return "Unknown";
  }
  if (distanceM >= 1000) {
    return `${(distanceM / 1000).toFixed(2)} km`;
  }
  return `${Math.round(distanceM)} m`;
}

export interface SnapResult {
  location: SelectedLocation | null;
  distanceM: number | null;
  rejectedReason: string | null;
}

/**
 * Find the nearest road-network node to a clicked [lon, lat] coordinate.
 * Rejects clicks outside ``maxSnapDistanceM`` instead of silently snapping.
 */
export function snapToNearestNode(
  clickCoords: LngLat,
  nodes: RoadNodeCollection,
  maxSnapDistanceM = 350,
): SnapResult {
  let bestNode: (typeof nodes.features)[number] | null = null;
  let bestDist = Infinity;

  for (const feat of nodes.features) {
    const pt = feat.geometry.coordinates as LngLat;
    const d = haversineDistanceM(clickCoords, pt);
    if (d < bestDist) {
      bestDist = d;
      bestNode = feat;
    }
  }

  if (!bestNode) {
    return {
      location: null,
      distanceM: null,
      rejectedReason: "No village network nodes are available for snapping.",
    };
  }

  if (bestDist > maxSnapDistanceM) {
    return {
      location: null,
      distanceM: Math.round(bestDist),
      rejectedReason: `Selected point is ${Math.round(bestDist)} m outside the pilot village snapping limit (${maxSnapDistanceM} m).`,
    };
  }

  const p = bestNode.properties;
  return {
    location: {
      id: p.id,
      name: p.name,
      coordinates: [bestNode.geometry.coordinates[0], bestNode.geometry.coordinates[1]],
      nodeId: p.id,
      type: p.node_type === "entrance" ? "entrance" : "junction",
      snapDistanceM: Math.round(bestDist * 10) / 10,
    },
    distanceM: Math.round(bestDist * 10) / 10,
    rejectedReason: null,
  };
}
