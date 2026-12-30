"use client";

import { useEffect } from "react";
import type { GeoJSONSource, Map as MapLibreMap, MapLayerMouseEvent } from "maplibre-gl";
import { LAYER_IDS, SOURCE_IDS } from "../../gis/constants/layerIds";
import { buildMarkerCircleLayers } from "../../gis/layers/markerStyles";
import type { LandmarkCollection, LandmarkFeature } from "../../gis/types/facility.types";
import type { MapTheme } from "../../gis/types/map.types";
import { hasLoadedStyle, runWhenStyleReady } from "../../gis/utils/styleLifecycle";

export interface LandmarkLayerProps {
  map: MapLibreMap | null;
  styleRevision: number;
  landmarks: LandmarkCollection;
  theme: MapTheme;
  visible: boolean;
  onSelectLandmark: (landmark: LandmarkFeature) => void;
}

export function LandmarkLayer({
  map,
  styleRevision,
  landmarks,
  theme,
  visible,
  onSelectLandmark,
}: LandmarkLayerProps) {
  useEffect(() => {
    if (!map) return;

    return runWhenStyleReady(map, () => {
      const existing = map.getSource(SOURCE_IDS.landmarks) as GeoJSONSource | undefined;
      if (existing) {
        existing.setData(landmarks);
      } else {
        map.addSource(SOURCE_IDS.landmarks, { type: "geojson", data: landmarks });
      }

      const layer = buildMarkerCircleLayers(theme).find(
        (spec) => spec.id === LAYER_IDS.landmarksCircles,
      );
      if (layer && !map.getLayer(layer.id)) {
        map.addLayer(layer);
      }

      const byId = new Map(landmarks.features.map((f) => [f.properties.id, f]));
      const handleClick = (e: MapLayerMouseEvent) => {
        const id = e.features?.[0]?.properties?.id;
        const found = id ? byId.get(String(id)) : undefined;
        if (found) onSelectLandmark(found);
      };
      const handleEnter = () => {
        map.getCanvas().style.cursor = "pointer";
      };
      const handleLeave = () => {
        map.getCanvas().style.cursor = "";
      };

      map.on("click", LAYER_IDS.landmarksCircles, handleClick);
      map.on("mouseenter", LAYER_IDS.landmarksCircles, handleEnter);
      map.on("mouseleave", LAYER_IDS.landmarksCircles, handleLeave);

      return () => {
        map.off("click", LAYER_IDS.landmarksCircles, handleClick);
        map.off("mouseenter", LAYER_IDS.landmarksCircles, handleEnter);
        map.off("mouseleave", LAYER_IDS.landmarksCircles, handleLeave);
      };
    });
  }, [map, styleRevision, landmarks, theme, onSelectLandmark]);

  useEffect(() => {
    if (!map || !hasLoadedStyle(map)) return;
    if (map.getLayer(LAYER_IDS.landmarksCircles)) {
      map.setLayoutProperty(
        LAYER_IDS.landmarksCircles,
        "visibility",
        visible ? "visible" : "none",
      );
    }
  }, [map, styleRevision, visible]);

  return null;
}
