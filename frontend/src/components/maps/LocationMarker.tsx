"use client";

import { useEffect, useRef } from "react";
import * as maplibregl from "maplibre-gl";
import type { Map as MapLibreMap, Marker } from "maplibre-gl";
import type { LngLat } from "../../gis/types/map.types";
import { MAP_COLORS } from "../../gis/constants/mapColors";

export interface LocationMarkerProps {
  map: MapLibreMap | null;
  coordinates: LngLat | null;
  variant: "origin" | "destination" | "gps";
  label?: string;
}

function createPinElement(variant: LocationMarkerProps["variant"], label?: string): HTMLDivElement {
  const el = document.createElement("div");
  const color =
    variant === "origin"
      ? MAP_COLORS.origin
      : variant === "destination"
        ? MAP_COLORS.destination
        : "#2563eb";
  const text = variant === "origin" ? "A" : variant === "destination" ? "B" : "•";

  el.setAttribute("aria-label", label ?? variant);
  el.style.width = variant === "gps" ? "16px" : "26px";
  el.style.height = variant === "gps" ? "16px" : "26px";
  el.style.borderRadius = "999px";
  el.style.background = color;
  el.style.color = "#ffffff";
  el.style.border = "2.5px solid #ffffff";
  el.style.boxShadow = "0 2px 8px rgba(15, 23, 42, 0.35)";
  el.style.display = "flex";
  el.style.alignItems = "center";
  el.style.justifyContent = "center";
  el.style.fontWeight = "800";
  el.style.fontSize = "12px";
  el.style.cursor = "default";
  el.textContent = text;
  return el;
}

export function LocationMarker({ map, coordinates, variant, label }: LocationMarkerProps) {
  const markerRef = useRef<Marker | null>(null);

  useEffect(() => {
    if (!map || !coordinates) {
      markerRef.current?.remove();
      markerRef.current = null;
      return;
    }

    if (!markerRef.current) {
      markerRef.current = new maplibregl.Marker({
        element: createPinElement(variant, label),
      })
        .setLngLat(coordinates)
        .addTo(map);
    } else {
      markerRef.current.setLngLat(coordinates);
    }

    return () => {
      markerRef.current?.remove();
      markerRef.current = null;
    };
  }, [map, coordinates, variant, label]);

  return null;
}
