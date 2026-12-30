"use client";

import styles from "./VillageMap.module.css";

export interface MapContainerProps {
  theme: "light" | "dark";
  className?: string;
  children: React.ReactNode;
}

export function MapContainer({ theme, className, children }: MapContainerProps) {
  return (
    <div
      className={`${styles.root} ${theme === "dark" ? styles.dark : ""} ${className ?? ""}`}
      data-testid="gaonreach-village-map"
    >
      {children}
    </div>
  );
}
