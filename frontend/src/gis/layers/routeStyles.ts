import type { LineLayerSpecification } from "maplibre-gl";
import { MAP_COLORS } from "../constants/mapColors";
import { LAYER_IDS, SOURCE_IDS } from "../constants/layerIds";

export function buildRouteLayerSpecs(): LineLayerSpecification[] {
  return [
    {
      id: LAYER_IDS.routesCasing,
      type: "line",
      source: SOURCE_IDS.routes,
      filter: ["==", ["get", "role"], "primary"],
      layout: { "line-join": "round", "line-cap": "round" },
      paint: {
        "line-color": "#ffffff",
        "line-width": ["interpolate", ["linear"], ["zoom"], 13, 9, 17, 16],
        "line-opacity": 0.92,
      },
    },
    {
      id: LAYER_IDS.routesReference,
      type: "line",
      source: SOURCE_IDS.routes,
      filter: ["==", ["get", "role"], "reference"],
      layout: { "line-join": "round", "line-cap": "round" },
      paint: {
        "line-color": "#2563EB",
        "line-width": ["interpolate", ["linear"], ["zoom"], 13, 3.8, 17, 7],
        "line-dasharray": [2, 2],
        "line-opacity": 0.85,
      },
    },
    {
      id: LAYER_IDS.routesAlternative,
      type: "line",
      source: SOURCE_IDS.routes,
      filter: ["==", ["get", "role"], "alternative"],
      layout: { "line-join": "round", "line-cap": "round" },
      paint: {
        "line-color": MAP_COLORS.alternativeRoute,
        "line-width": ["interpolate", ["linear"], ["zoom"], 13, 4.5, 17, 8.5],
        "line-dasharray": [3, 2],
        "line-opacity": 0.92,
      },
    },
    {
      id: LAYER_IDS.routesPrimary,
      type: "line",
      source: SOURCE_IDS.routes,
      filter: ["==", ["get", "role"], "primary"],
      layout: { "line-join": "round", "line-cap": "round" },
      paint: {
        "line-color": MAP_COLORS.selectedRoute,
        "line-width": ["interpolate", ["linear"], ["zoom"], 13, 5.5, 17, 10.5],
      },
    },
    {
      id: LAYER_IDS.routesRestricted,
      type: "line",
      source: SOURCE_IDS.routes,
      filter: ["==", ["get", "role"], "restricted"],
      layout: { "line-join": "round", "line-cap": "round" },
      paint: {
        "line-color": MAP_COLORS.restrictedObstructed,
        "line-width": ["interpolate", ["linear"], ["zoom"], 13, 5, 17, 9],
        "line-dasharray": [1.5, 1.5],
      },
    },
  ];
}
