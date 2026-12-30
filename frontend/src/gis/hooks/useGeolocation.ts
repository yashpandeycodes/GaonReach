"use client";

import { useCallback, useState } from "react";
import type { BoundingBox, GeolocationState } from "../types/map.types";
import { isPointInsideBounds } from "../utils/bounds";
import { MAP_CONFIG } from "../constants/mapConfig";

const INITIAL_STATE: GeolocationState = {
  status: "idle",
  coordinates: null,
  accuracyM: null,
  outsideVillage: false,
  message: null,
};

/**
 * Browser Geolocation hook triggered strictly on explicit user action.
 * Never persists or uploads user coordinates automatically.
 */
export function useGeolocation(villageBounds: BoundingBox | null) {
  const [state, setState] = useState<GeolocationState>(INITIAL_STATE);

  const requestLocation = useCallback(() => {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setState({
        ...INITIAL_STATE,
        status: "unsupported",
        message: "Geolocation is not supported in this browser.",
      });
      return;
    }

    setState({
      ...INITIAL_STATE,
      status: "loading",
      message: "Requesting current GPS location…",
    });

    navigator.geolocation.getCurrentPosition(
      (position) => {
        const coords: [number, number] = [
          position.coords.longitude,
          position.coords.latitude,
        ];
        const accuracyM = Math.round(position.coords.accuracy);
        const outsideVillage = villageBounds
          ? !isPointInsideBounds(coords, villageBounds, MAP_CONFIG.villageBoundsBufferDeg)
          : false;

        let message = `GPS located (±${accuracyM} m).`;
        if (accuracyM > 200) {
          message = `GPS accuracy is low (±${accuracyM} m). Verify your position on the map.`;
        }
        if (outsideVillage) {
          message =
            "Your current location is outside the Anandapur Demo Village area. It was not snapped to the synthetic network.";
        }

        setState({
          status: "granted",
          coordinates: coords,
          accuracyM,
          outsideVillage,
          message,
        });
      },
      (err) => {
        if (err.code === err.PERMISSION_DENIED) {
          setState({
            ...INITIAL_STATE,
            status: "denied",
            message: "Location permission was denied. You can still use the demo village entrance.",
          });
        } else if (err.code === err.TIMEOUT) {
          setState({
            ...INITIAL_STATE,
            status: "timeout",
            message: "Location request timed out. Please try again or pick a point on the map.",
          });
        } else {
          setState({
            ...INITIAL_STATE,
            status: "unavailable",
            message: "Current location is unavailable on this device.",
          });
        }
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 30000 },
    );
  }, [villageBounds]);

  const clearLocation = useCallback(() => setState(INITIAL_STATE), []);

  return { geolocation: state, requestLocation, clearLocation };
}
