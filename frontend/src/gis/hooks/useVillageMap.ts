"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import type { Map as MapLibreMap } from "maplibre-gl";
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
  warning: string | null;
  styleRevision: number;
  resetView: () => void;
  retryInit: () => void;
}

const MAX_RETRIES = 2;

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
  const themeRef = useRef<MapTheme>(theme);
  const tileErrorCountRef = useRef(0);
  const switchedToOfflineRef = useRef(useOfflineBasemap);
  const appliedStyleKeyRef = useRef<string | null>(null);

  const [map, setMap] = useState<MapLibreMap | null>(null);
  const [isLoaded, setIsLoaded] = useState(false);
  const [isOfflineFallback, setIsOfflineFallback] = useState(useOfflineBasemap);
  const [error, setError] = useState<string | null>(null);
  const [warning, setWarning] = useState<string | null>(null);
  const [styleRevision, setStyleRevision] = useState(0);
  const [retryToken, setRetryToken] = useState(0);

  boundsRef.current = bounds;
  onMapReadyRef.current = onMapReady;
  themeRef.current = theme;

  useEffect(() => {
    const container = containerRef.current;
    if (!container || mapRef.current) return;

    const initialCenter: [number, number] = boundsRef.current
      ? getBoundsCenter(boundsRef.current)
      : [85.8259, 20.2938];

    try {
      const initialOffline = switchedToOfflineRef.current;
      const initialTheme = themeRef.current;
      const style = initialOffline
        ? createOfflineBaseStyle(initialTheme)
        : createOsmRasterStyle(initialTheme);
      appliedStyleKeyRef.current = `${initialTheme}:${initialOffline ? "offline" : "osm"}`;

      maplibregl.setWorkerUrl("/maplibre-gl-worker.mjs");

      const instance = new maplibregl.Map({
        container,
        style,
        center: initialCenter,
        zoom: 14.5,
        minZoom: MAP_CONFIG.minZoom,
        maxZoom: MAP_CONFIG.maxZoom,
        attributionControl: { compact: true },
      });

      mapRef.current = instance;
      setMap(instance);
      setError(null);

      const handleLoad = () => {
        setError(null);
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

      const handleStyleLoad = () => {
        // Unconditionally notify all GIS layer components that a style has
        // finished parsing so custom sources/layers are restored even while
        // external raster tiles are still loading.
        setStyleRevision((r) => r + 1);
      };

      const handleError = (evt: { error?: { message?: string }; sourceId?: string }) => {
        const msg = evt.error?.message ?? "";

        // Recoverable basemap tile failures -> switch cleanly to offline background
        if (evt.sourceId === "osm-tiles") {
          if (!switchedToOfflineRef.current) {
            tileErrorCountRef.current += 1;
            if (tileErrorCountRef.current >= 2) {
              const currentTheme = themeRef.current;
              switchedToOfflineRef.current = true;
              appliedStyleKeyRef.current = `${currentTheme}:offline`;
              setIsOfflineFallback(true);
              instance.setStyle(createOfflineBaseStyle(currentTheme));
            }
          }
          return;
        }

        // Fatal WebGL / context loss errors
        if (msg.toLowerCase().includes("webgl")) {
          setError(msg || "WebGL context unavailable for MapLibre GL JS.");
          return;
        }

        // Non-fatal layer / optional resource warnings (preserve map interactivity)
        if (msg) {
          if (typeof console !== "undefined" && typeof console.warn === "function") {
            console.warn("[GaonReach MapLibre]", msg);
          }
          setWarning(msg);
        }
      };

      instance.on("load", handleLoad);
      instance.on("style.load", handleStyleLoad);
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
        instance.off("style.load", handleStyleLoad);
        instance.off("error", handleError);
        instance.remove();
        mapRef.current = null;
        appliedStyleKeyRef.current = null;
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
    // Intentionally initialize once per mounted container or explicit retry.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [containerRef, retryToken]);

  useEffect(() => {
    const instance = mapRef.current;
    if (!instance || !isLoaded) return;

    const nextOffline = useOfflineBasemap || switchedToOfflineRef.current;
    const nextKey = `${theme}:${nextOffline ? "offline" : "osm"}`;
    // Avoid redundantly calling setStyle() immediately after initial load,
    // which wipes out custom GIS sources and layers.
    if (appliedStyleKeyRef.current === nextKey) return;

    switchedToOfflineRef.current = nextOffline;
    appliedStyleKeyRef.current = nextKey;
    if (nextOffline) {
      setIsOfflineFallback(true);
    }

    const nextStyle = nextOffline
      ? createOfflineBaseStyle(theme)
      : createOsmRasterStyle(theme);
    instance.setStyle(nextStyle);
  }, [theme, useOfflineBasemap, isLoaded]);

  const resetView = useCallback(() => {
    const instance = mapRef.current;
    if (!instance || !boundsRef.current) return;
    instance.fitBounds(boundsToMapLibre(boundsRef.current), {
      padding: MAP_CONFIG.fitPadding,
      duration: 450,
    });
  }, []);

  const retryInit = useCallback(() => {
    if (retryToken >= MAX_RETRIES) return;
    setError(null);
    setWarning(null);
    switchedToOfflineRef.current = true;
    setIsOfflineFallback(true);
    setRetryToken((n) => n + 1);
  }, [retryToken]);

  return {
    map,
    isLoaded,
    isOfflineFallback,
    error,
    warning,
    styleRevision,
    resetView,
    retryInit,
  };
}
