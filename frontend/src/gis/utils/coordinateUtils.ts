import type { LngLat } from "../types/map.types";

export function isValidLngLat(value: unknown): value is LngLat {
  if (!Array.isArray(value) || value.length < 2) return false;
  const [lon, lat] = value;
  return (
    typeof lon === "number" &&
    typeof lat === "number" &&
    Number.isFinite(lon) &&
    Number.isFinite(lat) &&
    lon >= -180 &&
    lon <= 180 &&
    lat >= -90 &&
    lat <= 90
  );
}

export function formatCoords(coords: LngLat, precision = 5): string {
  return `${coords[1].toFixed(precision)}°N, ${coords[0].toFixed(precision)}°E`;
}

export function toLngLatTuple(coords: [number, number] | number[]): LngLat {
  return [Number(coords[0]), Number(coords[1])];
}
