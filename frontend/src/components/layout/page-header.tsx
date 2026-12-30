import * as React from "react";
import { cn } from "@/lib/utils";

interface PageHeaderProps {
  eyebrow?: string;
  title: string;
  description?: string;
  actions?: React.ReactNode;
  className?: string;
}

export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
  className,
}: PageHeaderProps) {
  return (
    <div
      className={cn(
        "flex flex-col gap-4 border-b border-[var(--gr-border)] pb-6 sm:flex-row sm:items-end sm:justify-between",
        className,
      )}
    >
      <div className="space-y-1.5">
        {eyebrow ? (
          <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[var(--gr-emerald-600)]">
            {eyebrow}
          </p>
        ) : null}
        <h1 className="font-display text-[1.75rem] font-bold leading-[var(--gr-leading-tight)] tracking-tight text-[var(--gr-navy-900)] sm:text-[var(--gr-text-page-title-lg)]">
          {title}
        </h1>
        {description ? (
          <p className="max-w-2xl text-sm leading-[var(--gr-leading-relaxed)] text-[var(--gr-text-secondary)]">
            {description}
          </p>
        ) : null}
      </div>
      {actions ? (
        <div className="flex shrink-0 flex-wrap items-center gap-2.5">{actions}</div>
      ) : null}
    </div>
  );
}
