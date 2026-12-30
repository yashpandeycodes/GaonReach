import { RAINFALL_PRESETS, type RainfallPreset } from "@/lib/monsoon-simulator";
import { toCanonicalVehicle } from "@/lib/contracts/enums";
import type {
  ApiSuccessEnvelope,
  CanonicalSimulationResponse,
} from "@/lib/contracts/types";
import type { VehicleKey } from "@/lib/demo-routing";
import { apiClient, isMockMode, unwrapEnvelope } from "@/services/api-client";

export async function listSimulationScenarios(): Promise<
  RainfallPreset[] | Array<Record<string, unknown>>
> {
  if (isMockMode()) return RAINFALL_PRESETS;
  const resp = await apiClient.get<
    ApiSuccessEnvelope<Array<Record<string, unknown>>>
  >("/simulations/scenarios");
  return unwrapEnvelope(resp);
}

export async function runMonsoonSimulation(
  villageId: string,
  scenarioId: string,
  vehicle: VehicleKey,
): Promise<CanonicalSimulationResponse> {
  const mappedVehicle = toCanonicalVehicle(vehicle);
  if (!mappedVehicle.resolved) {
    throw {
      message: mappedVehicle.reason,
      code: "UNRESOLVED_VEHICLE_ENUM",
      details: { frontendVehicle: mappedVehicle.frontendValue },
    };
  }

  if (isMockMode()) {
    return {
      simulation_id: `mock-sim-${Date.now()}`,
      village_id: villageId,
      scenario_id: scenarioId,
      scenario_type: scenarioId === "dry" ? "normal" : "heavy_rain",
      name: `Mock Scenario (${scenarioId})`,
      vehicle: mappedVehicle.value,
      is_simulation: true,
      is_simulated: true,
      provenance: "simulated",
      affected_segments: [],
      affected_segment_ids: [],
      closed_segment_ids: [],
      connected_component_count: 1,
      baseline_component_count: 1,
      disconnected_node_ids: [],
      unreachable_facility_ids: [],
      baseline_route: null,
      simulated_route: null,
      route_comparison: null,
      restrictions: [],
      explanation: "Mock mode placeholder — live scenarios come from Member 2 API.",
      disclaimer: "Simulation output only; live road network data was not modified.",
      simulated_at: new Date().toISOString(),
    };
  }

  const resp = await apiClient.post<
    ApiSuccessEnvelope<CanonicalSimulationResponse>
  >("/simulations/monsoon", {
    village_id: villageId,
    scenario_id: scenarioId,
    vehicle: mappedVehicle.value,
  });
  return unwrapEnvelope(resp);
}
