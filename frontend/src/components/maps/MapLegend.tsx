"use client";

import { useState } from "react";
import { MAP_COLORS } from "../../gis/constants/mapColors";
import type { LayerVisibility } from "../../gis/types/map.types";
import styles from "./VillageMap.module.css";

export interface MapLegendProps {
  visibility: LayerVisibility;
  hasRoutes?: boolean;
  hasSimulation?: boolean;
}

export function MapLegend({
  visibility,
  hasRoutes = false,
  hasSimulation = false,
}: MapLegendProps) {
  const [open, setOpen] = useState(false);

  return (
    <div className={styles.panel}>
      <button
        type="button"
        className={styles.btn}
        style={{ width: "100%", justifyContent: "space-between", border: "none", padding: "2px 0" }}
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
      >
        <span>Map Legend</span>
        <span>{open ? "▾" : "▸"}</span>
      </button>

      {open ? (
        <div className={styles.legendList}>
          {visibility.roads && !visibility.conditions ? (
            <>
              <div className={styles.legendRow}>
                <span className={styles.swatchLine} style={{ borderColor: MAP_COLORS.mainRoad, borderTopWidth: 5 }} />
                <span>Main / approach road</span>
              </div>
              <div className={styles.legendRow}>
                <span className={styles.swatchLine} style={{ borderColor: MAP_COLORS.secondaryRoad, borderTopWidth: 3 }} />
                <span>Secondary / residential lane</span>
              </div>
              <div className={styles.legendRow}>
                <span className={styles.swatchLine} style={{ borderColor: MAP_COLORS.agriculturalRoad, borderTopStyle: "dashed", borderTopWidth: 3 }} />
                <span>Agricultural track (dashed)</span>
              </div>
            </>
          ) : null}

          {visibility.conditions ? (
            <>
              <div className={styles.legendRow}>
                <span className={styles.swatchLine} style={{ borderColor: MAP_COLORS.evidenceRecent }} />
                <span>Recent supporting evidence</span>
              </div>
              <div className={styles.legendRow}>
                <span className={styles.swatchLine} style={{ borderColor: MAP_COLORS.cautionUncertain }} />
                <span>Caution / potholes / muddy</span>
              </div>
              <div className={styles.legendRow}>
                <span className={styles.swatchLine} style={{ borderColor: MAP_COLORS.restrictedObstructed }} />
                <span>Restricted / obstructed</span>
              </div>
              <div className={styles.legendRow}>
                <span className={styles.swatchLine} style={{ borderColor: MAP_COLORS.unknownInsufficient }} />
                <span>Unknown / unverified</span>
              </div>
            </>
          ) : null}

          {visibility.waterloggingProne ? (
            <div className={styles.legendRow}>
              <span className={styles.swatchLine} style={{ borderColor: MAP_COLORS.waterlogging, borderTopStyle: "dashed" }} />
              <span>Waterlogging-prone</span>
            </div>
          ) : null}

          {visibility.criticalInfrastructure ? (
            <div className={styles.legendRow}>
              <span className={styles.swatchLine} style={{ borderColor: MAP_COLORS.restrictedObstructed, borderTopStyle: "dotted" }} />
              <span>Critical bridge segment</span>
            </div>
          ) : null}

          {visibility.facilities ? (
            <div className={styles.legendRow}>
              <span className={styles.swatchDot} style={{ background: MAP_COLORS.evidenceRecent }} />
              <span>Essential facilities</span>
            </div>
          ) : null}

          <div className={styles.legendRow}>
            <span className={styles.swatchDot} style={{ background: MAP_COLORS.origin }} />
            <span>Origin (A)</span>
          </div>
          <div className={styles.legendRow}>
            <span className={styles.swatchDot} style={{ background: MAP_COLORS.destination }} />
            <span>Destination (B)</span>
          </div>

          {hasRoutes ? (
            <>
              <div className={styles.legendRow}>
                <span className={styles.swatchLine} style={{ borderColor: MAP_COLORS.selectedRoute }} />
                <span>Selected / primary route</span>
              </div>
              <div className={styles.legendRow}>
                <span className={styles.swatchLine} style={{ borderColor: MAP_COLORS.alternativeRoute, borderTopStyle: "dashed" }} />
                <span>Alternative route</span>
              </div>
            </>
          ) : null}

          {hasSimulation ? (
            <div className={styles.legendRow}>
              <span className={styles.swatchLine} style={{ borderColor: MAP_COLORS.waterlogging, borderTopWidth: 5 }} />
              <span>Simulated override (active)</span>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
