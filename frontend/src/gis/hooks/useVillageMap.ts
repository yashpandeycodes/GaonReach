"use client";

import { useEffect, useRef, useState } from "react";
import maplibregl, { type Map as MapLibreMap } from "maplibre-gl";
import {
  MAP_CONFIG,
  createOfflineBaseStyle,
  createOsmRasterStyle,
} from "../constants/mapConfig";
import type { BoundingBox, MapTheme } from "../types/map.types";
import { boundsToMapLibre, getBoundsCenter } from "../utils/bounds";

export interface UseVillageMapOptions {
  containerRef: React.RefObject<HTMLDivElement | null>;
  bounds: BoundingBox | null;
  theme: MapTheme;
  useOfflineBasemap?: boolean;
  onMapReady?: (map: MapLibreMap) => void;
}

export interface UseVillageMapResult {
  map: MapLibreMap | null;
  isLoaded: boolean;
  isOfflineFallback: boolean;
  error: string | null;
  styleRevision: number;
  resetView: () => void;
}

export function useVillageMap({
  containerRef,
  bounds,
  theme,
  useOfflineBasemap = false,
  onMapReady,
}: UseVillageMapOptions): UseVillageMapResult {
  const mapRef = useRef<MapLibreMap | null>(null);
  const boundsRef = useRef<BoundingBox | null>(bounds);
  const onMapReadyRef = useRef(onMapReady);
  const tileErrorCountRef = useRef(0);
  const switchedToOfflineRef = useRef(useOfflineBasemap);

  const [map, setMap] = useState<MapLibreMap | null>(null);
  const [isLoaded, setIsLoaded] = useState(false);
  const [isOfflineFallback, setIsOfflineFallback] = useState(useOfflineBasemap);
  const [error, setError] = useState<string | null>(null);
  const [styleRevision, setStyleRevision] = useState(0);

  boundsRef.current = bounds;
  onMapReadyRef.current = onMapReady;

  useEffect(() => {
    const container = containerRef.current;
    if (!container || mapRef.current) return;

    const initialCenter: [number, number] = boundsRef.current
      ? getBoundsCenter(boundsRef.current)
      : [85.8259, 20.2938];

    try {
      const style = useOfflineBasemap
        ? createOfflineBaseStyle(theme)
        : createOsmRasterStyle(theme);

      const instance = new maplibregl.Map({
        container,
        style,
        center: initialCenter,
        zoom: 14.5,
        minZoom: MAP_CONFIG.minZoom,
        maxZoom: MAP_CONFIG.maxZoom,
        attributionControl: { compact: true },
        preserveDrawingBuffer: false,
      });

      mapRef.current = instance;
      setMap(instance);

      const handleLoad = () => {
        setIsLoaded(true);
        setStyleRevision((r) => r + 1);
        if (boundsRef.current) {
          instance.fitBounds(boundsToMapLibre(boundsRef.current), {
            padding: MAP_CONFIG.fitPadding,
            duration: 0,
          });
        }
        onMapReadyRef.current?.(instance);
      };

      const handleStyleData = () => {
        if (instance.isStyleLoaded()) {
          setStyleRevision((r) => r + 1);
        }
      };

      const handleError = (evt: { error?: { message?: string }; sourceId?: string }) => {
        if (evt.sourceId === "osm-tiles" && !switchedToOfflineRef.current) {
          tileErrorCountRef.current += 1;
          if (tileErrorCountRef.current >= 2) {
            switchedToOfflineRef.current = true;
            setIsOfflineFallback(true);
            instance.setStyle(createOfflineBaseStyle(theme));
          }
          return;
        }
        if (evt.error?.message && !evt.sourceId) {
          setError(evt.error.message);
        }
      };

      instance.on("load", handleLoad);
      instance.on("style.load", handleStyleData);
      instance.on("error", handleError);

      const resizeObserver =
        typeof ResizeObserver !== "undefined"
          ? new ResizeObserver(() => {
              instance.resize();
            })
          : null;
      resizeObserver?.observe(container);

      return () => {
        resizeObserver?.disconnect();
        instance.off("load", handleLoad);
        instance.off("style.load", handleStyleData);
        instance.off("error", handleError);
        instance.remove();
        mapRef.current = null;
        setMap(null);
        setIsLoaded(false);
      };
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to initialize MapLibre GL JS (WebGL may be unavailable).",
      );
      return undefined;
    }
    // Intentionally initialize once per mounted container; theme/style updates happen below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [containerRef]);

  useEffect(() => {
    const instance = mapRef.current;
    if (!instance || !isLoaded) return;
    switchedToOfflineRef.current = useOfflineBasemap || switchedToOfflineRef.current;
    const nextStyle = switchedToOfflineRef.current
      ? createOfflineBaseStyle(theme)
      : createOsmRasterStyle(theme);
    instance.setStyle(nextStyle);
  }, [theme, useOfflineBasemap, isLoaded]);

  const resetView = () => {
    const instance = mapRef.current;
    if (!instance || !boundsRef.current) return;
    instance.fitBounds(boundsToMapLibre(boundsRef.current), {
      padding: MAP_CONFIG.fitPadding,
      duration: 450,
    });
  };

  return { map, isLoaded, isOfflineFallback, error, styleRevision, resetView };
}
