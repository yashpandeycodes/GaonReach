"use client";

import styles from "./VillageMap.module.css";

export interface MapLoadingStateProps {
  message?: string;
}

export function MapLoadingState({
  message = "Loading village geospatial network…",
}: MapLoadingStateProps) {
  return (
    <div className={styles.overlayState} role="status" aria-live="polite">
      <svg
        width="32"
        height="32"
        viewBox="0 0 24 24"
        fill="none"
        stroke="#065f46"
        strokeWidth="2.5"
        aria-hidden="true"
      >
        <path d="M12 2a10 10 0 1 0 10 10" strokeLinecap="round" />
      </svg>
      <strong>{message}</strong>
      <span style={{ fontSize: 12, opacity: 0.75 }}>
        EPSG:4326 GeoJSON • Local offline fallback ready
      </span>
    </div>
  );
}
