"use client";

import { useEffect } from "react";
import type {
  FilterSpecification,
  GeoJSONSource,
  Map as MapLibreMap,
  MapLayerMouseEvent,
} from "maplibre-gl";
import { LAYER_IDS, SOURCE_IDS } from "../../gis/constants/layerIds";
import { buildRoadLayerSpecs } from "../../gis/layers/roadStyles";
import type { LayerVisibility, MapTheme } from "../../gis/types/map.types";
import type { RoadObservation, RoadSegmentCollection } from "../../gis/types/road.types";
import { buildEnrichedRoadsGeoJSON } from "../../gis/utils/geojsonUtils";
import { hasLoadedStyle, runWhenStyleReady } from "../../gis/utils/styleLifecycle";

export interface RoadLayerProps {
  map: MapLibreMap | null;
  styleRevision: number;
  roads: RoadSegmentCollection;
  observations?: RoadObservation[];
  criticalSegmentIds?: string[];
  theme: MapTheme;
  visibility: LayerVisibility;
  selectedRoadId: string | null;
  hoveredRoadId: string | null;
  onHoverRoad: (id: string | null, name?: string | null) => void;
  onSelectRoad: (id: string) => void;
}

export function RoadLayer({
  map,
  styleRevision,
  roads,
  observations,
  criticalSegmentIds,
  theme,
  visibility,
  selectedRoadId,
  hoveredRoadId,
  onHoverRoad,
  onSelectRoad,
}: RoadLayerProps) {
  useEffect(() => {
    if (!map) return;

    return runWhenStyleReady(map, () => {
      const data = buildEnrichedRoadsGeoJSON(roads, observations, criticalSegmentIds);
      const existing = map.getSource(SOURCE_IDS.roads) as GeoJSONSource | undefined;
      if (existing) {
        existing.setData(data);
      } else {
        map.addSource(SOURCE_IDS.roads, { type: "geojson", data });
      }

      const specs = buildRoadLayerSpecs(theme);
      for (const spec of specs) {
        if (!map.getLayer(spec.id)) {
          map.addLayer(spec);
        }
      }

      if (!map.getLayer(LAYER_IDS.roadLabels) && map.getStyle()?.glyphs) {
        map.addLayer({
          id: LAYER_IDS.roadLabels,
          type: "symbol",
          source: SOURCE_IDS.roads,
          layout: {
            "symbol-placement": "line",
            "text-field": ["get", "id"],
            "text-size": 10,
            visibility: visibility.roadLabels ? "visible" : "none",
          },
          paint: {
            "text-color": theme === "dark" ? "#f8fafc" : "#0f172a",
            "text-halo-color": theme === "dark" ? "#0f172a" : "#ffffff",
            "text-halo-width": 1.5,
          },
        });
      }

      const handleMove = (e: MapLayerMouseEvent) => {
        const feat = e.features?.[0];
        if (!feat) return;
        map.getCanvas().style.cursor = "pointer";
        onHoverRoad(String(feat.properties?.id ?? ""), String(feat.properties?.name ?? ""));
      };

      const handleLeave = () => {
        map.getCanvas().style.cursor = "";
        onHoverRoad(null, null);
      };

      const handleClick = (e: MapLayerMouseEvent) => {
        const feat = e.features?.[0];
        const id = feat?.properties?.id;
        if (id) onSelectRoad(String(id));
      };

      map.on("mousemove", LAYER_IDS.roadsHit, handleMove);
      map.on("mouseleave", LAYER_IDS.roadsHit, handleLeave);
      map.on("click", LAYER_IDS.roadsHit, handleClick);

      return () => {
        map.off("mousemove", LAYER_IDS.roadsHit, handleMove);
        map.off("mouseleave", LAYER_IDS.roadsHit, handleLeave);
        map.off("click", LAYER_IDS.roadsHit, handleClick);
      };
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, styleRevision, roads, observations, criticalSegmentIds, theme]);

  useEffect(() => {
    if (!map || !hasLoadedStyle(map)) return;
    const setVis = (id: string, show: boolean) => {
      if (map.getLayer(id)) {
        map.setLayoutProperty(id, "visibility", show ? "visible" : "none");
      }
    };
    setVis(LAYER_IDS.roadsCasing, visibility.roads);
    setVis(LAYER_IDS.roadsBase, visibility.roads);
    setVis(LAYER_IDS.roadsAgricultural, visibility.roads);
    setVis(LAYER_IDS.roadsCondition, visibility.roads && visibility.conditions);
    setVis(LAYER_IDS.roadsWaterlogging, visibility.roads && visibility.waterloggingProne);
    setVis(LAYER_IDS.roadsCritical, visibility.roads && visibility.criticalInfrastructure);
    setVis(LAYER_IDS.roadsHit, visibility.roads);
    setVis(LAYER_IDS.roadLabels, visibility.roads && visibility.roadLabels);

    if (map.getLayer(LAYER_IDS.roadsBase)) {
      const filters: unknown[] = [
        "all",
        ["!=", ["get", "road_type"], "agricultural_road"],
      ];
      if (!visibility.mainRoads) {
        filters.push(["!", ["in", ["get", "road_type"], ["literal", ["main_road", "approach_road"]]]]);
      }
      if (!visibility.narrowLanes) {
        filters.push(["!=", ["get", "is_narrow"], true]);
      }
      map.setFilter(
        LAYER_IDS.roadsBase,
        filters as FilterSpecification,
      );
    }

    if (map.getLayer(LAYER_IDS.roadsAgricultural)) {
      const agFilters: unknown[] = [
        "all",
        ["==", ["get", "road_type"], "agricultural_road"],
      ];
      if (!visibility.narrowLanes) {
        agFilters.push(["!=", ["get", "is_narrow"], true]);
      }
      map.setFilter(
        LAYER_IDS.roadsAgricultural,
        agFilters as FilterSpecification,
      );
    }
  }, [map, styleRevision, visibility]);

  useEffect(() => {
    if (!map || !hasLoadedStyle(map)) return;
    if (map.getLayer(LAYER_IDS.roadsSelected)) {
      map.setFilter(LAYER_IDS.roadsSelected, ["==", ["get", "id"], selectedRoadId ?? ""]);
    }
    if (map.getLayer(LAYER_IDS.roadsHover)) {
      map.setFilter(LAYER_IDS.roadsHover, ["==", ["get", "id"], hoveredRoadId ?? ""]);
    }
  }, [map, styleRevision, selectedRoadId, hoveredRoadId]);

  return null;
}
