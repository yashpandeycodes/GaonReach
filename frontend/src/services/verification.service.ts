import {
  toCanonicalVerificationDecision,
  type CanonicalVerificationStatus,
} from "@/lib/contracts/enums";
import type {
  ApiSuccessEnvelope,
  CanonicalReportVerifyResponse,
} from "@/lib/contracts/types";
import type { VerificationStatus } from "@/lib/mock-verification";
import { apiClient, isMockMode, unwrapEnvelope } from "@/services/api-client";

export async function verifyReport(
  reportId: string,
  decision: Exclude<VerificationStatus, "pending">,
  reviewerNotes?: string,
): Promise<CanonicalReportVerifyResponse> {
  const canonicalDecision = toCanonicalVerificationDecision(decision);

  if (isMockMode()) {
    const newStatus: CanonicalVerificationStatus = canonicalDecision;
    return {
      verification_id: `mock-ver-${Date.now()}`,
      report_id: reportId,
      reviewer_id: "mock-admin",
      decision: canonicalDecision,
      previous_verification_status: "community_reported",
      new_verification_status: newStatus,
      new_workflow_status:
        canonicalDecision === "confirmed"
          ? "verified"
          : canonicalDecision === "rejected"
            ? "rejected"
            : "disputed",
      is_closed_confirmed: canonicalDecision === "confirmed",
      reviewer_notes: reviewerNotes ?? "",
      evidence_observation_ids: [],
      provenance: "verified",
      verified_at: new Date().toISOString(),
    };
  }

  const resp = await apiClient.post<
    ApiSuccessEnvelope<CanonicalReportVerifyResponse>
  >(`/reports/${encodeURIComponent(reportId)}/verify`, {
    decision: canonicalDecision,
    reviewer_notes: reviewerNotes,
  });
  return unwrapEnvelope(resp);
}
