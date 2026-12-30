import type { LayerVisibility, MapMode, MapTheme } from "../types/map.types";
import type { StyleSpecification } from "maplibre-gl";

export const MAP_CONFIG = {
  minZoom: 12,
  maxZoom: 19,
  fitPadding: { top: 64, bottom: 64, left: 64, right: 64 },
  maxSnapDistanceM: 350,
  narrowRoadThresholdM: 2.5,
  villageBoundsBufferDeg: 0.004,
} as const;

export const DEFAULT_LAYER_VISIBILITY: LayerVisibility = {
  roads: true,
  conditions: false,
  mainRoads: true,
  narrowLanes: true,
  waterloggingProne: true,
  facilities: true,
  landmarks: true,
  residential: true,
  junctions: true,
  roadLabels: false,
  nodeLabels: false,
  criticalInfrastructure: true,
  routes: true,
  simulation: true,
};

export function getDefaultVisibilityForMode(mode: MapMode): LayerVisibility {
  switch (mode) {
    case "emergency":
      return {
        ...DEFAULT_LAYER_VISIBILITY,
        conditions: true,
        criticalInfrastructure: true,
        roadLabels: false,
        residential: false,
      };
    case "admin":
      return {
        ...DEFAULT_LAYER_VISIBILITY,
        conditions: true,
        criticalInfrastructure: true,
        roadLabels: true,
      };
    case "simulation":
      return {
        ...DEFAULT_LAYER_VISIBILITY,
        conditions: true,
        simulation: true,
        waterloggingProne: true,
        criticalInfrastructure: true,
      };
    case "preview":
      return {
        ...DEFAULT_LAYER_VISIBILITY,
        conditions: false,
        roadLabels: true,
      };
    case "citizen":
    default:
      return { ...DEFAULT_LAYER_VISIBILITY };
  }
}

/**
 * Pure offline MapLibre style requiring zero external tile requests or API keys.
 * Ensures the village network remains visible if external tiles fail or are offline.
 */
export function createOfflineBaseStyle(theme: MapTheme): StyleSpecification {
  const isDark = theme === "dark";
  return {
    version: 8,
    name: isDark ? "GaonReach Offline Dark" : "GaonReach Offline Light",
    glyphs: "https://demotiles.maplibre.org/font/{fontstack}/{range}.pbf",
    sources: {},
    layers: [
      {
        id: "offline-background",
        type: "background",
        paint: {
          "background-color": isDark ? "#0f172a" : "#f1f5f9",
        },
      },
    ],
  };
}

/**
 * Optional public OpenStreetMap raster style with proper attribution.
 * Falls back transparently to offline background when tile requests fail.
 */
export function createOsmRasterStyle(theme: MapTheme): StyleSpecification {
  const isDark = theme === "dark";
  return {
    version: 8,
    name: "GaonReach OSM Raster",
    sources: {
      "osm-tiles": {
        type: "raster",
        tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
        tileSize: 256,
        attribution: "© OpenStreetMap contributors",
      },
    },
    layers: [
      {
        id: "offline-background",
        type: "background",
        paint: {
          "background-color": isDark ? "#0f172a" : "#f8fafc",
        },
      },
      {
        id: "osm-raster-layer",
        type: "raster",
        source: "osm-tiles",
        paint: {
          "raster-opacity": isDark ? 0.35 : 0.72,
          "raster-saturation": isDark ? -0.4 : -0.15,
        },
      },
    ],
  };
}
