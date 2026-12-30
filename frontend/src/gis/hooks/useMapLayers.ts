"use client";

import { useCallback, useState } from "react";
import { getDefaultVisibilityForMode } from "../constants/mapConfig";
import type { LayerVisibility, MapMode, MapViewMode } from "../types/map.types";

export function useMapLayers(initialMode: MapMode = "citizen") {
  const [visibility, setVisibility] = useState<LayerVisibility>(() =>
    getDefaultVisibilityForMode(initialMode),
  );
  const [viewMode, setViewModeState] = useState<MapViewMode>("standard");

  const toggleLayer = useCallback((key: keyof LayerVisibility) => {
    setVisibility((prev) => ({ ...prev, [key]: !prev[key] }));
  }, []);

  const setViewMode = useCallback((mode: MapViewMode) => {
    setViewModeState(mode);
    setVisibility((prev) => {
      if (mode === "condition") {
        return { ...prev, conditions: true, criticalInfrastructure: false };
      }
      if (mode === "infrastructure") {
        return {
          ...prev,
          conditions: false,
          criticalInfrastructure: true,
          waterloggingProne: true,
          narrowLanes: true,
        };
      }
      return { ...prev, conditions: false };
    });
  }, []);

  const resetLayers = useCallback((mode: MapMode = initialMode) => {
    setVisibility(getDefaultVisibilityForMode(mode));
    setViewModeState("standard");
  }, [initialMode]);

  const showAllLayers = useCallback(() => {
    setVisibility({
      roads: true,
      conditions: true,
      mainRoads: true,
      narrowLanes: true,
      waterloggingProne: true,
      facilities: true,
      landmarks: true,
      residential: true,
      junctions: true,
      roadLabels: true,
      nodeLabels: false,
      criticalInfrastructure: true,
      routes: true,
      simulation: true,
    });
  }, []);

  return {
    visibility,
    setVisibility,
    toggleLayer,
    viewMode,
    setViewMode,
    resetLayers,
    showAllLayers,
  };
}
