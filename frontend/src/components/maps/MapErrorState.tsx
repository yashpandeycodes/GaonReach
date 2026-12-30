"use client";

import styles from "./VillageMap.module.css";

export interface MapErrorStateProps {
  message: string;
  onRetry?: () => void;
}

export function MapErrorState({ message, onRetry }: MapErrorStateProps) {
  return (
    <div className={styles.overlayState} role="alert">
      <strong style={{ color: "#dc2626" }}>Map Display Error</strong>
      <p style={{ margin: 0, fontSize: 13, maxWidth: 360 }}>{message}</p>
      {onRetry ? (
        <button type="button" className={styles.btn} onClick={onRetry}>
          Retry
        </button>
      ) : null}
    </div>
  );
}
