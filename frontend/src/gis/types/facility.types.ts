import type { Feature, FeatureCollection, Point } from "geojson";
import type {
  ObservationsDocument,
  RoadNodeCollection,
  RoadSegmentCollection,
} from "./road.types";

export type FacilityCategory =
  | "health_centre"
  | "school"
  | "government_office"
  | "community_centre"
  | "market"
  | "child_care"
  | "emergency_assembly"
  | "water_supply";

export interface FacilityProperties {
  id: string;
  village_id: string;
  name: string;
  category: FacilityCategory | string;
  access_node_id: string;
  description: string;
  accessibility_metadata?: Record<string, boolean | string | number>;
  source: string;
  verification_status: string;
}

export interface LandmarkProperties {
  id: string;
  village_id: string;
  name: string;
  local_aliases?: string[];
  hindi_aliases?: string[];
  category: string;
  node_id: string;
  description: string;
  source: string;
  verification_status: string;
}

export interface ResidentialAccessProperties {
  id: string;
  village_id: string;
  name: string;
  node_id: string;
  cluster: string;
  source: string;
  verification_status: string;
}

export type FacilityFeature = Feature<Point, FacilityProperties>;
export type LandmarkFeature = Feature<Point, LandmarkProperties>;
export type ResidentialAccessFeature = Feature<Point, ResidentialAccessProperties>;

export type FacilityCollection = FeatureCollection<Point, FacilityProperties>;
export type LandmarkCollection = FeatureCollection<Point, LandmarkProperties>;
export type ResidentialAccessCollection = FeatureCollection<
  Point,
  ResidentialAccessProperties
>;

export interface VillageMetadata {
  village_id: string;
  name: string;
  state: string;
  country: string;
  crs: string;
  is_synthetic: boolean;
  provenance: string;
  disclaimer?: string;
  center: [number, number];
  bounding_box: {
    bbox: [number, number, number, number];
    min_lon: number;
    min_lat: number;
    max_lon: number;
    max_lat: number;
    center: [number, number];
  };
}

export interface VillageNetworkData {
  village: VillageMetadata;
  nodes: RoadNodeCollection;
  roads: RoadSegmentCollection;
  facilities: FacilityCollection;
  landmarks: LandmarkCollection;
  residentialAccess: ResidentialAccessCollection;
  observations?: ObservationsDocument;
  criticalSegmentIds?: string[];
}
