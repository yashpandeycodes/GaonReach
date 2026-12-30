"use client";

import styles from "./VillageMap.module.css";

export interface MapPopupProps {
  title: string;
  subtitle?: string;
  details: Array<{ label: string; value: string }>;
  onClose: () => void;
  onSetDestination?: () => void;
  onSetOrigin?: () => void;
}

export function MapPopup({
  title,
  subtitle,
  details,
  onClose,
  onSetDestination,
  onSetOrigin,
}: MapPopupProps) {
  return (
    <div className={`${styles.panel} ${styles.detailsPanel}`} role="dialog" aria-label={title}>
      <div className={styles.panelHeader}>
        <div>
          <h3 className={styles.panelTitle}>{title}</h3>
          {subtitle ? (
            <div style={{ fontSize: 11, color: "#64748b" }}>{subtitle}</div>
          ) : null}
        </div>
        <button
          type="button"
          className={`${styles.btn} ${styles.iconBtn}`}
          onClick={onClose}
          aria-label="Close popup"
        >
          ×
        </button>
      </div>

      <div className={styles.kvGrid}>
        {details.map((row) => (
          <div key={row.label} style={{ display: "contents" }}>
            <span className={styles.kvKey}>{row.label}</span>
            <span>{row.value}</span>
          </div>
        ))}
      </div>

      {onSetOrigin || onSetDestination ? (
        <div className={styles.toolbar}>
          {onSetOrigin ? (
            <button type="button" className={styles.btn} onClick={onSetOrigin}>
              Set Origin
            </button>
          ) : null}
          {onSetDestination ? (
            <button type="button" className={`${styles.btn} ${styles.btnActive}`} onClick={onSetDestination}>
              Set Destination
            </button>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
