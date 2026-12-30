/**
 * Illustrative DEMO Routing Adapter for GaonReach Emergency Access (/emergency).
 *
 * Constructs an undirected graph strictly from shared coordinate vertices present
 * in DEMO_VILLAGES — zero road connections are invented or fabricated.
 *
 * Designed behind a clean typed interface so it can be replaced directly by
 * Member 2's backend contract (`POST /api/v1/routes/calculate`) during integration.
 *
 * ALL outputs are illustrative demo estimates, NOT real emergency dispatch guidance.
 */

import type {
  DemoVillageDataset,
  RoadCondition,
  RoadSegment,
  VehicleAccessStatus,
} from "@/lib/demo-roads";

export type VehicleKey = "two-wheeler" | "car" | "ambulance" | "truck";

export interface RouteLocationOption {
  id: string;
  label: string;
  kind: "village" | "health" | "school" | "hub";
  nodeId: string;
  coordinates: [number, number]; // [lng, lat]
}

export type RouteWarningKind =
  | "critical"
  | "warning"
  | "unknown"
  | "restricted"
  | "narrow";

export interface RouteWarning {
  id: string;
  roadCode: string;
  roadName: string;
  kind: RouteWarningKind;
  severity: "info" | "warning" | "critical";
  message: string;
}

export interface RouteOption {
  id: string;
  rank: number;
  label: string;
  isPrimary: boolean;
  roadIds: string[];
  roadCodes: string[];
  roadNames: string[];
  coordinates: [number, number][];
  distanceKm: number;
  etaMinutes: number | null;
  criticalCount: number;
  warningCount: number;
  unknownCount: number;
  restrictedCount: number;
  overallStatus: "passable" | "caution" | "restricted";
  warnings: RouteWarning[];
  isDemo: true;
}

export interface RouteRequest {
  village: DemoVillageDataset;
  originId: string;
  destinationId: string;
  vehicle: VehicleKey;
  avoidRestricted?: boolean;
}

export type DemoRouteResult =
  | {
      status: "ok";
      origin: RouteLocationOption;
      destination: RouteLocationOption;
      vehicle: VehicleKey;
      routes: RouteOption[];
      isDemo: true;
    }
  | {
      status: "invalid";
      reason: string;
    }
  | {
      status: "unreachable";
      reason: string;
      origin: RouteLocationOption;
      destination: RouteLocationOption;
      vehicle: VehicleKey;
    };

interface GraphEdge {
  id: string;
  from: string;
  to: string;
  road: RoadSegment;
  coordinates: [number, number][];
  lengthKm: number;
}

interface VillageGraph {
  nodes: Map<string, [number, number]>;
  adj: Map<string, GraphEdge[]>;
}

const VEHICLE_BASE_SPEED_KMH: Record<VehicleKey, number> = {
  "two-wheeler": 28,
  car: 24,
  ambulance: 26,
  truck: 18,
};

function coordKey([lng, lat]: [number, number]): string {
  return `${lng.toFixed(4)},${lat.toFixed(4)}`;
}

function approxDistDeg(a: [number, number], b: [number, number]): number {
  const dx = a[0] - b[0];
  const dy = a[1] - b[1];
  return Math.sqrt(dx * dx + dy * dy);
}

function polylineLength(coords: [number, number][]): number {
  let sum = 0;
  for (let i = 1; i < coords.length; i += 1) {
    sum += approxDistDeg(coords[i - 1], coords[i]);
  }
  return sum;
}

export function getVehicleAccessForRoad(
  road: RoadSegment,
  vehicle: VehicleKey,
): VehicleAccessStatus {
  if (vehicle === "two-wheeler") return road.vehicleAccess.twoWheeler;
  if (vehicle === "car") return road.vehicleAccess.car;
  if (vehicle === "ambulance") return road.vehicleAccess.ambulance;
  return road.vehicleAccess.truck;
}

/**
 * Builds an undirected graph strictly from shared existing coordinates in `village.roads`.
 * Roads that pass through another road's vertex are split cleanly along their own polyline.
 */
function buildVillageGraph(village: DemoVillageDataset): VillageGraph {
  const vertexCounts = new Map<string, number>();
  const nodes = new Map<string, [number, number]>();

  // Count how many road polylines reference each exact coordinate
  for (const road of village.roads) {
    const seenInRoad = new Set<string>();
    for (const pt of road.coordinates) {
      const k = coordKey(pt);
      if (!nodes.has(k)) nodes.set(k, pt);
      if (!seenInRoad.has(k)) {
        seenInRoad.add(k);
        vertexCounts.set(k, (vertexCounts.get(k) ?? 0) + 1);
      }
    }
  }

  // A node is a graph junction if it's a road endpoint or shared by >= 2 roads
  const junctionKeys = new Set<string>();
  for (const road of village.roads) {
    junctionKeys.add(coordKey(road.coordinates[0]));
    junctionKeys.add(coordKey(road.coordinates[road.coordinates.length - 1]));
  }
  for (const [k, count] of vertexCounts.entries()) {
    if (count >= 2) junctionKeys.add(k);
  }

  const adj = new Map<string, GraphEdge[]>();
  const addAdj = (key: string, edge: GraphEdge) => {
    const list = adj.get(key) ?? [];
    list.push(edge);
    adj.set(key, list);
  };

  for (const road of village.roads) {
    const totalDeg = Math.max(polylineLength(road.coordinates), 1e-6);
    let chunk: [number, number][] = [road.coordinates[0]];

    for (let i = 1; i < road.coordinates.length; i += 1) {
      const pt = road.coordinates[i];
      chunk.push(pt);
      const isLast = i === road.coordinates.length - 1;
      const isJunction = junctionKeys.has(coordKey(pt));

      if (isJunction || isLast) {
        const from = coordKey(chunk[0]);
        const to = coordKey(chunk[chunk.length - 1]);
        if (from !== to) {
          const share = polylineLength(chunk) / totalDeg;
          const lengthKm = Math.max(0.05, Number((road.lengthKm * share).toFixed(2)));
          const fwd: GraphEdge = {
            id: `${road.id}:${from}->${to}`,
            from,
            to,
            road,
            coordinates: [...chunk],
            lengthKm,
          };
          const rev: GraphEdge = {
            id: `${road.id}:${to}->${from}`,
            from: to,
            to: from,
            road,
            coordinates: [...chunk].reverse(),
            lengthKm,
          };
          addAdj(from, fwd);
          addAdj(to, rev);
        }
        chunk = [pt];
      }
    }
  }

  return { nodes, adj };
}

/**
 * Returns selectable route origins/destinations derived strictly from village landmarks
 * snapped to their nearest existing graph vertex (never creating new edges).
 */
export function getRouteLocations(village: DemoVillageDataset): RouteLocationOption[] {
  const graph = buildVillageGraph(village);
  const graphNodeEntries = Array.from(graph.nodes.entries()).filter(
    ([k]) => (graph.adj.get(k)?.length ?? 0) > 0,
  );

  return village.landmarks.map((lm) => {
    let bestKey = graphNodeEntries[0]?.[0] ?? coordKey(lm.coordinates);
    let bestCoord: [number, number] = graphNodeEntries[0]?.[1] ?? lm.coordinates;
    let bestDist = Number.POSITIVE_INFINITY;

    for (const [k, coord] of graphNodeEntries) {
      const d = approxDistDeg(lm.coordinates, coord);
      if (d < bestDist) {
        bestDist = d;
        bestKey = k;
        bestCoord = coord;
      }
    }

    return {
      id: lm.id,
      label: lm.name,
      kind: lm.kind,
      nodeId: bestKey,
      coordinates: bestCoord,
    };
  });
}

function edgeWeight(
  edge: GraphEdge,
  vehicle: VehicleKey,
  penalizedRoadIds: Set<string>,
  avoidRestricted: boolean,
): number | null {
  const access = getVehicleAccessForRoad(edge.road, vehicle);
  if (avoidRestricted && access === "restricted") return null;

  let multiplier = 1;
  const cond: RoadCondition = edge.road.condition;
  if (cond === "warning") multiplier *= 1.45;
  else if (cond === "unknown") multiplier *= 1.75;
  else if (cond === "critical") multiplier *= 4.0;

  if (access === "caution") multiplier *= 1.35;
  else if (access === "restricted") multiplier *= 6.0;
  else if (access === "unknown") multiplier *= 1.5;

  if (penalizedRoadIds.has(edge.road.id)) multiplier *= 3.8;

  return edge.lengthKm * multiplier;
}

function runDijkstra(
  graph: VillageGraph,
  startKey: string,
  endKey: string,
  vehicle: VehicleKey,
  penalizedRoadIds: Set<string>,
  avoidRestricted: boolean,
): GraphEdge[] | null {
  const dist = new Map<string, number>();
  const prevEdge = new Map<string, GraphEdge>();
  const visited = new Set<string>();

  dist.set(startKey, 0);

  while (true) {
    let current: string | null = null;
    let best = Number.POSITIVE_INFINITY;

    for (const [node, d] of dist.entries()) {
      if (!visited.has(node) && d < best) {
        best = d;
        current = node;
      }
    }

    if (!current) return null;
    if (current === endKey) break;
    visited.add(current);

    for (const edge of graph.adj.get(current) ?? []) {
      if (visited.has(edge.to)) continue;
      const w = edgeWeight(edge, vehicle, penalizedRoadIds, avoidRestricted);
      if (w === null) continue;
      const nextDist = best + w;
      if (nextDist < (dist.get(edge.to) ?? Number.POSITIVE_INFINITY)) {
        dist.set(edge.to, nextDist);
        prevEdge.set(edge.to, edge);
      }
    }
  }

  const path: GraphEdge[] = [];
  let cursor = endKey;
  while (cursor !== startKey) {
    const edge = prevEdge.get(cursor);
    if (!edge) return null;
    path.unshift(edge);
    cursor = edge.from;
  }

  return path;
}

function buildRouteOption(
  edges: GraphEdge[],
  rank: number,
  vehicle: VehicleKey,
): RouteOption {
  const seenRoads = new Set<string>();
  const roadIds: string[] = [];
  const roadCodes: string[] = [];
  const roadNames: string[] = [];
  const coordinates: [number, number][] = [];
  const warnings: RouteWarning[] = [];

  let distanceKm = 0;
  let weightedTimeHours = 0;
  let criticalCount = 0;
  let warningCount = 0;
  let unknownCount = 0;
  let restrictedCount = 0;

  const baseSpeed = VEHICLE_BASE_SPEED_KMH[vehicle];

  for (const edge of edges) {
    distanceKm += edge.lengthKm;

    const speedFactor =
      edge.road.condition === "good"
        ? 1
        : edge.road.condition === "warning"
          ? 0.72
          : edge.road.condition === "unknown"
            ? 0.65
            : 0.35;
    weightedTimeHours += edge.lengthKm / (baseSpeed * speedFactor);

    for (let i = 0; i < edge.coordinates.length; i += 1) {
      if (coordinates.length > 0 && i === 0) continue;
      coordinates.push(edge.coordinates[i]);
    }

    if (!seenRoads.has(edge.road.id)) {
      seenRoads.add(edge.road.id);
      roadIds.push(edge.road.id);
      roadCodes.push(edge.road.code);
      roadNames.push(edge.road.name);

      const access = getVehicleAccessForRoad(edge.road, vehicle);

      if (edge.road.condition === "critical") {
        criticalCount += 1;
        warnings.push({
          id: `${edge.road.id}-critical`,
          roadCode: edge.road.code,
          roadName: edge.road.name,
          kind: "critical",
          severity: "critical",
          message: `Critical demo road condition: ${edge.road.summary}`,
        });
      } else if (edge.road.condition === "warning") {
        warningCount += 1;
        warnings.push({
          id: `${edge.road.id}-warning`,
          roadCode: edge.road.code,
          roadName: edge.road.name,
          kind: "warning",
          severity: "warning",
          message: `Moderate/warning surface: ${edge.road.summary}`,
        });
      } else if (edge.road.condition === "unknown") {
        unknownCount += 1;
        warnings.push({
          id: `${edge.road.id}-unknown`,
          roadCode: edge.road.code,
          roadName: edge.road.name,
          kind: "unknown",
          severity: "info",
          message: "Unverified demo segment — width and surface passability are unknown.",
        });
      }

      if (access === "restricted") {
        restrictedCount += 1;
        warnings.push({
          id: `${edge.road.id}-restricted`,
          roadCode: edge.road.code,
          roadName: edge.road.name,
          kind: "restricted",
          severity: "critical",
          message: `Restricted for ${vehicle.replace("-", " ")} based on illustrative vehicle metadata.`,
        });
      }

      if (edge.road.widthMeters !== null && edge.road.widthMeters < 3.0 && vehicle !== "two-wheeler") {
        warnings.push({
          id: `${edge.road.id}-narrow`,
          roadCode: edge.road.code,
          roadName: edge.road.name,
          kind: "narrow",
          severity: "warning",
          message: `Narrow clearance (${edge.road.widthMeters.toFixed(1)} m estimated) may constrain larger vehicles.`,
        });
      }
    }
  }

  const overallStatus: RouteOption["overallStatus"] =
    restrictedCount > 0 || criticalCount > 0
      ? "restricted"
      : warningCount > 0 || unknownCount > 0
        ? "caution"
        : "passable";

  return {
    id: rank === 0 ? "demo-route-primary" : `demo-route-alt-${rank}`,
    rank,
    label: rank === 0 ? "Recommended Route" : `Alternative ${rank}`,
    isPrimary: rank === 0,
    roadIds,
    roadCodes,
    roadNames,
    coordinates,
    distanceKm: Number(distanceKm.toFixed(2)),
    etaMinutes: Math.max(1, Math.round(weightedTimeHours * 60)),
    criticalCount,
    warningCount,
    unknownCount,
    restrictedCount,
    overallStatus,
    warnings,
    isDemo: true,
  };
}

/**
 * Pure demo route calculator returning up to 3 distinct routes (primary + alternatives)
 * using only real shared vertices in DEMO_VILLAGES.
 */
export function calculateDemoRoutes(request: RouteRequest): DemoRouteResult {
  const { village, originId, destinationId, vehicle, avoidRestricted = false } = request;
  const locations = getRouteLocations(village);
  const origin = locations.find((l) => l.id === originId);
  const destination = locations.find((l) => l.id === destinationId);

  if (!origin || !destination) {
    return { status: "invalid", reason: "Select valid origin and destination locations." };
  }

  if (origin.id === destination.id || origin.nodeId === destination.nodeId) {
    return { status: "invalid", reason: "Origin and destination must be different locations." };
  }

  const graph = buildVillageGraph(village);
  const routes: RouteOption[] = [];
  const seenSignatures = new Set<string>();
  const penalized = new Set<string>();

  for (let attempt = 0; attempt < 3; attempt += 1) {
    const edges = runDijkstra(graph, origin.nodeId, destination.nodeId, vehicle, penalized, avoidRestricted);
    if (!edges || edges.length === 0) break;

    const option = buildRouteOption(edges, routes.length, vehicle);
    const sig = option.roadIds.join("|");
    if (!seenSignatures.has(sig)) {
      seenSignatures.add(sig);
      routes.push(option);
    }

    // Penalize current route's segments so next iteration surfaces an alternative path
    for (const id of option.roadIds) {
      penalized.add(id);
    }
  }

  if (routes.length === 0) {
    return {
      status: "unreachable",
      reason: avoidRestricted
        ? `No passable demo route exists for ${vehicle.replace("-", " ")} while avoiding restricted segments. Disable "Avoid restricted" to inspect fallback paths.`
        : "No connected path exists between the selected locations in this demo network.",
      origin,
      destination,
      vehicle,
    };
  }

  return {
    status: "ok",
    origin,
    destination,
    vehicle,
    routes,
    isDemo: true,
  };
}
