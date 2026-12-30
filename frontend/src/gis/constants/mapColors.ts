export const MAP_COLORS = {
  // Brand & UI palette
  forestGreen: "#065F46",
  emerald: "#10B981",
  navy: "#0F172A",
  slate: "#475569",
  background: "#F8FAFC",
  white: "#FFFFFF",
  danger: "#DC2626",
  warning: "#F59E0B",

  // Road condition semantic palette
  evidenceRecent: "#16A34A",
  cautionUncertain: "#F59E0B",
  restrictedObstructed: "#DC2626",
  unknownInsufficient: "#94A3B8",
  waterlogging: "#0284C7",
  selectedRoad: "#2563EB",
  alternativeRoute: "#7C3AED",
  selectedRoute: "#059669",

  // Road hierarchy
  mainRoad: "#1E293B",
  mainRoadDark: "#E2E8F0",
  secondaryRoad: "#475569",
  secondaryRoadDark: "#94A3B8",
  residentialLane: "#64748B",
  agriculturalRoad: "#78716C",
  roadCasingLight: "#FFFFFF",
  roadCasingDark: "#020617",

  // Markers
  origin: "#16A34A",
  destination: "#DC2626",
  handover: "#EA580C",
  entrance: "#0EA5E9",
  residential: "#475569",
} as const;

export const FACILITY_COLORS: Record<string, string> = {
  health_centre: "#16A34A",
  school: "#2563EB",
  government_office: "#1E3A8A",
  market: "#EA580C",
  water_supply: "#0891B2",
  emergency_assembly: "#DC2626",
  community_centre: "#7C3AED",
  child_care: "#9333EA",
};
