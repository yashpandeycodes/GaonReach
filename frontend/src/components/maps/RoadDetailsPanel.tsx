"use client";

import type { RoadObservation, RoadSegmentFeature, VehicleCategory } from "../../gis/types";
import { formatDistanceM } from "../../gis/utils/distance";
import styles from "./VillageMap.module.css";

export interface RoadDetailsPanelProps {
  road: RoadSegmentFeature;
  observation?: RoadObservation | null;
  selectedVehicle: VehicleCategory;
  onClose: () => void;
  onSetOrigin: (road: RoadSegmentFeature) => void;
  onSetDestination: (road: RoadSegmentFeature) => void;
  onReportIssue?: (segmentId: string) => void;
}

export function RoadDetailsPanel({
  road,
  observation,
  selectedVehicle,
  onClose,
  onSetOrigin,
  onSetDestination,
  onReportIssue,
}: RoadDetailsPanelProps) {
  const p = road.properties;

  return (
    <div
      className={`${styles.panel} ${styles.detailsPanel}`}
      role="dialog"
      aria-label={`Road details for ${p.name}`}
    >
      <div className={styles.panelHeader}>
        <div>
          <h3 className={styles.panelTitle}>{p.name}</h3>
          <div style={{ fontSize: 11, color: "#64748b" }}>
            Segment {p.id} • {p.road_type.replace(/_/g, " ")}
          </div>
        </div>
        <button
          type="button"
          className={`${styles.btn} ${styles.iconBtn}`}
          onClick={onClose}
          aria-label="Close road details"
        >
          ×
        </button>
      </div>

      <div className={styles.kvGrid}>
        <span className={styles.kvKey}>Length</span>
        <span>{formatDistanceM(p.length_m)}</span>
        <span className={styles.kvKey}>Width</span>
        <span>{p.width_m !== null ? `${p.width_m.toFixed(1)} m` : "Unknown"}</span>
        <span className={styles.kvKey}>Surface</span>
        <span>{p.surface ?? "Unknown"}</span>
        <span className={styles.kvKey}>Condition</span>
        <span>{observation?.condition ?? p.condition ?? "unknown"}</span>
        <span className={styles.kvKey}>Waterlogging</span>
        <span>{p.waterlogging_prone ? "Prone (synthetic flag)" : "Not flagged"}</span>
        <span className={styles.kvKey}>Drainage</span>
        <span>{p.drainage_quality ?? "Unknown"}</span>
        <span className={styles.kvKey}>Source</span>
        <span>{observation?.source_type ?? p.source}</span>
        <span className={styles.kvKey}>Observed</span>
        <span>{observation?.observed_at ?? "No timestamp available"}</span>
        <span className={styles.kvKey}>Verification</span>
        <span>{observation?.verification_state ?? p.verification_status}</span>
        <span className={styles.kvKey}>Vehicle ({selectedVehicle})</span>
        <span>Suitability pending Member 3 AI assessment</span>
      </div>

      {observation?.description ? (
        <p style={{ fontSize: 11, margin: "0 0 10px", color: "#475569" }}>
          Note: {observation.description}
        </p>
      ) : null}

      <div className={styles.toolbar}>
        <button type="button" className={styles.btn} onClick={() => onSetOrigin(road)}>
          Set Origin
        </button>
        <button
          type="button"
          className={`${styles.btn} ${styles.btnActive}`}
          onClick={() => onSetDestination(road)}
        >
          Set Destination
        </button>
        {onReportIssue ? (
          <button
            type="button"
            className={`${styles.btn} ${styles.btnDanger}`}
            onClick={() => onReportIssue(p.id)}
          >
            Report Issue
          </button>
        ) : null}
      </div>
    </div>
  );
}
