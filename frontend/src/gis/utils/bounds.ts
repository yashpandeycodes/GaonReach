import type { FeatureCollection, Geometry } from "geojson";
import type { BoundingBox, LngLat } from "../types/map.types";
import { isValidLngLat } from "./coordinateUtils";

export function computeBoundsFromGeoJSON(
  collections: Array<FeatureCollection<Geometry> | undefined | null>,
): BoundingBox | null {
  let minLon = Infinity;
  let minLat = Infinity;
  let maxLon = -Infinity;
  let maxLat = -Infinity;

  const visit = (coord: unknown) => {
    if (!isValidLngLat(coord)) return;
    if (coord[0] < minLon) minLon = coord[0];
    if (coord[0] > maxLon) maxLon = coord[0];
    if (coord[1] < minLat) minLat = coord[1];
    if (coord[1] > maxLat) maxLat = coord[1];
  };

  for (const fc of collections) {
    if (!fc || !Array.isArray(fc.features)) continue;
    for (const feat of fc.features) {
      const geom = feat?.geometry;
      if (!geom) continue;
      if (geom.type === "Point") {
        visit(geom.coordinates);
      } else if (geom.type === "LineString" || geom.type === "MultiPoint") {
        geom.coordinates.forEach(visit);
      } else if (geom.type === "MultiLineString" || geom.type === "Polygon") {
        geom.coordinates.forEach((ring) => ring.forEach(visit));
      }
    }
  }

  if (!Number.isFinite(minLon) || !Number.isFinite(minLat)) {
    return null;
  }

  return { minLon, minLat, maxLon, maxLat };
}

export function boundsToMapLibre(
  bounds: BoundingBox,
): [[number, number], [number, number]] {
  return [
    [bounds.minLon, bounds.minLat],
    [bounds.maxLon, bounds.maxLat],
  ];
}

export function getBoundsCenter(bounds: BoundingBox): LngLat {
  return [
    (bounds.minLon + bounds.maxLon) / 2,
    (bounds.minLat + bounds.maxLat) / 2,
  ];
}

export function isPointInsideBounds(
  point: LngLat,
  bounds: BoundingBox,
  bufferDeg = 0.004,
): boolean {
  return (
    point[0] >= bounds.minLon - bufferDeg &&
    point[0] <= bounds.maxLon + bufferDeg &&
    point[1] >= bounds.minLat - bufferDeg &&
    point[1] <= bounds.maxLat + bufferDeg
  );
}
