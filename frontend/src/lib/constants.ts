import type { NavigationItem, UserRole } from "@/lib/types";

export const APP_META = {
  name: "GaonReach",
  tagline: "Rural Last-Mile Reachability & Emergency Route Intelligence",
  philosophy: "A mapped road is not necessarily a reachable road.",
  version: "0.1.0-foundation",
} as const;

export const ROLE_LABELS: Record<UserRole, { label: string; shortLabel: string; description: string }> = {
  citizen: {
    label: "Citizen Reporter",
    shortLabel: "Citizen",
    description: "Submit road conditions, landmarks, photos, and voice observations.",
  },
  emergency: {
    label: "Emergency Responder",
    shortLabel: "Emergency",
    description: "Evaluate vehicle-aware routes, evidence freshness, and passability.",
  },
  admin: {
    label: "Panchayat Admin",
    shortLabel: "Admin",
    description: "Verify reports, inspect bottlenecks, and review connectivity analytics.",
  },
};

export const PRIMARY_NAVIGATION: NavigationItem[] = [
  {
    id: "overview",
    label: "Foundation",
    href: "/",
    icon: "home",
    description: "Architecture status & UI foundation",
  },
  {
    id: "citizen-reports",
    label: "Citizen Reports",
    href: "#citizen",
    icon: "file-warning",
    description: "Village Mapper submissions",
    badge: "Next",
    planned: true,
  },
  {
    id: "emergency-routing",
    label: "Emergency Access",
    href: "#emergency",
    icon: "route",
    description: "Vehicle-aware route intelligence",
    badge: "Next",
    planned: true,
  },
  {
    id: "monsoon-sim",
    label: "Monsoon Simulator",
    href: "#monsoon",
    icon: "cloud-rain",
    description: "Heavy-rainfall reachability scenarios",
    badge: "Phase 6",
    planned: true,
  },
  {
    id: "admin-verify",
    label: "Verification",
    href: "#admin",
    icon: "shield-check",
    description: "Panchayat review queue",
    badge: "Next",
    planned: true,
  },
  {
    id: "analytics",
    label: "Analytics",
    href: "#analytics",
    icon: "bar-chart",
    description: "Bottlenecks & coverage metrics",
    badge: "Next",
    planned: true,
  },
];

export const VEHICLE_CATEGORIES = [
  { id: "two-wheeler", label: "Two-Wheeler" },
  { id: "car", label: "Light Car / Jeep" },
  { id: "ambulance", label: "Ambulance" },
  { id: "truck", label: "Heavy / Relief Vehicle" },
] as const;
