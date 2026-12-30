import {
  DEMO_VILLAGES,
  ROAD_CONDITION_META,
  summarizeRoads,
  type RoadCondition,
  type RoadSegment,
} from "@/lib/demo-roads";
import {
  INITIAL_MOCK_REPORTS,
  REPORT_CATEGORY_META,
  REPORT_SEVERITY_META,
  REPORT_STATUS_META,
  type CitizenReport,
  type ReportCategory,
  type ReportSeverity,
  type ReportStatus,
} from "@/lib/mock-reports";

export type DateRangeFilter = "all" | "3d" | "7d";

// Deterministic anchor matching the latest mock report timestamp (2026-12-30)
const ANCHOR_DATE_MS = new Date("2026-12-30T23:59:59Z").getTime();

export interface RoadWithVillage extends RoadSegment {
  villageId: string;
  villageName: string;
}

export function getFilteredRoads(villageId: string): RoadWithVillage[] {
  const villages =
    villageId === "all"
      ? DEMO_VILLAGES
      : DEMO_VILLAGES.filter((v) => v.id === villageId);

  return villages.flatMap((v) =>
    v.roads.map((road) => ({
      ...road,
      villageId: v.id,
      villageName: v.name,
    })),
  );
}

export function getFilteredReports(
  villageId: string,
  dateRange: DateRangeFilter,
  category: ReportCategory | "all",
): CitizenReport[] {
  return INITIAL_MOCK_REPORTS.filter((report) => {
    if (villageId !== "all" && report.villageId !== villageId) return false;
    if (category !== "all" && report.category !== category) return false;
    if (dateRange !== "all") {
      const days = dateRange === "3d" ? 3 : 7;
      const cutoffMs = ANCHOR_DATE_MS - days * 24 * 60 * 60 * 1000;
      if (new Date(report.submittedAt).getTime() < cutoffMs) return false;
    }
    return true;
  });
}

export function buildConditionDistribution(roads: RoadWithVillage[]) {
  const counts = summarizeRoads(roads);
  const total = counts.total;
  const order: RoadCondition[] = ["good", "warning", "critical", "unknown"];

  return order.map((key) => {
    const value = counts[key];
    return {
      key,
      name: ROAD_CONDITION_META[key].shortLabel,
      value,
      color: ROAD_CONDITION_META[key].color,
      pct: total > 0 ? Math.round((value / total) * 100) : 0,
    };
  });
}

export function buildVillageComparison(reports: CitizenReport[]) {
  return DEMO_VILLAGES.map((village) => {
    const counts = summarizeRoads(village.roads);
    const total = counts.total || 1;
    const villageReports = reports.filter((r) => r.villageId === village.id);

    return {
      id: village.id,
      name: village.name.replace(" Cluster", ""),
      fullName: village.name,
      totalRoads: counts.total,
      good: counts.good,
      warning: counts.warning,
      critical: counts.critical,
      unknown: counts.unknown,
      goodPct: Math.round((counts.good / total) * 100),
      warningPct: Math.round((counts.warning / total) * 100),
      criticalPct: Math.round((counts.critical / total) * 100),
      unknownPct: Math.round((counts.unknown / total) * 100),
      reportVolume: villageReports.length,
    };
  });
}

export function buildReportTrendSeries(reports: CitizenReport[]) {
  const dayBuckets = new Map<string, number>();

  for (const report of reports) {
    const d = new Date(report.submittedAt);
    const isoDay = d.toISOString().slice(0, 10);
    dayBuckets.set(isoDay, (dayBuckets.get(isoDay) ?? 0) + 1);
  }

  return Array.from(dayBuckets.entries())
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([isoDay, count]) => ({
      date: new Date(`${isoDay}T00:00:00Z`).toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
        timeZone: "UTC",
      }),
      reports: count,
    }));
}

export function buildCategoryBreakdown(reports: CitizenReport[]) {
  const counts = new Map<ReportCategory, number>();
  for (const key of Object.keys(REPORT_CATEGORY_META) as ReportCategory[]) {
    counts.set(key, 0);
  }
  for (const report of reports) {
    counts.set(report.category, (counts.get(report.category) ?? 0) + 1);
  }

  return Array.from(counts.entries())
    .map(([key, count]) => ({
      key,
      name: REPORT_CATEGORY_META[key].label,
      count,
    }))
    .filter((item) => item.count > 0)
    .sort((a, b) => b.count - a.count);
}

export function buildSeverityBreakdown(reports: CitizenReport[]) {
  const order: { key: ReportSeverity; color: string }[] = [
    { key: "low", color: "#94a3b8" },
    { key: "medium", color: "#3b82f6" },
    { key: "high", color: "#e9a23b" },
    { key: "critical", color: "#ef4444" },
  ];

  return order.map(({ key, color }) => ({
    key,
    name: REPORT_SEVERITY_META[key].label,
    count: reports.filter((r) => r.severity === key).length,
    color,
  }));
}

export function buildVerificationOutcome(reports: CitizenReport[]) {
  const order: { key: ReportStatus; color: string }[] = [
    { key: "verified", color: "#10b981" },
    { key: "pending", color: "#e9a23b" },
    { key: "rejected", color: "#ef4444" },
  ];
  const total = reports.length;

  return order.map(({ key, color }) => {
    const value = reports.filter((r) => r.status === key).length;
    return {
      key,
      name: REPORT_STATUS_META[key].label,
      value,
      color,
      pct: total > 0 ? Math.round((value / total) * 100) : 0,
    };
  });
}
