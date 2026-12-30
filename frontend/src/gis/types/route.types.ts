import type { LineString } from "geojson";

export type RouteDisplayRole = "primary" | "alternative" | "reference" | "restricted";

export interface RouteOverlayItem {
  id: string;
  label: string;
  role: RouteDisplayRole;
  geometry: LineString;
  segmentIds: string[];
  totalDistanceM?: number;
  isFixture?: boolean;
  isSimulated?: boolean;
  explanation?: string;
  uncertaintyFlags?: string[];
}
