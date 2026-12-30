"use client";

import { useCallback, useState } from "react";
import type { SelectedLocation, SelectionTargetMode } from "../types/map.types";

export interface UseMapSelectionOptions {
  initialRoadId?: string | null;
  initialOrigin?: SelectedLocation | null;
  initialDestination?: SelectedLocation | null;
  onRoadSelect?: (segmentId: string | null) => void;
  onOriginChange?: (origin: SelectedLocation | null) => void;
  onDestinationChange?: (destination: SelectedLocation | null) => void;
}

export function useMapSelection({
  initialRoadId = null,
  initialOrigin = null,
  initialDestination = null,
  onRoadSelect,
  onOriginChange,
  onDestinationChange,
}: UseMapSelectionOptions = {}) {
  const [selectedRoadId, setSelectedRoadIdState] = useState<string | null>(initialRoadId);
  const [hoveredRoadId, setHoveredRoadId] = useState<string | null>(null);
  const [origin, setOriginState] = useState<SelectedLocation | null>(initialOrigin);
  const [destination, setDestinationState] = useState<SelectedLocation | null>(
    initialDestination,
  );
  const [selectionMode, setSelectionMode] = useState<SelectionTargetMode>("none");
  const [snapMessage, setSnapMessage] = useState<string | null>(null);

  const selectRoad = useCallback(
    (segmentId: string | null) => {
      setSelectedRoadIdState(segmentId);
      onRoadSelect?.(segmentId);
    },
    [onRoadSelect],
  );

  const setOrigin = useCallback(
    (loc: SelectedLocation | null) => {
      setOriginState(loc);
      onOriginChange?.(loc);
      setSnapMessage(null);
    },
    [onOriginChange],
  );

  const setDestination = useCallback(
    (loc: SelectedLocation | null) => {
      setDestinationState(loc);
      onDestinationChange?.(loc);
      setSnapMessage(null);
    },
    [onDestinationChange],
  );

  const swapLocations = useCallback(() => {
    setOriginState((prevOrigin) => {
      setDestinationState((prevDest) => {
        onOriginChange?.(prevDest);
        onDestinationChange?.(prevOrigin);
        return prevOrigin;
      });
      return destination;
    });
  }, [destination, onOriginChange, onDestinationChange]);

  const clearLocations = useCallback(() => {
    setOriginState(null);
    setDestinationState(null);
    setSelectionMode("none");
    setSnapMessage(null);
    onOriginChange?.(null);
    onDestinationChange?.(null);
  }, [onOriginChange, onDestinationChange]);

  return {
    selectedRoadId,
    selectRoad,
    hoveredRoadId,
    setHoveredRoadId,
    origin,
    setOrigin,
    destination,
    setDestination,
    selectionMode,
    setSelectionMode,
    swapLocations,
    clearLocations,
    snapMessage,
    setSnapMessage,
  };
}
