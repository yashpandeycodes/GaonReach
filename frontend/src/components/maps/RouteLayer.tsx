"use client";

import { useEffect } from "react";
import type { GeoJSONSource, Map as MapLibreMap, MapLayerMouseEvent } from "maplibre-gl";
import { LAYER_IDS, SOURCE_IDS } from "../../gis/constants/layerIds";
import { buildRouteLayerSpecs } from "../../gis/layers/routeStyles";
import type { RouteOverlayItem } from "../../gis/types/route.types";
import { buildRoutesGeoJSON } from "../../gis/utils/geojsonUtils";
import { hasLoadedStyle, runWhenStyleReady } from "../../gis/utils/styleLifecycle";

export interface RouteLayerProps {
  map: MapLibreMap | null;
  styleRevision: number;
  routes: RouteOverlayItem[];
  visible: boolean;
  onSelectRoute?: (routeId: string) => void;
}

export function RouteLayer({
  map,
  styleRevision,
  routes,
  visible,
  onSelectRoute,
}: RouteLayerProps) {
  useEffect(() => {
    if (!map) return;

    return runWhenStyleReady(map, () => {
      const data = buildRoutesGeoJSON(routes);
      const existing = map.getSource(SOURCE_IDS.routes) as GeoJSONSource | undefined;
      if (existing) {
        existing.setData(data);
      } else {
        map.addSource(SOURCE_IDS.routes, { type: "geojson", data });
      }

      for (const spec of buildRouteLayerSpecs()) {
        if (!map.getLayer(spec.id)) {
          map.addLayer(spec);
        }
      }

      const handleClick = (e: MapLayerMouseEvent) => {
        const id = e.features?.[0]?.properties?.id;
        if (id && onSelectRoute) onSelectRoute(String(id));
      };

      map.on("click", LAYER_IDS.routesAlternative, handleClick);
      map.on("click", LAYER_IDS.routesPrimary, handleClick);
      return () => {
        map.off("click", LAYER_IDS.routesAlternative, handleClick);
        map.off("click", LAYER_IDS.routesPrimary, handleClick);
      };
    });
  }, [map, styleRevision, routes, onSelectRoute]);

  useEffect(() => {
    if (!map || !hasLoadedStyle(map)) return;
    for (const id of [
      LAYER_IDS.routesCasing,
      LAYER_IDS.routesReference,
      LAYER_IDS.routesAlternative,
      LAYER_IDS.routesPrimary,
      LAYER_IDS.routesRestricted,
    ]) {
      if (map.getLayer(id)) {
        map.setLayoutProperty(id, "visibility", visible ? "visible" : "none");
      }
    }
  }, [map, styleRevision, visible]);

  return null;
}
