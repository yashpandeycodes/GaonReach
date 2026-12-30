import type { CircleLayerSpecification } from "maplibre-gl";
import { FACILITY_COLORS, MAP_COLORS } from "../constants/mapColors";
import { LAYER_IDS, SOURCE_IDS } from "../constants/layerIds";
import type { MapTheme } from "../types/map.types";

export function buildMarkerCircleLayers(theme: MapTheme): CircleLayerSpecification[] {
  const isDark = theme === "dark";
  const stroke = isDark ? "#0f172a" : "#ffffff";

  return [
    {
      id: LAYER_IDS.nodesBase,
      type: "circle",
      source: SOURCE_IDS.nodes,
      paint: {
        "circle-radius": ["interpolate", ["linear"], ["zoom"], 13, 2.8, 17, 5.2],
        "circle-color": isDark ? "#cbd5e1" : "#f8fafc",
        "circle-stroke-color": isDark ? "#334155" : "#475569",
        "circle-stroke-width": 1.4,
      },
    },
    {
      id: LAYER_IDS.nodesSpecial,
      type: "circle",
      source: SOURCE_IDS.nodes,
      filter: [
        "any",
        ["==", ["get", "is_entry_point"], true],
        ["==", ["get", "is_handover_candidate"], true],
      ],
      paint: {
        "circle-radius": ["interpolate", ["linear"], ["zoom"], 13, 5.5, 17, 9],
        "circle-color": [
          "case",
          ["==", ["get", "is_entry_point"], true],
          MAP_COLORS.entrance,
          MAP_COLORS.handover,
        ],
        "circle-stroke-color": stroke,
        "circle-stroke-width": 2.2,
      },
    },
    {
      id: LAYER_IDS.residentialCircles,
      type: "circle",
      source: SOURCE_IDS.residential,
      minzoom: 13.5,
      paint: {
        "circle-radius": ["interpolate", ["linear"], ["zoom"], 13.5, 3.6, 17, 6.2],
        "circle-color": MAP_COLORS.residential,
        "circle-stroke-color": stroke,
        "circle-stroke-width": 1.5,
        "circle-opacity": 0.9,
      },
    },
    {
      id: LAYER_IDS.landmarksCircles,
      type: "circle",
      source: SOURCE_IDS.landmarks,
      paint: {
        "circle-radius": ["interpolate", ["linear"], ["zoom"], 13, 4.8, 17, 8],
        "circle-color": "#7c3aed",
        "circle-stroke-color": stroke,
        "circle-stroke-width": 1.8,
      },
    },
    {
      id: LAYER_IDS.facilitiesCircles,
      type: "circle",
      source: SOURCE_IDS.facilities,
      paint: {
        "circle-radius": ["interpolate", ["linear"], ["zoom"], 13, 6.8, 17, 11],
        "circle-color": [
          "match",
          ["get", "category"],
          "health_centre",
          FACILITY_COLORS.health_centre,
          "school",
          FACILITY_COLORS.school,
          "government_office",
          FACILITY_COLORS.government_office,
          "market",
          FACILITY_COLORS.market,
          "water_supply",
          FACILITY_COLORS.water_supply,
          "emergency_assembly",
          FACILITY_COLORS.emergency_assembly,
          "community_centre",
          FACILITY_COLORS.community_centre,
          "child_care",
          FACILITY_COLORS.child_care,
          MAP_COLORS.forestGreen,
        ],
        "circle-stroke-color": stroke,
        "circle-stroke-width": 2.4,
      },
    },
  ];
}
