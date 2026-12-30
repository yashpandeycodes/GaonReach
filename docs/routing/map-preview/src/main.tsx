import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "maplibre-gl/dist/maplibre-gl.css";
import { MapPreview, type PrecomputedRoutesIndex } from "@maps/MapPreview";
import { normalizeScenarioConfig, normalizeVillageNetwork } from "@gis/data/demoDataLoader";
import type {
  FacilityCollection,
  LandmarkCollection,
  ObservationsDocument,
  ResidentialAccessCollection,
  RoadNodeCollection,
  RoadSegmentCollection,
  VillageMetadata,
} from "@gis/types";

import villageJson from "@datasets/synthetic/village.json";
import nodesGeoJson from "@datasets/synthetic/nodes.geojson?raw";
import roadsGeoJson from "@datasets/synthetic/roads.geojson?raw";
import facilitiesGeoJson from "@datasets/synthetic/facilities.geojson?raw";
import landmarksGeoJson from "@datasets/synthetic/landmarks.geojson?raw";
import residentialGeoJson from "@datasets/synthetic/residential_access.geojson?raw";
import observationsJson from "@datasets/synthetic/observations.json";
import summaryJson from "@datasets/processed/network_summary.json";
import precomputedRoutesJson from "@datasets/processed/precomputed_routes.json";

import scNormal from "@datasets/scenarios/normal.json";
import scHeavyRain from "@datasets/scenarios/heavy_rain.json";
import scLocalizedWl from "@datasets/scenarios/localized_waterlogging.json";
import scBridgeClosure from "@datasets/scenarios/bridge_closure.json";
import scRestrictedLane from "@datasets/scenarios/restricted_final_lane.json";

const network = normalizeVillageNetwork({
  village: villageJson as unknown as VillageMetadata,
  nodes: JSON.parse(nodesGeoJson) as RoadNodeCollection,
  roads: JSON.parse(roadsGeoJson) as RoadSegmentCollection,
  facilities: JSON.parse(facilitiesGeoJson) as FacilityCollection,
  landmarks: JSON.parse(landmarksGeoJson) as LandmarkCollection,
  residentialAccess: JSON.parse(residentialGeoJson) as ResidentialAccessCollection,
  observations: observationsJson as ObservationsDocument,
  criticalSegmentIds: summaryJson.critical_segment_ids,
});

const scenarios = {
  normal: normalizeScenarioConfig(scNormal as Record<string, unknown>),
  heavy_rain: normalizeScenarioConfig(scHeavyRain as Record<string, unknown>),
  localized_waterlogging: normalizeScenarioConfig(scLocalizedWl as Record<string, unknown>),
  bridge_closure: {
    ...normalizeScenarioConfig(scBridgeClosure as Record<string, unknown>),
    disconnected_node_ids: summaryJson.scenario_validation_results.demo_c_disconnected_cluster.disconnected_nodes,
    disconnected_facility_ids: summaryJson.scenario_validation_results.demo_c_disconnected_cluster.disconnected_facility_ids,
  },
  restricted_final_lane: normalizeScenarioConfig(scRestrictedLane as Record<string, unknown>),
};

const rootEl = document.getElementById("root");
if (rootEl) {
  createRoot(rootEl).render(
    <StrictMode>
      <MapPreview
        network={network}
        scenarios={scenarios}
        precomputedRoutes={precomputedRoutesJson as unknown as PrecomputedRoutesIndex}
      />
    </StrictMode>,
  );
}
