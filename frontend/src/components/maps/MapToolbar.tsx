"use client";

import { useState } from "react";
import type {
  LayerVisibility,
  MapViewMode,
  SelectionTargetMode,
} from "../../gis/types/map.types";
import styles from "./VillageMap.module.css";

export interface MapToolbarProps {
  viewMode: MapViewMode;
  onViewModeChange: (mode: MapViewMode) => void;
  selectionMode: SelectionTargetMode;
  onSelectionModeChange: (mode: SelectionTargetMode) => void;
  visibility: LayerVisibility;
  onToggleLayer: (key: keyof LayerVisibility) => void;
  onShowAllLayers: () => void;
  onResetLayers: () => void;
  hasOriginOrDestination: boolean;
  onSwapLocations: () => void;
  onClearLocations: () => void;
}

const LAYER_ITEMS: Array<{ key: keyof LayerVisibility; label: string }> = [
  { key: "roads", label: "Road network" },
  { key: "conditions", label: "Road conditions" },
  { key: "mainRoads", label: "Main roads" },
  { key: "narrowLanes", label: "Narrow lanes" },
  { key: "waterloggingProne", label: "Waterlogging-prone" },
  { key: "criticalInfrastructure", label: "Critical segments" },
  { key: "facilities", label: "Essential facilities" },
  { key: "landmarks", label: "Local landmarks" },
  { key: "residential", label: "Residential access" },
  { key: "junctions", label: "Junctions" },
  { key: "roadLabels", label: "Road IDs" },
  { key: "nodeLabels", label: "Node IDs" },
  { key: "routes", label: "Route overlays" },
];

export function MapToolbar({
  viewMode,
  onViewModeChange,
  selectionMode,
  onSelectionModeChange,
  visibility,
  onToggleLayer,
  onShowAllLayers,
  onResetLayers,
  hasOriginOrDestination,
  onSwapLocations,
  onClearLocations,
}: MapToolbarProps) {
  const [layersOpen, setLayersOpen] = useState(false);

  return (
    <div className={styles.panel}>
      <div className={styles.toolbar}>
        <button
          type="button"
          className={`${styles.btn} ${viewMode === "standard" ? styles.btnActive : ""}`}
          onClick={() => onViewModeChange("standard")}
        >
          Standard
        </button>
        <button
          type="button"
          className={`${styles.btn} ${viewMode === "condition" ? styles.btnActive : ""}`}
          onClick={() => onViewModeChange("condition")}
        >
          Conditions
        </button>
        <button
          type="button"
          className={`${styles.btn} ${viewMode === "infrastructure" ? styles.btnActive : ""}`}
          onClick={() => onViewModeChange("infrastructure")}
        >
          Infra
        </button>
        <button
          type="button"
          className={`${styles.btn} ${layersOpen ? styles.btnActive : ""}`}
          onClick={() => setLayersOpen((v) => !v)}
          aria-expanded={layersOpen}
        >
          Layers
        </button>
      </div>

      <div className={styles.toolbar} style={{ marginTop: 6 }}>
        <button
          type="button"
          className={`${styles.btn} ${selectionMode === "origin" ? styles.btnActive : ""}`}
          onClick={() =>
            onSelectionModeChange(selectionMode === "origin" ? "none" : "origin")
          }
        >
          Pick Origin
        </button>
        <button
          type="button"
          className={`${styles.btn} ${selectionMode === "destination" ? styles.btnActive : ""}`}
          onClick={() =>
            onSelectionModeChange(
              selectionMode === "destination" ? "none" : "destination",
            )
          }
        >
          Pick Dest
        </button>
        {hasOriginOrDestination ? (
          <>
            <button type="button" className={styles.btn} onClick={onSwapLocations} title="Swap origin and destination">
              ⇄
            </button>
            <button type="button" className={`${styles.btn} ${styles.btnDanger}`} onClick={onClearLocations} title="Clear locations">
              Clear
            </button>
          </>
        ) : null}
      </div>

      {layersOpen ? (
        <div style={{ marginTop: 8, paddingTop: 8, borderTop: "1px solid #cbd5e1" }}>
          <div style={{ display: "flex", gap: 6, marginBottom: 6 }}>
            <button type="button" className={styles.btn} onClick={onShowAllLayers}>
              Show all
            </button>
            <button type="button" className={styles.btn} onClick={onResetLayers}>
              Reset defaults
            </button>
          </div>
          <div style={{ maxHeight: 190, overflowY: "auto" }}>
            {LAYER_ITEMS.map(({ key, label }) => (
              <label key={key} className={styles.layerCheck}>
                <input
                  type="checkbox"
                  checked={visibility[key]}
                  onChange={() => onToggleLayer(key)}
                />
                <span>{label}</span>
              </label>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}
