/**
 * Canonical Enumerations & Bidirectional Adapters aligned with
 * `origin/feature/backend` (`e71c479`) — `contracts/integration/ENUMS.md`.
 *
 * IMPORTANT: All 7 status dimensions remain strictly separate.
 */

import type { UserRole as FrontendUserRole } from "@/lib/types";
import type { RoadCondition as FrontendRoadCondition } from "@/lib/demo-roads";
import type { VehicleKey as FrontendVehicleKey } from "@/lib/demo-routing";
import type { ReportStatus as FrontendReportStatus } from "@/lib/mock-reports";
import type { VerificationStatus as FrontendVerificationStatus } from "@/lib/mock-verification";

// ── Canonical Backend Enums ──────────────────────────────────────────────────

export type CanonicalUserRole =
  | "citizen"
  | "emergency_responder"
  | "administrator";

export type CanonicalVehicleCategory =
  | "ambulance"
  | "car"
  | "two_wheeler"
  | "fire_truck";

export type CanonicalRoadCondition =
  | "normal"
  | "potholes"
  | "damaged"
  | "muddy"
  | "waterlogging"
  | "obstruction"
  | "unknown";

export type CanonicalRoadSurface =
  | "paved"
  | "concrete"
  | "gravel"
  | "dirt"
  | "mixed"
  | "unknown";

export type CanonicalDataProvenance =
  | "observed"
  | "simulated"
  | "ai_inferred"
  | "verified"
  | "synthetic"
  | "unknown";

export type CanonicalVerificationStatus =
  | "unverified"
  | "pending_review"
  | "community_reported"
  | "simulated_verified"
  | "confirmed"
  | "disputed"
  | "rejected";

export type CanonicalFreshnessStatus = "fresh" | "aging" | "stale" | "unknown";

export type CanonicalVehicleSuitability =
  | "passable"
  | "caution"
  | "impassable"
  | "unknown";

export type CanonicalWorkflowStatus =
  | "submitted"
  | "ai_analyzing"
  | "pending_verification"
  | "verified"
  | "rejected"
  | "disputed";

export type CanonicalAiAnalysisStatus =
  | "not_requested"
  | "pending"
  | "completed"
  | "failed"
  | "unavailable";

export type CanonicalScenarioType =
  | "normal"
  | "heavy_rain"
  | "waterlogging"
  | "custom_closure";

// ── 1. User Role Mappers ─────────────────────────────────────────────────────

export function toCanonicalRole(role: FrontendUserRole): CanonicalUserRole {
  if (role === "emergency") return "emergency_responder";
  if (role === "admin") return "administrator";
  return "citizen";
}

export function fromCanonicalRole(role: CanonicalUserRole): FrontendUserRole {
  if (role === "emergency_responder") return "emergency";
  if (role === "administrator") return "admin";
  return "citizen";
}

// ── 2. Vehicle Category Mappers ──────────────────────────────────────────────

export type VehicleMappingResult =
  | { resolved: true; value: CanonicalVehicleCategory }
  | { resolved: false; frontendValue: FrontendVehicleKey; reason: string };

/**
 * Intentionally does NOT map frontend `"truck"` ("Heavy / Relief Vehicle")
 * to canonical `"fire_truck"`. Pending Member 2 / Member 4 clarification.
 */
export function toCanonicalVehicle(
  vehicle: FrontendVehicleKey,
): VehicleMappingResult {
  if (vehicle === "two-wheeler") return { resolved: true, value: "two_wheeler" };
  if (vehicle === "car") return { resolved: true, value: "car" };
  if (vehicle === "ambulance") return { resolved: true, value: "ambulance" };
  return {
    resolved: false,
    frontendValue: vehicle,
    reason:
      'Frontend "truck" (Heavy / Relief Vehicle) has no canonical backend enum. Do not silently map to "fire_truck" pending Member 2 and Member 4 confirmation.',
  };
}

export function fromCanonicalVehicle(
  vehicle: CanonicalVehicleCategory,
): FrontendVehicleKey | null {
  if (vehicle === "two_wheeler") return "two-wheeler";
  if (vehicle === "car") return "car";
  if (vehicle === "ambulance") return "ambulance";
  // "fire_truck" intentionally remains unresolved until UI decision is made
  return null;
}

// ── 3. Road Condition Mappers ────────────────────────────────────────────────

export function fromCanonicalRoadCondition(
  condition: CanonicalRoadCondition,
): FrontendRoadCondition {
  if (condition === "normal") return "good";
  if (condition === "potholes" || condition === "muddy") return "warning";
  if (
    condition === "damaged" ||
    condition === "waterlogging" ||
    condition === "obstruction"
  ) {
    return "critical";
  }
  return "unknown";
}

export function toCanonicalRoadCondition(
  condition: FrontendRoadCondition,
): CanonicalRoadCondition {
  if (condition === "good") return "normal";
  if (condition === "warning") return "potholes";
  if (condition === "critical") return "damaged";
  return "unknown";
}

// ── 4. Road Surface Mapper ───────────────────────────────────────────────────

export function toCanonicalRoadSurface(
  rawSurface: string | null | undefined,
): CanonicalRoadSurface {
  if (!rawSurface) return "unknown";
  const s = rawSurface.toLowerCase();
  if (s.includes("concrete")) return "concrete";
  if (s.includes("asphalt") || s.includes("paved")) return "paved";
  if (s.includes("gravel") || s.includes("macadam")) return "gravel";
  if (s.includes("earthen") || s.includes("earth") || s.includes("dirt") || s.includes("mud")) {
    return "dirt";
  }
  if (s.includes("mixed") || s.includes("brick")) return "mixed";
  return "unknown";
}

export function fromCanonicalRoadSurface(surface: CanonicalRoadSurface): string {
  switch (surface) {
    case "paved":
      return "Paved Asphalt";
    case "concrete":
      return "Concrete (CC)";
    case "gravel":
      return "Gravel";
    case "dirt":
      return "Unpaved / Dirt";
    case "mixed":
      return "Mixed Surface";
    case "unknown":
    default:
      return "Unknown Surface";
  }
}

// ── 5. Verification & Workflow Status Mappers ────────────────────────────────

export function fromCanonicalVerificationStatus(
  status: CanonicalVerificationStatus,
): FrontendVerificationStatus {
  if (status === "confirmed" || status === "simulated_verified") return "approved";
  if (status === "rejected") return "rejected";
  if (status === "disputed") return "needs_info";
  return "pending";
}

export function toCanonicalVerificationDecision(
  status: Exclude<FrontendVerificationStatus, "pending">,
): "confirmed" | "rejected" | "disputed" {
  if (status === "approved") return "confirmed";
  if (status === "rejected") return "rejected";
  return "disputed";
}

export function fromCanonicalWorkflowStatus(
  status: CanonicalWorkflowStatus,
): FrontendReportStatus {
  if (status === "verified") return "verified";
  if (status === "rejected") return "rejected";
  return "pending";
}

export function toCanonicalWorkflowStatus(
  status: FrontendReportStatus,
): CanonicalWorkflowStatus {
  if (status === "verified") return "verified";
  if (status === "rejected") return "rejected";
  return "pending_verification";
}
