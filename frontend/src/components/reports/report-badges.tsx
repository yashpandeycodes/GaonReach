import {
  REPORT_CATEGORY_META,
  REPORT_SEVERITY_META,
  REPORT_STATUS_META,
  type ReportCategory,
  type ReportSeverity,
  type ReportStatus,
} from "@/lib/mock-reports";
import { Badge } from "@/components/ui/badge";

export function ReportStatusBadge({ status }: { status: ReportStatus }) {
  const meta = REPORT_STATUS_META[status];
  return <Badge variant={meta.badgeVariant}>{meta.label}</Badge>;
}

export function ReportSeverityBadge({ severity }: { severity: ReportSeverity }) {
  const meta = REPORT_SEVERITY_META[severity];
  return <Badge variant={meta.badgeVariant}>{meta.label}</Badge>;
}

export function ReportCategoryTag({ category }: { category: ReportCategory }) {
  const meta = REPORT_CATEGORY_META[category];
  return (
    <span className="inline-flex items-center rounded-md border border-[var(--gr-border)] bg-[var(--gr-surface-muted)] px-2 py-0.5 text-[11px] font-medium text-[var(--gr-forest-800)]">
      {meta.label}
    </span>
  );
}
