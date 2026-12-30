import type { FoundationModuleSummary } from "@/lib/types";

/**
 * Mock data strictly for Phase 0 foundation verification.
 * Will be replaced by shared backend contracts from Member 2 in later phases.
 */
export const MOCK_PILOT_VILLAGE = {
  id: "pilot-demo-01",
  name: "Rampur Pilot Cluster",
  district: "Sample District",
  lastUpdated: "2026-12-30T11:30:00Z",
  isMock: true,
};

export const FOUNDATION_MODULES: FoundationModuleSummary[] = [
  {
    id: "citizen",
    name: "Citizen Reporting",
    directory: "components/citizen/",
    role: "citizen",
    status: "scaffolded",
    description: "Forms and cards for road condition photos, landmarks, and voice observations.",
  },
  {
    id: "emergency",
    name: "Emergency Access",
    directory: "components/emergency/",
    role: "emergency",
    status: "scaffolded",
    description: "Vehicle-specific passability panels, warnings, and alternative route comparisons.",
  },
  {
    id: "admin",
    name: "Panchayat Admin",
    directory: "components/admin/",
    role: "admin",
    status: "scaffolded",
    description: "Verification queues, evidence freshness controls, and maintenance prioritization.",
  },
  {
    id: "reports",
    name: "Reports Module",
    directory: "components/reports/",
    role: "citizen",
    status: "scaffolded",
    description: "Shared report cards, timeline items, and verification badges.",
  },
  {
    id: "analytics",
    name: "Analytics Module",
    directory: "components/analytics/",
    role: "admin",
    status: "scaffolded",
    description: "KPI summaries, connectivity insights, and bottleneck indicators.",
  },
  {
    id: "maps-gis",
    name: "Maps & GIS",
    directory: "components/maps/ · gis/",
    role: "emergency",
    status: "external",
    description: "Owned exclusively by Member 4. Intentionally untouched in this foundation.",
  },
];
