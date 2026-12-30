import type {
  RoadCondition,
  VehicleCategory,
  SimulationScenario,
} from "./road.types";

export type MapMode = "citizen" | "emergency" | "admin" | "simulation" | "preview";

export type MapViewMode = "standard" | "condition" | "infrastructure";

export type MapTheme = "light" | "dark";

export type SelectionTargetMode = "none" | "origin" | "destination";

export type LngLat = [number, number];

export interface BoundingBox {
  minLon: number;
  minLat: number;
  maxLon: number;
  maxLat: number;
}

export interface SelectedLocation {
  id: string;
  name: string;
  coordinates: LngLat;
  nodeId: string;
  type: "entrance" | "junction" | "facility" | "landmark" | "residential" | "map_click";
  snapDistanceM?: number;
}

export interface LayerVisibility {
  roads: boolean;
  conditions: boolean;
  mainRoads: boolean;
  narrowLanes: boolean;
  waterloggingProne: boolean;
  facilities: boolean;
  landmarks: boolean;
  residential: boolean;
  junctions: boolean;
  roadLabels: boolean;
  nodeLabels: boolean;
  criticalInfrastructure: boolean;
  routes: boolean;
  simulation: boolean;
}

export interface SimulationOverlaySegment {
  segment_id: string;
  condition: RoadCondition;
  closed: boolean;
  severity?: string;
  reason?: string;
}

export interface ScenarioOverlayConfig {
  scenario_id: string;
  village_id?: string;
  name: string;
  scenario_type?: SimulationScenario | string;
  is_simulation: true;
  provenance?: "simulated" | string;
  description?: string;
  explanation?: string;
  affected_segments: SimulationOverlaySegment[];
  disconnected_node_ids?: string[];
  disconnected_facility_ids?: string[];
}

export interface SearchResultItem {
  id: string;
  label: string;
  subtitle: string;
  category: "road" | "facility" | "landmark" | "residential" | "junction";
  coordinates: LngLat;
  nodeId?: string;
  segmentId?: string;
}

export interface GeolocationState {
  status: "idle" | "loading" | "granted" | "denied" | "unavailable" | "timeout" | "unsupported";
  coordinates: LngLat | null;
  accuracyM: number | null;
  outsideVillage: boolean;
  message: string | null;
}

export type MapClickHandler = (coords: LngLat) => void;

export interface VillageMapCallbacks {
  onRoadSelect?: (segmentId: string | null) => void;
  onLocationSelect?: (location: SelectedLocation) => void;
  onOriginChange?: (origin: SelectedLocation | null) => void;
  onDestinationChange?: (destination: SelectedLocation | null) => void;
  onReportIssue?: (segmentId: string) => void;
  onRouteSelect?: (routeId: string) => void;
  onRequestRoute?: (origin: SelectedLocation, destination: SelectedLocation, vehicle: VehicleCategory) => void;
  onMapReady?: () => void;
}
