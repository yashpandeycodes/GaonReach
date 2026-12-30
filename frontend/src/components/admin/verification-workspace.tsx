"use client";

import { useMemo, useState } from "react";
import {
  AlertCircle,
  Calendar,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  FileText,
  History,
  Image as ImageIcon,
  Info,
  MapPin,
  MessageSquareWarning,
  Navigation,
  Search,
  User,
  XCircle,
} from "lucide-react";
import { DEMO_VILLAGES } from "@/lib/demo-roads";
import {
  REPORT_CATEGORY_META,
  REPORT_SEVERITY_META,
  type ReportCategory,
  type ReportSeverity,
} from "@/lib/mock-reports";
import {
  DEMO_REVIEWER_NAME,
  VERIFICATION_STATUS_META,
  buildInitialVerificationState,
  summarizeVerification,
  type ReviewHistoryEntry,
  type VerificationRecord,
  type VerificationStatus,
} from "@/lib/mock-verification";
import { useNotifications } from "@/hooks/use-notifications";
import { normalizeApiError, verifyReport } from "@/services";
import { createClientId, formatTimestamp, cn } from "@/lib/utils";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { ReportCategoryTag, ReportSeverityBadge } from "@/components/reports";

type WorkspaceTab = "queue" | "history";
type SortOption = "newest" | "oldest" | "severity";
type PendingAction = Exclude<VerificationStatus, "pending"> | null;

const CATEGORIES = Object.keys(REPORT_CATEGORY_META) as ReportCategory[];
const SEVERITIES: ReportSeverity[] = ["low", "medium", "high", "critical"];

export function VerificationWorkspace() {
  const { notify } = useNotifications();
  const initialState = useMemo(() => buildInitialVerificationState(), []);

  const [records, setRecords] = useState<VerificationRecord[]>(initialState.records);
  const [history, setHistory] = useState<ReviewHistoryEntry[]>(initialState.history);
  const [activeTab, setActiveTab] = useState<WorkspaceTab>("queue");
  const [selectedId, setSelectedId] = useState<string | null>(
    initialState.records.find((r) => r.verificationStatus === "pending")?.id ??
      initialState.records[0]?.id ??
      null,
  );

  // Queue filters
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<VerificationStatus | "all">("all");
  const [severityFilter, setSeverityFilter] = useState<ReportSeverity | "all">("all");
  const [villageFilter, setVillageFilter] = useState<string>("all");
  const [categoryFilter, setCategoryFilter] = useState<ReportCategory | "all">("all");
  const [sortBy, setSortBy] = useState<SortOption>("newest");

  // History filter
  const [historyFilter, setHistoryFilter] = useState<
    "all" | "approved" | "rejected" | "needs_info"
  >("all");

  // Decision / confirmation state
  const [pendingAction, setPendingAction] = useState<PendingAction>(null);
  const [remarksInput, setRemarksInput] = useState("");
  const [actionError, setActionError] = useState<string | null>(null);

  const summary = useMemo(() => summarizeVerification(records), [records]);

  const visibleQueue = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();

    const filtered = records.filter((rec) => {
      if (statusFilter !== "all" && rec.verificationStatus !== statusFilter) return false;
      if (severityFilter !== "all" && rec.severity !== severityFilter) return false;
      if (villageFilter !== "all" && rec.villageId !== villageFilter) return false;
      if (categoryFilter !== "all" && rec.category !== categoryFilter) return false;
      if (q) {
        const haystack = [
          rec.id,
          rec.villageName,
          rec.roadName,
          rec.roadCode,
          REPORT_CATEGORY_META[rec.category].label,
          rec.description,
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
        return REPORT_SEVERITY_META[b.severity].rank - REPORT_SEVERITY_META[a.severity].rank;
      }
      return new Date(b.submittedAt).getTime() - new Date(a.submittedAt).getTime();
    });
  }, [records, searchQuery, statusFilter, severityFilter, villageFilter, categoryFilter, sortBy]);

  const selectedRecord = useMemo(
    () => visibleQueue.find((r) => r.id === selectedId) ?? visibleQueue[0] ?? null,
    [visibleQueue, selectedId],
  );

  const visibleHistory = useMemo(() => {
    if (historyFilter === "all") return history;
    return history.filter((h) => h.decision === historyFilter);
  }, [history, historyFilter]);

  const resetQueueFilters = () => {
    setSearchQuery("");
    setStatusFilter("all");
    setSeverityFilter("all");
    setVillageFilter("all");
    setCategoryFilter("all");
    setSortBy("newest");
  };

  const openActionPanel = (action: Exclude<VerificationStatus, "pending">) => {
    setPendingAction(action);
    setRemarksInput("");
    setActionError(null);
  };

  const cancelAction = () => {
    setPendingAction(null);
    setRemarksInput("");
    setActionError(null);
  };

  const confirmDecision = async () => {
    if (!selectedRecord || !pendingAction) return;

    const trimmed = remarksInput.trim();
    if (pendingAction === "rejected" && trimmed.length < 10) {
      setActionError("Please enter a rejection reason (at least 10 characters).");
      return;
    }
    if (pendingAction === "needs_info" && trimmed.length < 10) {
      setActionError("Please specify what additional information is required (at least 10 characters).");
      return;
    }

    const nowIso = new Date().toISOString();
    const finalRemarks =
      trimmed || "Approved after evidence review (local mock decision).";

    try {
      await verifyReport(selectedRecord.id, pendingAction, finalRemarks);
    } catch (err) {
      const normalized = normalizeApiError(err);
      setActionError(
        normalized.status === 401
          ? "Authentication required (401)."
          : normalized.status === 403
            ? "Administrator role required to verify reports (403)."
            : normalized.message,
      );
      return;
    }

    const stepState: "completed" | "rejected" | "current" =
      pendingAction === "approved"
        ? "completed"
        : pendingAction === "rejected"
          ? "rejected"
          : "current";

    const decisionLabel = VERIFICATION_STATUS_META[pendingAction].label;

    setRecords((prev) =>
      prev.map((rec) =>
        rec.id === selectedRecord.id
          ? {
              ...rec,
              verificationStatus: pendingAction,
              reviewer: DEMO_REVIEWER_NAME,
              reviewedAt: nowIso,
              updatedAt: nowIso,
              remarks: finalRemarks,
              timeline: [
                ...rec.timeline.filter((step) => step.state !== "upcoming"),
                {
                  id: createClientId("ver"),
                  label: decisionLabel,
                  timestamp: nowIso,
                  detail: finalRemarks,
                  state: stepState,
                },
              ],
            }
          : rec,
      ),
    );

    const entry: ReviewHistoryEntry = {
      id: createClientId("hist"),
      reportId: selectedRecord.id,
      roadName: selectedRecord.roadName,
      villageName: selectedRecord.villageName,
      decision: pendingAction,
      reviewer: DEMO_REVIEWER_NAME,
      decidedAt: nowIso,
      remarks: finalRemarks,
    };
    setHistory((prev) => [entry, ...prev]);

    notify({
      title: `${selectedRecord.id} marked ${decisionLabel}`,
      message: "Updated local verification state and review history.",
      variant:
        pendingAction === "approved"
          ? "success"
          : pendingAction === "rejected"
            ? "error"
            : "info",
    });

    cancelAction();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Panchayat Administration · Verification"
        title="Verification Workspace"
        description="Review citizen-submitted road reports, inspect evidence, and record verification decisions (local mock workflow)."
        actions={
          <Badge variant="warning" className="h-8 rounded-md px-2.5 text-xs font-medium">
            Mock Mode · Local Review State
          </Badge>
        }
      />

      {/* 5 Overview KPI Cards */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {[
          {
            label: "Total Reports",
            value: summary.total,
            icon: FileText,
            tone: "text-[var(--gr-navy-900)]",
            iconBg: "bg-[var(--gr-surface-muted)] text-[var(--gr-navy-800)]",
          },
          {
            label: "Pending",
            value: summary.pending,
            icon: Clock,
            tone: "text-amber-700",
            iconBg: "bg-[var(--gr-warning-bg)] text-[var(--gr-warning-fg)]",
          },
          {
            label: "Approved",
            value: summary.approved,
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
          {
            label: "Needs Info",
            value: summary.needsInfo,
            icon: MessageSquareWarning,
            tone: "text-[var(--gr-info-fg)]",
            iconBg: "bg-[var(--gr-info-bg)] text-[var(--gr-info-fg)]",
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
                  <p className="text-xs font-medium text-[var(--gr-text-muted)]">{stat.label}</p>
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

      {/* Tabs */}
      <div
        role="tablist"
        aria-label="Verification workspace views"
        className="flex w-full flex-col gap-1 rounded-xl border border-[var(--gr-border)] bg-[var(--gr-surface-muted)] p-1 sm:inline-flex sm:w-auto sm:flex-row sm:items-center"
      >
        {[
          { id: "queue" as const, label: `Verification Queue (${records.length})`, icon: ClipboardCheck },
          { id: "history" as const, label: `Review History (${history.length})`, icon: History },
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
                "inline-flex items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors cursor-pointer",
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

      {activeTab === "history" ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-[var(--gr-border)] bg-[var(--gr-surface)] p-3 shadow-[var(--gr-shadow-xs)]">
            {(["all", "approved", "rejected", "needs_info"] as const).map((filter) => {
              const active = historyFilter === filter;
              const label =
                filter === "all"
                  ? "All Reviewed"
                  : VERIFICATION_STATUS_META[filter].shortLabel;
              return (
                <button
                  key={filter}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setHistoryFilter(filter)}
                  className={cn(
                    "rounded-md px-3 py-1.5 text-xs font-semibold transition-colors cursor-pointer",
                    active
                      ? "bg-[var(--gr-forest-800)] text-white"
                      : "bg-[var(--gr-surface-muted)] text-[var(--gr-text-secondary)] hover:text-[var(--gr-navy-900)]",
                  )}
                >
                  {label}
                </button>
              );
            })}
          </div>

          {visibleHistory.length === 0 ? (
            <EmptyState
              title="No review history entries"
              description="No reports match the selected review decision filter."
              actionLabel="Show all reviewed"
              onAction={() => setHistoryFilter("all")}
            />
          ) : (
            <div className="overflow-hidden rounded-xl border border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]">
              <div className="max-h-[420px] overflow-auto">
                <table className="w-full min-w-[680px] text-left text-xs">
                  <thead className="sticky top-0 z-10 border-b border-[var(--gr-border)] bg-[var(--gr-bg)] text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
                    <tr>
                      <th className="px-4 py-3">Report</th>
                      <th className="px-4 py-3">Decision</th>
                      <th className="px-4 py-3">Reviewer</th>
                      <th className="px-4 py-3">Date</th>
                      <th className="px-4 py-3">Remarks</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--gr-border)]/70">
                    {visibleHistory.map((item) => {
                      const meta = VERIFICATION_STATUS_META[item.decision];
                      return (
                        <tr
                          key={item.id}
                          className="transition-colors hover:bg-[var(--gr-surface-hover)]"
                        >
                          <td className="px-4 py-3">
                            <button
                              type="button"
                              onClick={() => {
                                resetQueueFilters();
                                setSelectedId(item.reportId);
                                setActiveTab("queue");
                              }}
                              className="text-left cursor-pointer group"
                            >
                              <p className="font-mono font-semibold text-[var(--gr-emerald-600)] group-hover:underline">
                                {item.reportId}
                              </p>
                              <p className="text-[11px] text-[var(--gr-text-muted)]">
                                {item.roadName} · {item.villageName}
                              </p>
                            </button>
                          </td>
                          <td className="px-4 py-3">
                            <Badge variant={meta.badgeVariant}>{meta.shortLabel}</Badge>
                          </td>
                          <td className="px-4 py-3 font-medium text-[var(--gr-navy-900)]">
                            {item.reviewer}
                          </td>
                          <td className="px-4 py-3 font-mono text-[11px] text-[var(--gr-text-muted)]">
                            {formatTimestamp(item.decidedAt)}
                          </td>
                          <td className="max-w-xs px-4 py-3 text-[var(--gr-text-secondary)]">
                            {item.remarks}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-4">
          {/* Search & filters bar */}
          <div className="grid gap-2.5 rounded-xl border border-[var(--gr-border)] bg-[var(--gr-surface)] p-3.5 shadow-[var(--gr-shadow-xs)] sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-[minmax(200px,1.5fr)_repeat(5,minmax(125px,1fr))]">
            <label className="relative sm:col-span-2 lg:col-span-1">
              <span className="sr-only">Search verification queue</span>
              <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-[var(--gr-text-muted)]" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search ID, village, or category..."
                className="h-9 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white pr-3 pl-9 text-xs text-[var(--gr-navy-900)] placeholder:text-[var(--gr-text-muted)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gr-focus-ring)]/70"
              />
            </label>

            <select
              aria-label="Filter by verification status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as VerificationStatus | "all")}
              className="h-9 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white px-2.5 text-xs font-medium text-[var(--gr-navy-900)]"
            >
              <option value="all">All Statuses</option>
              <option value="pending">Pending</option>
              <option value="approved">Approved</option>
              <option value="rejected">Rejected</option>
              <option value="needs_info">Needs Info</option>
            </select>

            <select
              aria-label="Filter by severity"
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value as ReportSeverity | "all")}
              className="h-9 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white px-2.5 text-xs font-medium text-[var(--gr-navy-900)]"
            >
              <option value="all">All Severities</option>
              {SEVERITIES.map((sev) => (
                <option key={sev} value={sev}>
                  {REPORT_SEVERITY_META[sev].label}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by village"
              value={villageFilter}
              onChange={(e) => setVillageFilter(e.target.value)}
              className="h-9 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white px-2.5 text-xs font-medium text-[var(--gr-navy-900)]"
            >
              <option value="all">All Villages</option>
              {DEMO_VILLAGES.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.name}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by category"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value as ReportCategory | "all")}
              className="h-9 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white px-2.5 text-xs font-medium text-[var(--gr-navy-900)]"
            >
              <option value="all">All Categories</option>
              {CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {REPORT_CATEGORY_META[cat].label}
                </option>
              ))}
            </select>

            <select
              aria-label="Sort queue"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as SortOption)}
              className="h-9 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white px-2.5 text-xs font-medium text-[var(--gr-navy-900)]"
            >
              <option value="newest">Newest</option>
              <option value="oldest">Oldest</option>
              <option value="severity">Severity</option>
            </select>
          </div>

          {/* Queue master-detail */}
          <div className="flex flex-col gap-4 lg:flex-row lg:items-start">
            <div className="min-w-0 flex-1 space-y-2.5 lg:max-h-[620px] lg:overflow-y-auto lg:pr-1">
              {visibleQueue.length === 0 ? (
                <EmptyState
                  title="No reports match filters"
                  description="Adjust your search or filter selections to see queued reports."
                  actionLabel="Reset filters"
                  onAction={resetQueueFilters}
                />
              ) : (
                visibleQueue.map((rec) => {
                  const active = selectedRecord?.id === rec.id;
                  const meta = VERIFICATION_STATUS_META[rec.verificationStatus];
                  const isPending =
                    rec.verificationStatus === "pending" ||
                    rec.verificationStatus === "needs_info";

                  return (
                    <button
                      key={rec.id}
                      type="button"
                      onClick={() => {
                        setSelectedId(rec.id);
                        cancelAction();
                      }}
                      className={cn(
                        "w-full rounded-xl border p-4 text-left transition-all cursor-pointer",
                        active
                          ? "border-[var(--gr-emerald-500)]/60 bg-[var(--gr-emerald-50)]/45 shadow-[var(--gr-shadow-xs)]"
                          : isPending
                            ? "border-[var(--gr-border)] bg-[var(--gr-surface)] hover:border-[var(--gr-border-strong)] hover:bg-[var(--gr-surface-hover)]"
                            : "border-[var(--gr-border)]/80 bg-[var(--gr-bg)]/60 opacity-90 hover:bg-[var(--gr-surface)]",
                      )}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="min-w-0 space-y-0.5">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-mono text-[11px] font-semibold text-[var(--gr-emerald-600)]">
                              {rec.id}
                            </span>
                            <span
                              className={cn(
                                "rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide",
                                isPending
                                  ? "bg-amber-100 text-amber-800"
                                  : "bg-[var(--gr-surface-muted)] text-[var(--gr-text-muted)]",
                              )}
                            >
                              {isPending ? "Action Needed" : "Reviewed"}
                            </span>
                          </div>
                          <h3 className="font-display text-[15px] font-semibold text-[var(--gr-navy-900)]">
                            {rec.roadName}
                          </h3>
                          <p className="text-xs text-[var(--gr-text-muted)]">
                            {rec.villageName} · <span className="font-mono">{rec.roadCode}</span>
                          </p>
                        </div>
                        <Badge variant={meta.badgeVariant}>{meta.shortLabel}</Badge>
                      </div>

                      <p className="mt-2 line-clamp-2 text-xs leading-relaxed text-[var(--gr-text-secondary)]">
                        {rec.description}
                      </p>

                      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--gr-border)]/65 pt-2.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <ReportCategoryTag category={rec.category} />
                          <ReportSeverityBadge severity={rec.severity} />
                        </div>
                        <span className="font-mono text-[11px] text-[var(--gr-text-muted)]">
                          {formatTimestamp(rec.submittedAt)}
                        </span>
                      </div>
                    </button>
                  );
                })
              )}
            </div>

            {/* Evidence Review & Decision Panel */}
            <div className="w-full shrink-0 lg:sticky lg:top-[84px] lg:w-[400px] xl:w-[420px]">
              {selectedRecord ? (
                <Card className="border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]">
                  <CardHeader className="space-y-2 border-b border-[var(--gr-border)]/80 pb-4">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-[var(--gr-emerald-600)]">
                        {selectedRecord.id}
                      </span>
                      <Badge
                        variant={
                          VERIFICATION_STATUS_META[selectedRecord.verificationStatus].badgeVariant
                        }
                      >
                        {VERIFICATION_STATUS_META[selectedRecord.verificationStatus].label}
                      </Badge>
                    </div>
                    <CardTitle className="text-[17px] text-[var(--gr-navy-900)]">
                      {selectedRecord.roadName}
                    </CardTitle>
                    <div className="flex flex-wrap items-center gap-2">
                      <ReportCategoryTag category={selectedRecord.category} />
                      <ReportSeverityBadge severity={selectedRecord.severity} />
                    </div>
                  </CardHeader>

                  <CardContent className="space-y-4 pt-4">
                    <div className="flex items-start gap-2 rounded-lg border border-[var(--gr-warning-border)] bg-[var(--gr-warning-bg)]/70 px-3 py-2 text-[11px] text-[var(--gr-warning-fg)]">
                      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                      <span>
                        Local <strong>demo review</strong> — decisions update browser state only.
                      </span>
                    </div>

                    <dl className="space-y-2 text-xs">
                      <div className="flex items-start justify-between gap-3">
                        <dt className="inline-flex items-center gap-1.5 text-[var(--gr-text-muted)]">
                          <MapPin className="h-3.5 w-3.5 text-[var(--gr-emerald-600)]" />
                          Location
                        </dt>
                        <dd className="text-right font-medium text-[var(--gr-navy-900)]">
                          {selectedRecord.villageName} ·{" "}
                          <span className="font-mono">{selectedRecord.roadCode}</span>
                        </dd>
                      </div>
                      <div className="flex items-center justify-between gap-3 border-t border-[var(--gr-border)]/60 pt-2">
                        <dt className="inline-flex items-center gap-1.5 text-[var(--gr-text-muted)]">
                          <Calendar className="h-3.5 w-3.5" />
                          Submitted
                        </dt>
                        <dd className="font-mono text-[11px] text-[var(--gr-text-secondary)]">
                          {formatTimestamp(selectedRecord.submittedAt)}
                        </dd>
                      </div>
                      <div className="flex items-center justify-between gap-3 border-t border-[var(--gr-border)]/60 pt-2">
                        <dt className="inline-flex items-center gap-1.5 text-[var(--gr-text-muted)]">
                          <User className="h-3.5 w-3.5" />
                          Reporter
                        </dt>
                        <dd className="font-medium text-[var(--gr-text-secondary)]">
                          {selectedRecord.submittedBy}
                        </dd>
                      </div>
                      <div className="flex items-center justify-between gap-3 border-t border-[var(--gr-border)]/60 pt-2">
                        <dt className="inline-flex items-center gap-1.5 text-[var(--gr-text-muted)]">
                          <Navigation className="h-3.5 w-3.5" />
                          Coordinates
                        </dt>
                        <dd className="font-mono text-[11px] text-[var(--gr-text-secondary)]">
                          {selectedRecord.coordinates
                            ? `${selectedRecord.coordinates.lat.toFixed(4)}°N, ${selectedRecord.coordinates.lng.toFixed(4)}°E`
                            : "Not provided"}
                        </dd>
                      </div>
                    </dl>

                    <div className="space-y-1">
                      <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
                        Evidence Description
                      </h4>
                      <p className="rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)]/60 p-3 text-xs leading-relaxed text-[var(--gr-text-secondary)]">
                        {selectedRecord.description}
                      </p>
                    </div>

                    <div className="space-y-1.5">
                      <h4 className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
                        <ImageIcon className="h-3.5 w-3.5" />
                        Photo Gallery ({selectedRecord.attachments.length})
                      </h4>
                      {selectedRecord.attachments.length > 0 ? (
                        <div className="grid grid-cols-3 gap-2">
                          {selectedRecord.attachments.map((img) => (
                            <div
                              key={img.id}
                              className="overflow-hidden rounded-lg border border-[var(--gr-border)]"
                            >
                              {/* eslint-disable-next-line @next/next/no-img-element */}
                              <img
                                src={img.previewUrl}
                                alt={img.name}
                                className="h-20 w-full object-cover"
                              />
                            </div>
                          ))}
                        </div>
                      ) : (
                        <p className="rounded-lg border border-dashed border-[var(--gr-border-strong)] bg-[var(--gr-bg)]/40 px-3 py-2.5 text-center text-[11px] text-[var(--gr-text-muted)]">
                          No photo attachments included in this demo report.
                        </p>
                      )}
                    </div>

                    {/* Verification actions */}
                    <div className="space-y-3 border-t border-[var(--gr-border)] pt-4">
                      <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
                        Verification Decision
                      </h4>

                      {pendingAction ? (
                        <div className="space-y-3 rounded-lg border border-[var(--gr-border-strong)] bg-[var(--gr-bg)] p-3">
                          <p className="text-xs font-semibold text-[var(--gr-navy-900)]">
                            Confirm decision:{" "}
                            <span
                              className={
                                pendingAction === "approved"
                                  ? "text-[var(--gr-emerald-600)]"
                                  : pendingAction === "rejected"
                                    ? "text-[var(--gr-danger-fg)]"
                                    : "text-amber-700"
                              }
                            >
                              {VERIFICATION_STATUS_META[pendingAction].label}
                            </span>
                          </p>
                          <label className="block space-y-1">
                            <span className="text-[11px] font-medium text-[var(--gr-text-secondary)]">
                              {pendingAction === "approved"
                                ? "Approval remarks (optional)"
                                : pendingAction === "rejected"
                                  ? "Rejection reason (required, min 10 chars)"
                                  : "Information requested (required, min 10 chars)"}
                            </span>
                            <textarea
                              rows={3}
                              value={remarksInput}
                              onChange={(e) => {
                                setRemarksInput(e.target.value);
                                setActionError(null);
                              }}
                              placeholder={
                                pendingAction === "rejected"
                                  ? "Explain why this report is being rejected..."
                                  : pendingAction === "needs_info"
                                    ? "Specify photos, landmark, or details needed..."
                                    : "Optional verification notes..."
                              }
                              className="w-full rounded-lg border border-[var(--gr-border-strong)] bg-white p-2.5 text-xs text-[var(--gr-navy-900)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gr-focus-ring)]/70"
                            />
                          </label>
                          {actionError ? (
                            <p className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[var(--gr-danger-fg)]">
                              <AlertCircle className="h-3.5 w-3.5 shrink-0" />
                              {actionError}
                            </p>
                          ) : null}
                          <div className="flex flex-wrap gap-2">
                            <Button
                              size="sm"
                              variant={
                                pendingAction === "approved"
                                  ? "emerald"
                                  : pendingAction === "rejected"
                                    ? "danger"
                                    : "default"
                              }
                              className={
                                pendingAction === "needs_info"
                                  ? "border-amber-600 bg-amber-600 text-white hover:bg-amber-700"
                                  : undefined
                              }
                              onClick={confirmDecision}
                            >
                              Confirm {VERIFICATION_STATUS_META[pendingAction].shortLabel}
                            </Button>
                            <Button size="sm" variant="outline" onClick={cancelAction}>
                              Cancel
                            </Button>
                          </div>
                        </div>
                      ) : (
                        <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                          <Button
                            size="sm"
                            variant="emerald"
                            onClick={() => openActionPanel("approved")}
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Approve
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => openActionPanel("needs_info")}
                          >
                            <MessageSquareWarning className="h-3.5 w-3.5" />
                            Request Info
                          </Button>
                          <Button
                            size="sm"
                            variant="danger"
                            onClick={() => openActionPanel("rejected")}
                          >
                            <XCircle className="h-3.5 w-3.5" />
                            Reject
                          </Button>
                        </div>
                      )}
                    </div>
                  </CardContent>
                </Card>
              ) : (
                <Card className="border-[var(--gr-border)] bg-[var(--gr-surface)]">
                  <CardContent className="p-6">
                    <EmptyState
                      title="No report selected"
                      description="Select a report from the verification queue to review evidence."
                    />
                  </CardContent>
                </Card>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
