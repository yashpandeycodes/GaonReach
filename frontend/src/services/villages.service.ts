import { DEMO_VILLAGES, type DemoVillageDataset } from "@/lib/demo-roads";
import type {
  ApiSuccessEnvelope,
  CanonicalRoadsResponse,
  CanonicalVillageMetadata,
  GeoJsonFeatureCollection,
} from "@/lib/contracts/types";
import { apiClient, isMockMode, unwrapEnvelope } from "@/services/api-client";

export async function listVillages(): Promise<
  DemoVillageDataset[] | CanonicalVillageMetadata[]
> {
  if (isMockMode()) return DEMO_VILLAGES;
  const resp = await apiClient.get<ApiSuccessEnvelope<CanonicalVillageMetadata[]>>(
    "/villages",
  );
  return unwrapEnvelope(resp);
}

export async function getVillageById(
  villageId: string,
): Promise<DemoVillageDataset | CanonicalVillageMetadata | null> {
  if (isMockMode()) {
    return DEMO_VILLAGES.find((v) => v.id === villageId) ?? null;
  }
  const resp = await apiClient.get<ApiSuccessEnvelope<CanonicalVillageMetadata>>(
    `/villages/${encodeURIComponent(villageId)}`,
  );
  return unwrapEnvelope(resp);
}

export async function getVillageRoads(
  villageId: string,
): Promise<CanonicalRoadsResponse | DemoVillageDataset["roads"]> {
  if (isMockMode()) {
    return DEMO_VILLAGES.find((v) => v.id === villageId)?.roads ?? [];
  }
  const resp = await apiClient.get<ApiSuccessEnvelope<CanonicalRoadsResponse>>(
    `/villages/${encodeURIComponent(villageId)}/roads`,
  );
  return unwrapEnvelope(resp);
}

export async function getVillageFacilities(
  villageId: string,
): Promise<GeoJsonFeatureCollection> {
  if (isMockMode()) {
    const village = DEMO_VILLAGES.find((v) => v.id === villageId);
    return {
      type: "FeatureCollection",
      features: (village?.landmarks ?? []).map((lm) => ({
        type: "Feature",
        geometry: { type: "Point", coordinates: lm.coordinates },
        properties: { id: lm.id, name: lm.name, kind: lm.kind, is_synthetic: true },
      })),
    };
  }
  const resp = await apiClient.get<
    ApiSuccessEnvelope<{ facilities: GeoJsonFeatureCollection }>
  >(`/villages/${encodeURIComponent(villageId)}/facilities`);
  return unwrapEnvelope(resp).facilities;
}

export async function getVillageLandmarks(
  villageId: string,
): Promise<GeoJsonFeatureCollection> {
  if (isMockMode()) {
    const village = DEMO_VILLAGES.find((v) => v.id === villageId);
    return {
      type: "FeatureCollection",
      features: (village?.landmarks ?? []).map((lm) => ({
        type: "Feature",
        geometry: { type: "Point", coordinates: lm.coordinates },
        properties: { id: lm.id, name: lm.name, kind: lm.kind, is_synthetic: true },
      })),
    };
  }
  const resp = await apiClient.get<
    ApiSuccessEnvelope<{ landmarks: GeoJsonFeatureCollection }>
  >(`/villages/${encodeURIComponent(villageId)}/landmarks`);
  return unwrapEnvelope(resp).landmarks;
}

export async function getVillageObservations(
  villageId: string,
): Promise<Record<string, unknown>> {
  if (isMockMode()) {
    return { village_id: villageId, is_sanitized: true, observations: [] };
  }
  const resp = await apiClient.get<ApiSuccessEnvelope<Record<string, unknown>>>(
    `/villages/${encodeURIComponent(villageId)}/observations`,
  );
  return unwrapEnvelope(resp);
}

export async function getVillageResidentialAccess(
  villageId: string,
): Promise<GeoJsonFeatureCollection> {
  if (isMockMode()) {
    return { type: "FeatureCollection", features: [] };
  }
  const resp = await apiClient.get<
    ApiSuccessEnvelope<{ residential_access: GeoJsonFeatureCollection }>
  >(`/villages/${encodeURIComponent(villageId)}/residential-access`);
  return unwrapEnvelope(resp).residential_access;
}
