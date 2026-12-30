"use client";

import { useEffect } from "react";
import type { GeoJSONSource, Map as MapLibreMap, MapLayerMouseEvent } from "maplibre-gl";
import { LAYER_IDS, SOURCE_IDS } from "../../gis/constants/layerIds";
import { buildMarkerCircleLayers } from "../../gis/layers/markerStyles";
import type {
  ResidentialAccessCollection,
  ResidentialAccessFeature,
} from "../../gis/types/facility.types";
import type { MapTheme } from "../../gis/types/map.types";
import type { RoadNodeCollection } from "../../gis/types/road.types";
import { hasLoadedStyle, runWhenStyleReady } from "../../gis/utils/styleLifecycle";

export interface ResidentialLayerProps {
  map: MapLibreMap | null;
  styleRevision: number;
  nodes: RoadNodeCollection;
  residentialAccess: ResidentialAccessCollection;
  theme: MapTheme;
  showResidential: boolean;
  showJunctions: boolean;
  showNodeLabels: boolean;
  onSelectResidential: (item: ResidentialAccessFeature) => void;
}

export function ResidentialLayer({
  map,
  styleRevision,
  nodes,
  residentialAccess,
  theme,
  showResidential,
  showJunctions,
  showNodeLabels,
  onSelectResidential,
}: ResidentialLayerProps) {
  useEffect(() => {
    if (!map) return;

    return runWhenStyleReady(map, () => {
      const existingNodes = map.getSource(SOURCE_IDS.nodes) as GeoJSONSource | undefined;
      if (existingNodes) {
        existingNodes.setData(nodes);
      } else {
        map.addSource(SOURCE_IDS.nodes, { type: "geojson", data: nodes });
      }

      const existingRes = map.getSource(SOURCE_IDS.residential) as GeoJSONSource | undefined;
      if (existingRes) {
        existingRes.setData(residentialAccess);
      } else {
        map.addSource(SOURCE_IDS.residential, {
          type: "geojson",
          data: residentialAccess,
        });
      }

      const markerSpecs = buildMarkerCircleLayers(theme);
      for (const id of [
        LAYER_IDS.nodesBase,
        LAYER_IDS.nodesSpecial,
        LAYER_IDS.residentialCircles,
      ]) {
        const spec = markerSpecs.find((s) => s.id === id);
        if (spec && !map.getLayer(spec.id)) {
          map.addLayer(spec);
        }
      }

      if (!map.getLayer(LAYER_IDS.nodeLabels) && map.getStyle()?.glyphs) {
        map.addLayer({
          id: LAYER_IDS.nodeLabels,
          type: "symbol",
          source: SOURCE_IDS.nodes,
          layout: {
            "text-field": ["get", "id"],
            "text-size": 10,
            "text-offset": [0, 1.2],
            visibility: showNodeLabels ? "visible" : "none",
          },
          paint: {
            "text-color": theme === "dark" ? "#cbd5e1" : "#334155",
            "text-halo-color": theme === "dark" ? "#0f172a" : "#ffffff",
            "text-halo-width": 1.4,
          },
        });
      }

      const byId = new Map(residentialAccess.features.map((f) => [f.properties.id, f]));
      const handleClick = (e: MapLayerMouseEvent) => {
        const id = e.features?.[0]?.properties?.id;
        const found = id ? byId.get(String(id)) : undefined;
        if (found) onSelectResidential(found);
      };

      map.on("click", LAYER_IDS.residentialCircles, handleClick);
      return () => {
        map.off("click", LAYER_IDS.residentialCircles, handleClick);
      };
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, styleRevision, nodes, residentialAccess, theme, onSelectResidential]);

  useEffect(() => {
    if (!map || !hasLoadedStyle(map)) return;
    const setVis = (id: string, show: boolean) => {
      if (map.getLayer(id)) {
        map.setLayoutProperty(id, "visibility", show ? "visible" : "none");
      }
    };
    setVis(LAYER_IDS.nodesBase, showJunctions);
    setVis(LAYER_IDS.nodesSpecial, showJunctions);
    setVis(LAYER_IDS.residentialCircles, showResidential);
    setVis(LAYER_IDS.nodeLabels, showNodeLabels);
  }, [map, styleRevision, showResidential, showJunctions, showNodeLabels]);

  return null;
}
