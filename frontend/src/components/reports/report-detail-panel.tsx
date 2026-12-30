"use client";

import {
  Calendar,
  CheckCircle2,
  Clock,
  Image as ImageIcon,
  Info,
  MapPin,
  Navigation,
  User,
  XCircle,
} from "lucide-react";
import type { CitizenReport } from "@/lib/mock-reports";
import { formatTimestamp } from "@/lib/utils";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import {
  ReportCategoryTag,
  ReportSeverityBadge,
  ReportStatusBadge,
} from "@/components/reports/report-badges";
import { cn } from "@/lib/utils";

interface ReportDetailPanelProps {
  report: CitizenReport | null;
}

export function ReportDetailPanel({ report }: ReportDetailPanelProps) {
  if (!report) {
    return (
      <Card className="border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]">
        <CardContent className="p-6">
          <EmptyState
            title="Select a report"
            description="Choose any report from the list to inspect its details, photos, coordinates, and status timeline."
          />
        </CardContent>
      </Card>
    );
  }

  return (
    <Card className="border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]">
      <CardHeader className="space-y-2 border-b border-[var(--gr-border)]/80 pb-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-mono text-xs font-semibold text-[var(--gr-emerald-600)]">
            {report.id}
          </span>
          <ReportStatusBadge status={report.status} />
        </div>
        <CardTitle className="text-[17px] text-[var(--gr-navy-900)]">
          {report.roadName}
        </CardTitle>
        <div className="flex flex-wrap items-center gap-2">
          <ReportCategoryTag category={report.category} />
          <ReportSeverityBadge severity={report.severity} />
        </div>
      </CardHeader>

      <CardContent className="space-y-5 pt-4">
        {/* Mock notice */}
        <div className="flex items-start gap-2 rounded-lg border border-[var(--gr-warning-border)] bg-[var(--gr-warning-bg)]/70 px-3 py-2 text-[11px] leading-relaxed text-[var(--gr-warning-fg)]">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span>
            Local <strong>mock report</strong> — not submitted to or verified by a live backend.
          </span>
        </div>

        {/* Metadata */}
        <dl className="space-y-2.5 text-xs">
          <div className="flex items-start justify-between gap-3">
            <dt className="inline-flex items-center gap-1.5 text-[var(--gr-text-muted)]">
              <MapPin className="h-3.5 w-3.5 shrink-0 text-[var(--gr-emerald-600)]" />
              Location
            </dt>
            <dd className="text-right font-medium text-[var(--gr-navy-900)]">
              {report.villageName} · <span className="font-mono">{report.roadCode}</span>
              {report.landmark ? (
                <span className="block text-[11px] font-normal text-[var(--gr-text-muted)]">
                  {report.landmark}
                </span>
              ) : null}
            </dd>
          </div>

          <div className="flex items-center justify-between gap-3 border-t border-[var(--gr-border)]/60 pt-2">
            <dt className="inline-flex items-center gap-1.5 text-[var(--gr-text-muted)]">
              <Calendar className="h-3.5 w-3.5 shrink-0" />
              Submitted
            </dt>
            <dd className="font-mono text-[11px] text-[var(--gr-text-secondary)]">
              {formatTimestamp(report.submittedAt)}
            </dd>
          </div>

          <div className="flex items-center justify-between gap-3 border-t border-[var(--gr-border)]/60 pt-2">
            <dt className="inline-flex items-center gap-1.5 text-[var(--gr-text-muted)]">
              <User className="h-3.5 w-3.5 shrink-0" />
              Reporter
            </dt>
            <dd className="font-medium text-[var(--gr-text-secondary)]">
              {report.submittedBy}
            </dd>
          </div>

          <div className="flex items-center justify-between gap-3 border-t border-[var(--gr-border)]/60 pt-2">
            <dt className="inline-flex items-center gap-1.5 text-[var(--gr-text-muted)]">
              <Navigation className="h-3.5 w-3.5 shrink-0" />
              Coordinates
            </dt>
            <dd className="font-mono text-[11px] text-[var(--gr-text-secondary)]">
              {report.coordinates
                ? `${report.coordinates.lat.toFixed(4)}°N, ${report.coordinates.lng.toFixed(4)}°E (${report.coordinates.source.toUpperCase()})`
                : "Not provided"}
            </dd>
          </div>
        </dl>

        {/* Description */}
        <div className="space-y-1.5">
          <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
            Observation Description
          </h4>
          <p className="rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)]/60 p-3 text-xs leading-relaxed text-[var(--gr-text-secondary)]">
            {report.description}
          </p>
        </div>

        {/* Attachments */}
        <div className="space-y-2">
          <h4 className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
            <ImageIcon className="h-3.5 w-3.5" />
            Attached Photos ({report.attachments.length})
          </h4>
          {report.attachments.length > 0 ? (
            <div className="grid grid-cols-3 gap-2">
              {report.attachments.map((img) => (
                <div
                  key={img.id}
                  className="overflow-hidden rounded-lg border border-[var(--gr-border)] bg-[var(--gr-surface-muted)]"
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={img.previewUrl}
                    alt={img.name}
                    className="h-20 w-full object-cover"
                  />
                  <p className="truncate px-1.5 py-1 text-[10px] text-[var(--gr-text-muted)]">
                    {img.name}
                  </p>
                </div>
              ))}
            </div>
          ) : (
            <p className="rounded-lg border border-dashed border-[var(--gr-border-strong)] bg-[var(--gr-bg)]/40 px-3 py-3 text-center text-[11px] text-[var(--gr-text-muted)]">
              No photographs attached to this demo report.
            </p>
          )}
        </div>

        {/* Reviewer note */}
        {report.reviewNote ? (
          <div className="rounded-lg border border-[var(--gr-border)] bg-[var(--gr-surface-muted)]/70 p-3">
            <p className="text-[10.5px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
              Review Note (Demo)
            </p>
            <p className="mt-1 text-xs leading-relaxed text-[var(--gr-text-secondary)]">
              {report.reviewNote}
            </p>
          </div>
        ) : null}

        {/* Status timeline */}
        <div className="space-y-2.5">
          <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-muted)]">
            Status Timeline
          </h4>
          <ol className="relative space-y-3 border-l border-[var(--gr-border-strong)] pl-4">
            {report.timeline.map((step) => {
              const Icon =
                step.state === "completed"
                  ? CheckCircle2
                  : step.state === "rejected"
                    ? XCircle
                    : Clock;
              return (
                <li key={step.id} className="relative">
                  <span
                    className={cn(
                      "absolute top-0.5 -left-[22px] flex h-3.5 w-3.5 items-center justify-center rounded-full bg-white",
                      step.state === "completed" && "text-[var(--gr-emerald-600)]",
                      step.state === "current" && "text-amber-600",
                      step.state === "rejected" && "text-[var(--gr-danger-fg)]",
                      step.state === "upcoming" && "text-slate-300",
                    )}
                  >
                    <Icon className="h-3.5 w-3.5" />
                  </span>
                  <div className="flex items-baseline justify-between gap-2">
                    <p
                      className={cn(
                        "text-xs font-semibold",
                        step.state === "upcoming"
                          ? "text-[var(--gr-text-muted)]"
                          : "text-[var(--gr-navy-900)]",
                      )}
                    >
                      {step.label}
                    </p>
                    {step.timestamp ? (
                      <span className="shrink-0 font-mono text-[10px] text-[var(--gr-text-muted)]">
                        {formatTimestamp(step.timestamp)}
                      </span>
                    ) : null}
                  </div>
                  <p className="mt-0.5 text-[11px] leading-relaxed text-[var(--gr-text-muted)]">
                    {step.detail}
                  </p>
                </li>
              );
            })}
          </ol>
        </div>
      </CardContent>
    </Card>
  );
}
