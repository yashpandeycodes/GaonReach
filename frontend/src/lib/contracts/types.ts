/**
 * Canonical API Envelope & DTO Types mirroring `origin/feature/backend` (`e71c479`).
 * Derived strictly from `contracts/openapi.yaml`, `FRONTEND_CONTRACT.md`, and `contracts/examples/`.
 */

import type {
  CanonicalDataProvenance,
  CanonicalFreshnessStatus,
  CanonicalRoadCondition,
  CanonicalScenarioType,
  CanonicalUserRole,
  CanonicalVehicleCategory,
  CanonicalVerificationStatus,
  CanonicalWorkflowStatus,
} from "@/lib/contracts/enums";

// ── Envelopes ────────────────────────────────────────────────────────────────

export interface ResponseMeta {
  request_id: string;
  timestamp: string;
}

export interface ApiSuccessEnvelope<T> {
  data: T;
  meta: ResponseMeta;
}

export interface ApiErrorDetail {
  field?: string;
  code?: string;
  message: string;
}

export interface ApiErrorBody {
  code: string;
  message: string;
  details?: ApiErrorDetail[];
}

export interface ApiErrorEnvelope {
  error: ApiErrorBody;
  meta: ResponseMeta;
}

// ── Auth & Health ────────────────────────────────────────────────────────────

export interface CanonicalHealthResponse {
  status: string;
  version?: string;
}

export interface CanonicalCurrentUser {
  user_id: string;
  role: CanonicalUserRole;
  village_id: string | null;
  status: string;
}

// ── Villages & GIS Collections ───────────────────────────────────────────────

export interface CanonicalBoundingBox {
  bbox: [number, number, number, number];
  min_lon: number;
  min_lat: number;
  max_lon: number;
  max_lat: number;
  center: [number, number];
}

export interface CanonicalVillageMetadata {
  village_id: string;
  name: string;
  state: string;
  country: string;
  crs: string;
  coordinate_order: ["longitude", "latitude"];
  is_synthetic: boolean;
  provenance: CanonicalDataProvenance;
  disclaimer?: string;
  reference_timestamp?: string;
  center: [number, number];
  bounding_box: CanonicalBoundingBox;
  total_road_nodes: number;
  total_road_segments: number;
  total_facilities: number;
}

export interface GeoJsonFeatureCollection {
  type: "FeatureCollection";
  features: Array<{
    type: "Feature";
    geometry: Record<string, unknown>;
    properties: Record<string, unknown>;
  }>;
}

export interface CanonicalRoadsResponse {
  roads: GeoJsonFeatureCollection;
  critical_segment_ids?: string[];
}

// ── Routing ──────────────────────────────────────────────────────────────────

export interface CanonicalGeoJsonPoint {
  type: "Point";
  coordinates: [number, number];
}

export interface CanonicalRouteSnap {
  segment_id: string;
  snapped_point: CanonicalGeoJsonPoint;
  distance_m: number;
  fraction_along_segment: number;
}

export interface CanonicalRouteItem {
  route_id: string;
  rank: number;
  label: string;
  role: "primary" | "alternative" | "reference";
  segment_ids: string[];
  node_ids: string[];
  geometry: {
    type: "LineString";
    coordinates: [number, number][];
  };
  total_distance_m: number;
  estimated_duration_s: number | null;
  cost_score: number;
  condition_summary: Partial<Record<CanonicalRoadCondition, number>>;
  evidence_references: string[];
  restrictions: string[];
  warnings: string[];
  uncertainty_flags: string[];
  similarity_ratio: number;
  explanation: string;
}

export interface CanonicalRouteEndpointRef {
  node_id?: string | null;
  coordinates?: [number, number] | null;
}

export interface CanonicalRouteCalculateRequest {
  village_id: string;
  vehicle: CanonicalVehicleCategory;
  origin: CanonicalRouteEndpointRef;
  destination: CanonicalRouteEndpointRef;
  scenario_id?: string | null;
  max_alternatives?: number;
  avoid_segment_ids?: string[];
  prefer_verified_roads?: boolean;
  requested_at?: string | null;
}

export interface CanonicalRouteCalculateResponse {
  status: string;
  village_id: string;
  vehicle: CanonicalVehicleCategory;
  scenario_id: string | null;
  is_simulated: boolean;
  provenance: CanonicalDataProvenance;
  origin_snap: CanonicalRouteSnap | null;
  destination_snap: CanonicalRouteSnap | null;
  recommended_route: CanonicalRouteItem | null;
  alternatives: CanonicalRouteItem[];
  handover: Record<string, unknown> | null;
  blocking_segment_ids: string[];
  reason_code: string | null;
  warnings: string[];
  uncertainty_flags: string[];
  disclaimer: string;
  computed_at: string;
}

// ── Citizen Reports & Media ──────────────────────────────────────────────────

export interface CanonicalReportSubmitRequest {
  village_id: string;
  segment_id: string | null;
  location: CanonicalGeoJsonPoint | null;
  issue_category: string;
  description: string;
  landmark_text?: string | null;
  landmark_id?: string | null;
  observed_at: string;
  photo_media_id?: string | null;
  voice_media_id?: string | null;
}

export interface CanonicalMediaUploadResponse {
  media_id: string;
  media_type: "image" | "voice";
  signed_preview_url: string | null;
  expires_at: string;
}

export interface CanonicalPaginationMeta {
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
}

export interface CanonicalReportListData {
  items: CanonicalReportSummary[];
  pagination: CanonicalPaginationMeta;
}

export interface CanonicalReportSummary {
  report_id: string;
  village_id: string;
  segment_id: string | null;
  issue_category: string;
  description: string;
  workflow_status: CanonicalWorkflowStatus;
  verification_status: CanonicalVerificationStatus;
  freshness_status?: CanonicalFreshnessStatus;
  observed_at: string;
  created_at?: string;
}

// ── Verification ─────────────────────────────────────────────────────────────

export interface CanonicalReportVerifyRequest {
  decision: "confirmed" | "rejected" | "disputed";
  reviewer_notes?: string;
}

export interface CanonicalReportVerifyResponse {
  verification_id: string;
  report_id: string;
  reviewer_id: string;
  decision: "confirmed" | "rejected" | "disputed";
  previous_verification_status: CanonicalVerificationStatus;
  new_verification_status: CanonicalVerificationStatus;
  new_workflow_status: CanonicalWorkflowStatus;
  is_closed_confirmed: boolean;
  reviewer_notes: string;
  evidence_observation_ids: string[];
  provenance: CanonicalDataProvenance;
  verified_at: string;
}

// ── Analytics ────────────────────────────────────────────────────────────────

export interface CanonicalFacilityAccessibility {
  facility_id: string;
  name: string;
  category: string;
  reachable_by_ambulance: boolean;
  reachable_by_two_wheeler: boolean;
  status_note: string;
}

export interface CanonicalVillageAnalyticsResponse {
  village_id: string;
  is_synthetic: boolean;
  metric_sources: Record<string, string>;
  total_road_segments: number;
  total_road_length_m: number;
  road_condition_distribution: Partial<Record<CanonicalRoadCondition, number>>;
  report_counts: {
    total: number;
    pending: number;
    verified: number;
    rejected: number;
    disputed: number;
  };
  evidence_freshness_distribution: Record<CanonicalFreshnessStatus, number>;
  access_critical_segment_ids: string[];
  essential_facility_accessibility: CanonicalFacilityAccessibility[];
  bottleneck_summary: {
    connected_component_count: number;
    critical_segment_count: number;
    critical_node_count: number;
  };
  generated_at: string;
}

// ── Monsoon Simulations ──────────────────────────────────────────────────────

export interface CanonicalAffectedSegment {
  segment_id: string;
  condition: CanonicalRoadCondition;
  closed: boolean;
  severity: string;
  reason: string;
}

export interface CanonicalSimulationRequest {
  village_id: string;
  scenario_id: string;
  vehicle: CanonicalVehicleCategory;
}

export interface CanonicalSimulationResponse {
  simulation_id: string;
  village_id: string;
  scenario_id: string;
  scenario_type: CanonicalScenarioType;
  name: string;
  vehicle: CanonicalVehicleCategory;
  is_simulation: boolean;
  is_simulated: boolean;
  provenance: CanonicalDataProvenance;
  affected_segments: CanonicalAffectedSegment[];
  affected_segment_ids: string[];
  closed_segment_ids: string[];
  connected_component_count: number;
  baseline_component_count: number;
  disconnected_node_ids: string[];
  unreachable_facility_ids: string[];
  baseline_route: CanonicalRouteItem | null;
  simulated_route: CanonicalRouteItem | null;
  route_comparison: {
    baseline_reachable: boolean;
    simulated_reachable: boolean;
    baseline_distance_m: number | null;
    simulated_distance_m: number | null;
    distance_delta_m: number | null;
    detour_required: boolean;
    summary: string;
  } | null;
  restrictions: string[];
  explanation: string;
  disclaimer: string;
  simulated_at: string;
}
