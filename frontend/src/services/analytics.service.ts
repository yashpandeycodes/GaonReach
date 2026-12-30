import { getFilteredReports, getFilteredRoads } from "@/lib/analytics-helpers";
import { summarizeRoads } from "@/lib/demo-roads";
import { summarizeReports } from "@/lib/mock-reports";
import type {
  ApiSuccessEnvelope,
  CanonicalVillageAnalyticsResponse,
} from "@/lib/contracts/types";
import { apiClient, isMockMode, unwrapEnvelope } from "@/services/api-client";

export async function getVillageAnalytics(
  villageId: string,
): Promise<CanonicalVillageAnalyticsResponse> {
  if (isMockMode()) {
    const roads = getFilteredRoads(villageId);
    const reports = getFilteredReports(villageId, "all", "all");
    const roadSum = summarizeRoads(roads);
    const repSum = summarizeReports(reports);

    return {
      village_id: villageId,
      is_synthetic: true,
      metric_sources: {
        road_condition_distribution: "mock_demo_dataset",
        report_counts: "mock_demo_dataset",
      },
      total_road_segments: roadSum.total,
      total_road_length_m: Math.round(
        roads.reduce((acc, r) => acc + r.lengthKm * 1000, 0),
      ),
      road_condition_distribution: {
        normal: roadSum.good,
        potholes: roadSum.warning,
        damaged: roadSum.critical,
        unknown: roadSum.unknown,
      },
      report_counts: {
        total: repSum.total,
        pending: repSum.pending,
        verified: repSum.verified,
        rejected: repSum.rejected,
        disputed: 0,
      },
      evidence_freshness_distribution: {
        fresh: 0,
        aging: 0,
        stale: 0,
        unknown: roadSum.total,
      },
      access_critical_segment_ids: roads
        .filter((r) => r.condition === "critical")
        .map((r) => r.code),
      essential_facility_accessibility: [],
      bottleneck_summary: {
        connected_component_count: 1,
        critical_segment_count: roadSum.critical,
        critical_node_count: 0,
      },
      generated_at: new Date().toISOString(),
    };
  }

  const resp = await apiClient.get<
    ApiSuccessEnvelope<CanonicalVillageAnalyticsResponse>
  >(`/villages/${encodeURIComponent(villageId)}/analytics`);
  return unwrapEnvelope(resp);
}

export async function getVillageBottlenecks(
  villageId: string,
): Promise<Record<string, unknown>> {
  if (isMockMode()) {
    const roads = getFilteredRoads(villageId).filter((r) => r.condition === "critical");
    return {
      village_id: villageId,
      is_synthetic: true,
      critical_segment_ids: roads.map((r) => r.code),
    };
  }

  const resp = await apiClient.get<ApiSuccessEnvelope<Record<string, unknown>>>(
    `/villages/${encodeURIComponent(villageId)}/bottlenecks`,
  );
  return unwrapEnvelope(resp);
}
