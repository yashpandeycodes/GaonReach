import { INITIAL_MOCK_REPORTS, type CitizenReport } from "@/lib/mock-reports";
import type {
  ApiSuccessEnvelope,
  CanonicalMediaUploadResponse,
  CanonicalPaginationMeta,
  CanonicalReportListData,
  CanonicalReportSubmitRequest,
  CanonicalReportSummary,
} from "@/lib/contracts/types";
import { apiClient, isMockMode, unwrapEnvelope } from "@/services/api-client";

export interface ListReportsResult {
  items: CitizenReport[] | CanonicalReportSummary[];
  pagination: CanonicalPaginationMeta;
}

export async function listReports(): Promise<ListReportsResult> {
  if (isMockMode()) {
    return {
      items: INITIAL_MOCK_REPORTS,
      pagination: {
        page: 1,
        page_size: INITIAL_MOCK_REPORTS.length,
        total_items: INITIAL_MOCK_REPORTS.length,
        total_pages: 1,
      },
    };
  }
  const resp = await apiClient.get<ApiSuccessEnvelope<CanonicalReportListData>>(
    "/reports",
  );
  return unwrapEnvelope(resp);
}

export async function getReportById(
  reportId: string,
): Promise<CitizenReport | CanonicalReportSummary | null> {
  if (isMockMode()) {
    return INITIAL_MOCK_REPORTS.find((r) => r.id === reportId) ?? null;
  }
  const resp = await apiClient.get<ApiSuccessEnvelope<CanonicalReportSummary>>(
    `/reports/${encodeURIComponent(reportId)}`,
  );
  return unwrapEnvelope(resp);
}

/**
 * Step 1 of canonical report submission: multipart upload to POST /api/v1/reports/media.
 * Canonical `media_type` values per `media.schema.json`: `"image" | "voice"`.
 */
export async function uploadReportMedia(
  file: File,
  mediaType: "image" | "voice",
  villageId: string,
): Promise<CanonicalMediaUploadResponse> {
  if (isMockMode()) {
    return {
      media_id: `mock-media-${Date.now()}`,
      media_type: mediaType,
      signed_preview_url: URL.createObjectURL(file),
      expires_at: new Date(Date.now() + 30 * 60 * 1000).toISOString(),
    };
  }

  const formData = new FormData();
  formData.append("file", file);
  formData.append("media_type", mediaType);
  formData.append("village_id", villageId);

  const resp = await apiClient.post<
    ApiSuccessEnvelope<CanonicalMediaUploadResponse>
  >("/reports/media", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return unwrapEnvelope(resp);
}

/**
 * Step 2 of canonical report submission: JSON metadata to POST /api/v1/reports.
 */
export async function submitReport(
  payload: CanonicalReportSubmitRequest,
): Promise<CanonicalReportSummary> {
  if (isMockMode()) {
    return {
      report_id: `mock-${Date.now()}`,
      village_id: payload.village_id,
      segment_id: payload.segment_id,
      issue_category: payload.issue_category,
      description: payload.description,
      workflow_status: "pending_verification",
      verification_status: "community_reported",
      observed_at: payload.observed_at,
    };
  }

  const resp = await apiClient.post<ApiSuccessEnvelope<CanonicalReportSummary>>(
    "/reports",
    payload,
  );
  return unwrapEnvelope(resp);
}
