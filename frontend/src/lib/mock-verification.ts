import {
  INITIAL_MOCK_REPORTS,
  type CitizenReport,
  type ReportTimelineStep,
} from "@/lib/mock-reports";

export type VerificationStatus = "pending" | "approved" | "rejected" | "needs_info";

export interface VerificationRecord extends Omit<CitizenReport, "status"> {
  verificationStatus: VerificationStatus;
  reviewer?: string;
  reviewedAt?: string;
  remarks?: string;
  timeline: ReportTimelineStep[];
}

export interface ReviewHistoryEntry {
  id: string;
  reportId: string;
  roadName: string;
  villageName: string;
  decision: Exclude<VerificationStatus, "pending">;
  reviewer: string;
  decidedAt: string;
  remarks: string;
}

export const VERIFICATION_STATUS_META: Record<
  VerificationStatus,
  { label: string; shortLabel: string; badgeVariant: "warning" | "emerald" | "danger" | "info" }
> = {
  pending: {
    label: "Pending Verification",
    shortLabel: "Pending",
    badgeVariant: "warning",
  },
  approved: {
    label: "Approved",
    shortLabel: "Approved",
    badgeVariant: "emerald",
  },
  rejected: {
    label: "Rejected",
    shortLabel: "Rejected",
    badgeVariant: "danger",
  },
  needs_info: {
    label: "Needs Additional Info",
    shortLabel: "Needs Info",
    badgeVariant: "info",
  },
};

export const DEMO_REVIEWER_NAME = "Panchayat Officer (Demo)";

/**
 * Derives an isolated local verification dataset from INITIAL_MOCK_REPORTS
 * without mutating the Citizen Reports mock dataset.
 */
export function buildInitialVerificationState(): {
  records: VerificationRecord[];
  history: ReviewHistoryEntry[];
} {
  const records: VerificationRecord[] = INITIAL_MOCK_REPORTS.map((report) => {
    const verificationStatus: VerificationStatus =
      report.status === "verified"
        ? "approved"
        : report.status === "rejected"
          ? "rejected"
          : "pending";

    const isReviewed = verificationStatus !== "pending";

    return {
      ...report,
      verificationStatus,
      reviewer: isReviewed ? DEMO_REVIEWER_NAME : undefined,
      reviewedAt: isReviewed ? report.updatedAt : undefined,
      remarks: report.reviewNote,
      timeline: [...report.timeline],
    };
  });

  const history: ReviewHistoryEntry[] = records
    .filter((r) => r.verificationStatus !== "pending")
    .map((r) => ({
      id: `hist-${r.id}`,
      reportId: r.id,
      roadName: r.roadName,
      villageName: r.villageName,
      decision: r.verificationStatus as Exclude<VerificationStatus, "pending">,
      reviewer: r.reviewer ?? DEMO_REVIEWER_NAME,
      decidedAt: r.reviewedAt ?? r.updatedAt,
      remarks: r.remarks ?? "No remarks recorded (demo).",
    }))
    .sort((a, b) => new Date(b.decidedAt).getTime() - new Date(a.decidedAt).getTime());

  return { records, history };
}

export function summarizeVerification(records: VerificationRecord[]) {
  return records.reduce(
    (acc, rec) => {
      acc.total += 1;
      if (rec.verificationStatus === "pending") acc.pending += 1;
      else if (rec.verificationStatus === "approved") acc.approved += 1;
      else if (rec.verificationStatus === "rejected") acc.rejected += 1;
      else acc.needsInfo += 1;
      return acc;
    },
    { total: 0, pending: 0, approved: 0, rejected: 0, needsInfo: 0 },
  );
}
