"use client";

import { useEffect } from "react";
import type { GeoJSONSource, Map as MapLibreMap } from "maplibre-gl";
import { LAYER_IDS, SOURCE_IDS } from "../../gis/constants/layerIds";
import { MAP_COLORS } from "../../gis/constants/mapColors";
import type { ScenarioOverlayConfig } from "../../gis/types/map.types";
import type { RoadNodeCollection, RoadSegmentCollection } from "../../gis/types/road.types";
import { buildSimulationRoadsGeoJSON } from "../../gis/utils/geojsonUtils";
import { hasLoadedStyle, runWhenStyleReady } from "../../gis/utils/styleLifecycle";

export interface SimulationLayerProps {
  map: MapLibreMap | null;
  styleRevision: number;
  roads: RoadSegmentCollection;
  nodes: RoadNodeCollection;
  scenario: ScenarioOverlayConfig | null | undefined;
  visible: boolean;
}

export function SimulationLayer({
  map,
  styleRevision,
  roads,
  nodes,
  scenario,
  visible,
}: SimulationLayerProps) {
  useEffect(() => {
    if (!map) return;

    return runWhenStyleReady(map, () => {
      const roadOverlay = buildSimulationRoadsGeoJSON(roads, scenario);
      const existingRoad = map.getSource(SOURCE_IDS.simulation) as GeoJSONSource | undefined;
      if (existingRoad) {
        existingRoad.setData(roadOverlay);
      } else {
        map.addSource(SOURCE_IDS.simulation, { type: "geojson", data: roadOverlay });
      }

      const disconnectedSet = new Set(scenario?.disconnected_node_ids ?? []);
      const nodeOverlay = {
        type: "FeatureCollection" as const,
        features: nodes.features.filter((f) => disconnectedSet.has(f.properties.id)),
      };
      const existingNodes = map.getSource(SOURCE_IDS.simulationNodes) as GeoJSONSource | undefined;
      if (existingNodes) {
        existingNodes.setData(nodeOverlay);
      } else {
        map.addSource(SOURCE_IDS.simulationNodes, { type: "geojson", data: nodeOverlay });
      }

      if (!map.getLayer(LAYER_IDS.simulationCasing)) {
        map.addLayer({
          id: LAYER_IDS.simulationCasing,
          type: "line",
          source: SOURCE_IDS.simulation,
          layout: { "line-join": "round", "line-cap": "round" },
          paint: {
            "line-color": "#ffffff",
            "line-width": ["interpolate", ["linear"], ["zoom"], 13, 9.5, 17, 17],
            "line-opacity": 0.85,
          },
        });
      }

      if (!map.getLayer(LAYER_IDS.simulationOverlay)) {
        map.addLayer({
          id: LAYER_IDS.simulationOverlay,
          type: "line",
          source: SOURCE_IDS.simulation,
          layout: { "line-join": "round", "line-cap": "round" },
          paint: {
            "line-color": [
              "case",
              ["==", ["get", "sim_closed"], true],
              MAP_COLORS.restrictedObstructed,
              ["==", ["get", "sim_condition"], "waterlogging"],
              MAP_COLORS.waterlogging,
              MAP_COLORS.cautionUncertain,
            ],
            "line-width": ["interpolate", ["linear"], ["zoom"], 13, 5.5, 17, 11],
            "line-dasharray": [2, 1.5],
          },
        });
      }

      if (!map.getLayer(LAYER_IDS.simulationDisconnectedNodes)) {
        map.addLayer({
          id: LAYER_IDS.simulationDisconnectedNodes,
          type: "circle",
          source: SOURCE_IDS.simulationNodes,
          paint: {
            "circle-radius": 9,
            "circle-color": MAP_COLORS.restrictedObstructed,
            "circle-opacity": 0.25,
            "circle-stroke-color": MAP_COLORS.restrictedObstructed,
            "circle-stroke-width": 2.5,
          },
        });
      }
    });
  }, [map, styleRevision, roads, nodes, scenario]);

  useEffect(() => {
    if (!map || !hasLoadedStyle(map)) return;
    const show = visible && Boolean(scenario && scenario.affected_segments?.length);
    for (const id of [
      LAYER_IDS.simulationCasing,
      LAYER_IDS.simulationOverlay,
      LAYER_IDS.simulationDisconnectedNodes,
    ]) {
      if (map.getLayer(id)) {
        map.setLayoutProperty(id, "visibility", show ? "visible" : "none");
      }
    }
  }, [map, styleRevision, visible, scenario]);

  return null;
}
