"use client";

import type { Map as MapLibreMap } from "maplibre-gl";
import styles from "./VillageMap.module.css";

export interface MapControlsProps {
  map: MapLibreMap | null;
  containerRef: React.RefObject<HTMLDivElement | null>;
  onResetView: () => void;
  onLocateUser: () => void;
  isLocating?: boolean;
}

export function MapControls({
  map,
  containerRef,
  onResetView,
  onLocateUser,
  isLocating = false,
}: MapControlsProps) {
  const handleFullscreen = () => {
    const el = containerRef.current;
    if (!el || typeof document === "undefined") return;
    if (document.fullscreenElement) {
      void document.exitFullscreen();
    } else if (el.requestFullscreen) {
      void el.requestFullscreen();
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6 }} aria-label="Map controls">
      <button
        type="button"
        className={`${styles.btn} ${styles.iconBtn}`}
        onClick={() => map?.zoomIn({ duration: 200 })}
        aria-label="Zoom in"
        title="Zoom in"
      >
        +
      </button>
      <button
        type="button"
        className={`${styles.btn} ${styles.iconBtn}`}
        onClick={() => map?.zoomOut({ duration: 200 })}
        aria-label="Zoom out"
        title="Zoom out"
      >
        −
      </button>
      <button
        type="button"
        className={`${styles.btn} ${styles.iconBtn}`}
        onClick={() => map?.resetNorth({ duration: 250 })}
        aria-label="Reset compass orientation"
        title="Reset orientation"
      >
        N
      </button>
      <button
        type="button"
        className={`${styles.btn} ${styles.iconBtn}`}
        onClick={onResetView}
        aria-label="Reset village view"
        title="Reset village view"
      >
        ⌂
      </button>
      <button
        type="button"
        className={`${styles.btn} ${styles.iconBtn}`}
        onClick={onLocateUser}
        aria-label="Use my current GPS location"
        title={isLocating ? "Locating…" : "My GPS location"}
      >
        ◎
      </button>
      <button
        type="button"
        className={`${styles.btn} ${styles.iconBtn}`}
        onClick={handleFullscreen}
        aria-label="Toggle fullscreen"
        title="Fullscreen"
      >
        ⛶
      </button>
    </div>
  );
}
