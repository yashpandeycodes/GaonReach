"use client";

import { useMemo, useState } from "react";
import {
  CheckCircle2,
  Clock,
  FilePlus2,
  FileText,
  ListFilter,
  Search,
  UserCheck,
  XCircle,
} from "lucide-react";
import {
  INITIAL_MOCK_REPORTS,
  REPORT_CATEGORY_META,
  REPORT_SEVERITY_META,
  summarizeReports,
  type CitizenReport,
  type ReportCategory,
  type ReportStatus,
} from "@/lib/mock-reports";
import { useNotifications } from "@/hooks/use-notifications";
import {
  isMockMode,
  normalizeApiError,
  submitReport,
  uploadReportMedia,
} from "@/services";
import { formatTimestamp, cn } from "@/lib/utils";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import {
  ReportCategoryTag,
  ReportDetailPanel,
  ReportSeverityBadge,
  ReportStatusBadge,
} from "@/components/reports";
import { SubmitReportForm } from "@/components/citizen/submit-report-form";

type WorkspaceTab = "all" | "mine" | "submit";
type SortOption = "newest" | "oldest" | "severity";

const CATEGORIES = Object.keys(REPORT_CATEGORY_META) as ReportCategory[];

export function CitizenReportsWorkspace() {
  const { notify } = useNotifications();

  const [reports, setReports] = useState<CitizenReport[]>(INITIAL_MOCK_REPORTS);
  const [activeTab, setActiveTab] = useState<WorkspaceTab>("all");
  const [selectedReportId, setSelectedReportId] = useState<string | null>(
    INITIAL_MOCK_REPORTS[0]?.id ?? null,
  );

  // Filters & sorting
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<ReportStatus | "all">("all");
  const [categoryFilter, setCategoryFilter] = useState<ReportCategory | "all">("all");
  const [sortBy, setSortBy] = useState<SortOption>("newest");

  const summary = useMemo(() => summarizeReports(reports), [reports]);
  const myCount = useMemo(() => reports.filter((r) => r.isMine).length, [reports]);

  const visibleReports = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();

    const filtered = reports.filter((report) => {
      if (activeTab === "mine" && !report.isMine) return false;
      if (statusFilter !== "all" && report.status !== statusFilter) return false;
      if (categoryFilter !== "all" && report.category !== categoryFilter) return false;
      if (q) {
        const haystack = [
          report.id,
          report.roadName,
          report.roadCode,
          report.villageName,
          report.landmark,
          report.description,
        ]
          .join(" ")
          .toLowerCase();
        if (!haystack.includes(q)) return false;
      }
      return true;
    });

    return [...filtered].sort((a, b) => {
      if (sortBy === "oldest") {
        return new Date(a.submittedAt).getTime() - new Date(b.submittedAt).getTime();
      }
      if (sortBy === "severity") {
        return (
          REPORT_SEVERITY_META[b.severity].rank - REPORT_SEVERITY_META[a.severity].rank
        );
      }
      return new Date(b.submittedAt).getTime() - new Date(a.submittedAt).getTime();
    });
  }, [reports, activeTab, statusFilter, categoryFilter, searchQuery, sortBy]);

  const selectedReport = useMemo(
    () => visibleReports.find((r) => r.id === selectedReportId) ?? visibleReports[0] ?? null,
    [visibleReports, selectedReportId],
  );

  const handleResetFilters = () => {
    setSearchQuery("");
    setStatusFilter("all");
    setCategoryFilter("all");
    setSortBy("newest");
  };

  const handleSubmitReport = async (newReport: CitizenReport, files: File[] = []) => {
    try {
      let photoMediaId: string | null = null;
      if (!isMockMode() && files.length > 0) {
        const uploaded = await uploadReportMedia(
          files[0],
          "photo",
          newReport.villageId,
        );
        photoMediaId = uploaded.media_id;
      }

      await submitReport({
        village_id: newReport.villageId,
        segment_id: newReport.roadCode,
        location: newReport.coordinates
          ? {
              type: "Point",
              coordinates: [newReport.coordinates.lng, newReport.coordinates.lat],
            }
          : null,
        issue_category: newReport.category,
        description: newReport.description,
        landmark_text: newReport.landmark || null,
        observed_at: newReport.submittedAt,
        photo_media_id: photoMediaId,
        voice_media_id: null,
      });
    } catch (err) {
      const normalized = normalizeApiError(err);
      notify({
        title: "Report submission failed",
        message: normalized.message,
        variant: "error",
      });
      return;
    }

    setReports((prev) => [newReport, ...prev]);
    setSelectedReportId(newReport.id);
    notify({
      title: `Report ${newReport.id} saved locally`,
      message: isMockMode()
        ? "Added to your demo session (no backend API called)."
        : "Uploaded media and submitted report to backend API.",
      variant: "success",
    });
  };

  const handleViewSubmitted = (reportId: string) => {
    handleResetFilters();
    setSelectedReportId(reportId);
    setActiveTab("mine");
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Village Mapper · Citizen Module"
        title="Citizen Reports"
        description="Submit road-condition observations, review community reports, and track verification status (mock local workflow)."
        actions={
          <>
            <Badge variant="warning" className="h-8 rounded-md px-2.5 text-xs font-medium">
              Mock Mode · Local State
            </Badge>
            <Button
              variant="emerald"
              size="sm"
              className="h-8 rounded-md px-3"
              onClick={() => setActiveTab("submit")}
            >
              <FilePlus2 className="h-3.5 w-3.5" />
              Submit Report
            </Button>
          </>
        }
      />

      {/* KPI summary cards */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[
          {
            label: "Total Submitted",
            value: summary.total,
            icon: FileText,
            tone: "text-[var(--gr-navy-900)]",
            iconBg: "bg-[var(--gr-surface-muted)] text-[var(--gr-navy-800)]",
          },
          {
            label: "Pending Review",
            value: summary.pending,
            icon: Clock,
            tone: "text-amber-700",
            iconBg: "bg-[var(--gr-warning-bg)] text-[var(--gr-warning-fg)]",
          },
          {
            label: "Verified",
            value: summary.verified,
            icon: CheckCircle2,
            tone: "text-[var(--gr-emerald-600)]",
            iconBg: "bg-[var(--gr-emerald-50)] text-[var(--gr-emerald-600)]",
          },
          {
            label: "Rejected",
            value: summary.rejected,
            icon: XCircle,
            tone: "text-[var(--gr-danger-fg)]",
            iconBg: "bg-[var(--gr-danger-bg)] text-[var(--gr-danger-fg)]",
          },
        ].map((stat) => {
          const Icon = stat.icon;
          return (
            <Card
              key={stat.label}
              className="border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]"
            >
              <CardContent className="flex items-center justify-between p-4">
                <div>
                  <p className="text-xs font-medium text-[var(--gr-text-muted)]">
                    {stat.label}
                  </p>
                  <p className={cn("mt-1 font-display text-2xl font-bold tabular-nums", stat.tone)}>
                    {stat.value}
                  </p>
                </div>
                <span className={cn("flex h-9 w-9 items-center justify-center rounded-lg", stat.iconBg)}>
                  <Icon className="h-4.5 w-4.5" />
                </span>
              </CardContent>
            </Card>
          );
        })}
      </div>

      {/* Section tabs */}
      <div
        role="tablist"
        aria-label="Citizen report views"
        className="flex w-full flex-col gap-1 rounded-xl border border-[var(--gr-border)] bg-[var(--gr-surface-muted)] p-1 sm:inline-flex sm:w-auto sm:flex-row sm:items-center"
      >
        {[
          { id: "all" as const, label: `Recent Reports (${reports.length})`, icon: ListFilter },
          { id: "mine" as const, label: `My Reports (${myCount})`, icon: UserCheck },
          { id: "submit" as const, label: "Submit Report", icon: FilePlus2 },
        ].map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              role="tab"
              type="button"
              aria-selected={active}
              onClick={() => setActiveTab(tab.id)}
              className={cn(
                "inline-flex flex-1 items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors cursor-pointer sm:flex-none",
                active
                  ? "bg-[var(--gr-surface)] text-[var(--gr-forest-800)] shadow-[var(--gr-shadow-xs)] ring-1 ring-inset ring-[var(--gr-border)]"
                  : "text-[var(--gr-text-muted)] hover:text-[var(--gr-navy-900)]",
              )}
            >
              <Icon className="h-3.5 w-3.5 shrink-0" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Tab content */}
      {activeTab === "submit" ? (
        <SubmitReportForm
          onSubmitReport={handleSubmitReport}
          onViewReport={handleViewSubmitted}
        />
      ) : (
        <div className="space-y-4">
          {/* Search / filter / sort toolbar */}
          <div className="grid gap-3 rounded-xl border border-[var(--gr-border)] bg-[var(--gr-surface)] p-3.5 shadow-[var(--gr-shadow-xs)] md:grid-cols-12">
            <label className="relative md:col-span-5">
              <span className="sr-only">Search reports</span>
              <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-[var(--gr-text-muted)]" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search by ID, road, village, or landmark..."
                className="h-9 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white pr-3 pl-9 text-xs text-[var(--gr-navy-900)] placeholder:text-[var(--gr-text-muted)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gr-focus-ring)]/70"
              />
            </label>

            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as ReportStatus | "all")}
              className="h-9 rounded-lg border border-[var(--gr-border-strong)] bg-white px-3 text-xs font-medium text-[var(--gr-navy-900)] md:col-span-2"
            >
              <option value="all">All Statuses</option>
              <option value="pending">Pending</option>
              <option value="verified">Verified</option>
              <option value="rejected">Rejected</option>
            </select>

            <select
              aria-label="Filter by category"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value as ReportCategory | "all")}
              className="h-9 rounded-lg border border-[var(--gr-border-strong)] bg-white px-3 text-xs font-medium text-[var(--gr-navy-900)] md:col-span-3"
            >
              <option value="all">All Categories</option>
              {CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {REPORT_CATEGORY_META[cat].label}
                </option>
              ))}
            </select>

            <select
              aria-label="Sort reports"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as SortOption)}
              className="h-9 rounded-lg border border-[var(--gr-border-strong)] bg-white px-3 text-xs font-medium text-[var(--gr-navy-900)] md:col-span-2"
            >
              <option value="newest">Newest First</option>
              <option value="oldest">Oldest First</option>
              <option value="severity">Highest Severity</option>
            </select>
          </div>

          {/* List + Details master-detail layout */}
          <div className="flex flex-col gap-4 lg:flex-row lg:items-start">
            <div className="min-w-0 flex-1 space-y-2.5">
              {visibleReports.length === 0 ? (
                <EmptyState
                  title={
                    activeTab === "mine"
                      ? "No submitted reports match"
                      : "No reports found"
                  }
                  description="Try adjusting your search or filters, or submit a new demo road report."
                  actionLabel="Reset filters"
                  onAction={handleResetFilters}
                />
              ) : (
                visibleReports.map((report) => {
                  const active = selectedReport?.id === report.id;
                  return (
                    <button
                      key={report.id}
                      type="button"
                      onClick={() => setSelectedReportId(report.id)}
                      className={cn(
                        "w-full rounded-xl border p-4 text-left transition-all cursor-pointer",
                        active
                          ? "border-[var(--gr-emerald-500)]/60 bg-[var(--gr-emerald-50)]/45 shadow-[var(--gr-shadow-xs)]"
                          : "border-[var(--gr-border)] bg-[var(--gr-surface)] hover:border-[var(--gr-border-strong)] hover:bg-[var(--gr-surface-hover)]",
                      )}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="min-w-0 space-y-0.5">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-mono text-[11px] font-semibold text-[var(--gr-emerald-600)]">
                              {report.id}
                            </span>
                            {report.isMine ? (
                              <span className="rounded bg-[var(--gr-navy-900)]/8 px-1.5 py-0.5 text-[10px] font-semibold text-[var(--gr-navy-800)]">
                                Mine
                              </span>
                            ) : null}
                          </div>
                          <h3 className="font-display text-[15px] font-semibold text-[var(--gr-navy-900)]">
                            {report.roadName}
                          </h3>
                          <p className="text-xs text-[var(--gr-text-muted)]">
                            {report.villageName} · <span className="font-mono">{report.roadCode}</span>
                            {report.landmark ? ` · ${report.landmark}` : ""}
                          </p>
                        </div>
                        <ReportStatusBadge status={report.status} />
                      </div>

                      <p className="mt-2.5 line-clamp-2 text-xs leading-relaxed text-[var(--gr-text-secondary)]">
                        {report.description}
                      </p>

                      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--gr-border)]/65 pt-2.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <ReportCategoryTag category={report.category} />
                          <ReportSeverityBadge severity={report.severity} />
                        </div>
                        <span className="font-mono text-[11px] text-[var(--gr-text-muted)]">
                          {formatTimestamp(report.submittedAt)}
                        </span>
                      </div>
                    </button>
                  );
                })
              )}
            </div>

            <div className="w-full shrink-0 lg:sticky lg:top-[84px] lg:w-[380px] xl:w-[400px]">
              <ReportDetailPanel report={selectedReport} />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
