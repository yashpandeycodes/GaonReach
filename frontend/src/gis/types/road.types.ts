import type { Feature, FeatureCollection, LineString, Point } from "geojson";

export type VehicleCategory = "ambulance" | "car" | "two_wheeler" | "fire_truck";

export type SimulationScenario =
  | "normal"
  | "heavy_rain"
  | "waterlogging"
  | "custom_closure";

export type RoadCondition =
  | "normal"
  | "potholes"
  | "damaged"
  | "muddy"
  | "waterlogging"
  | "obstruction"
  | "unknown";

export type RoadSurface = "paved" | "concrete" | "gravel" | "dirt" | "mixed";

export type RoadType =
  | "approach_road"
  | "main_road"
  | "secondary_road"
  | "residential_lane"
  | "service_road"
  | "agricultural_road"
  | "bridge";

export type NodeType =
  | "entrance"
  | "junction"
  | "residential_access"
  | "facility_access"
  | "landmark"
  | "bridge"
  | "dead_end"
  | "handover_candidate";

export type VerificationStatus =
  | "unverified"
  | "pending_review"
  | "community_reported"
  | "simulated_verified"
  | "confirmed"
  | "disputed"
  | "stale";

export interface RoadNodeProperties {
  id: string;
  village_id: string;
  name: string;
  node_type: NodeType;
  is_entry_point: boolean;
  is_handover_candidate: boolean;
  source: string;
  verification_status: VerificationStatus | string;
}

export interface RoadSegmentProperties {
  id: string;
  village_id: string;
  name: string;
  start_node_id: string;
  end_node_id: string;
  length_m: number;
  width_m: number | null;
  surface: RoadSurface | string | null;
  road_type: RoadType | string;
  condition: RoadCondition | string;
  is_bidirectional: boolean;
  is_bridge: boolean;
  waterlogging_prone: boolean;
  drainage_quality: string | null;
  source: string;
  verification_status: VerificationStatus | string;
}

export interface RoadObservation {
  observation_id: string;
  segment_id: string;
  condition: RoadCondition | string;
  severity: string;
  observed_at: string;
  source_type: string;
  verification_state: VerificationStatus | string;
  description: string;
  is_synthetic: boolean;
}

export interface ObservationsDocument {
  village_id: string;
  reference_timestamp: string;
  is_synthetic: boolean;
  provenance: string;
  note?: string;
  observations: RoadObservation[];
}

export type RoadNodeFeature = Feature<Point, RoadNodeProperties>;
export type RoadSegmentFeature = Feature<LineString, RoadSegmentProperties>;
export type RoadNodeCollection = FeatureCollection<Point, RoadNodeProperties>;
export type RoadSegmentCollection = FeatureCollection<LineString, RoadSegmentProperties>;
