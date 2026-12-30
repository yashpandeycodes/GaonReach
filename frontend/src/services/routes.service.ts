import {
  calculateDemoRoutes,
  getRouteLocations,
  type DemoRouteResult,
  type RouteRequest,
} from "@/lib/demo-routing";
import { toCanonicalVehicle } from "@/lib/contracts/enums";
import type {
  ApiSuccessEnvelope,
  CanonicalRouteCalculateResponse,
} from "@/lib/contracts/types";
import { apiClient, isMockMode, unwrapEnvelope } from "@/services/api-client";

export type RouteServiceResult =
  | { mode: "mock"; result: DemoRouteResult }
  | { mode: "api"; result: CanonicalRouteCalculateResponse };

/**
 * Calculates routes using the isolated demo graph in mock mode, or
 * POST /api/v1/routes/calculate in live mode.
 *
 * Intentionally rejects unresolved frontend `"truck"` in live mode rather than
 * silently mapping it to canonical `"fire_truck"`.
 */
export async function calculateRoutes(
  request: RouteRequest,
): Promise<RouteServiceResult> {
  if (isMockMode()) {
    return {
      mode: "mock",
      result: calculateDemoRoutes(request),
    };
  }

  const mappedVehicle = toCanonicalVehicle(request.vehicle);
  if (!mappedVehicle.resolved) {
    throw {
      message: mappedVehicle.reason,
      code: "UNRESOLVED_VEHICLE_ENUM",
      details: { frontendVehicle: mappedVehicle.frontendValue },
    };
  }

  const locations = getRouteLocations(request.village);
  const origin = locations.find((l) => l.id === request.originId);
  const destination = locations.find((l) => l.id === request.destinationId);

  if (!origin || !destination) {
    throw {
      message: "Select valid origin and destination locations.",
      code: "INVALID_ROUTE_LOCATIONS",
    };
  }

  const resp = await apiClient.post<
    ApiSuccessEnvelope<CanonicalRouteCalculateResponse>
  >("/routes/calculate", {
    village_id: request.village.id,
    vehicle: mappedVehicle.value,
    origin: {
      node_id: origin.nodeId,
      coordinates: origin.coordinates,
    },
    destination: {
      node_id: destination.nodeId,
      coordinates: destination.coordinates,
    },
  });

  return {
    mode: "api",
    result: unwrapEnvelope(resp),
  };
}
