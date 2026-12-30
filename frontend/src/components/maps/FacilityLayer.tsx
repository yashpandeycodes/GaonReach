"use client";

import { useEffect } from "react";
import type { GeoJSONSource, Map as MapLibreMap, MapLayerMouseEvent } from "maplibre-gl";
import { LAYER_IDS, SOURCE_IDS } from "../../gis/constants/layerIds";
import { buildMarkerCircleLayers } from "../../gis/layers/markerStyles";
import type { FacilityCollection, FacilityFeature } from "../../gis/types/facility.types";
import type { MapTheme } from "../../gis/types/map.types";
import { hasLoadedStyle, runWhenStyleReady } from "../../gis/utils/styleLifecycle";

export interface FacilityLayerProps {
  map: MapLibreMap | null;
  styleRevision: number;
  facilities: FacilityCollection;
  theme: MapTheme;
  visible: boolean;
  onSelectFacility: (facility: FacilityFeature) => void;
}

export function FacilityLayer({
  map,
  styleRevision,
  facilities,
  theme,
  visible,
  onSelectFacility,
}: FacilityLayerProps) {
  useEffect(() => {
    if (!map) return;

    return runWhenStyleReady(map, () => {
      const existing = map.getSource(SOURCE_IDS.facilities) as GeoJSONSource | undefined;
      if (existing) {
        existing.setData(facilities);
      } else {
        map.addSource(SOURCE_IDS.facilities, { type: "geojson", data: facilities });
      }

      const layer = buildMarkerCircleLayers(theme).find(
        (spec) => spec.id === LAYER_IDS.facilitiesCircles,
      );
      if (layer && !map.getLayer(layer.id)) {
        map.addLayer(layer);
      }

      const byId = new Map(facilities.features.map((f) => [f.properties.id, f]));
      const handleClick = (e: MapLayerMouseEvent) => {
        const id = e.features?.[0]?.properties?.id;
        const found = id ? byId.get(String(id)) : undefined;
        if (found) onSelectFacility(found);
      };
      const handleEnter = () => {
        map.getCanvas().style.cursor = "pointer";
      };
      const handleLeave = () => {
        map.getCanvas().style.cursor = "";
      };

      map.on("click", LAYER_IDS.facilitiesCircles, handleClick);
      map.on("mouseenter", LAYER_IDS.facilitiesCircles, handleEnter);
      map.on("mouseleave", LAYER_IDS.facilitiesCircles, handleLeave);

      return () => {
        map.off("click", LAYER_IDS.facilitiesCircles, handleClick);
        map.off("mouseenter", LAYER_IDS.facilitiesCircles, handleEnter);
        map.off("mouseleave", LAYER_IDS.facilitiesCircles, handleLeave);
      };
    });
  }, [map, styleRevision, facilities, theme, onSelectFacility]);

  useEffect(() => {
    if (!map || !hasLoadedStyle(map)) return;
    if (map.getLayer(LAYER_IDS.facilitiesCircles)) {
      map.setLayoutProperty(
        LAYER_IDS.facilitiesCircles,
        "visibility",
        visible ? "visible" : "none",
      );
    }
  }, [map, styleRevision, visible]);

  return null;
}
