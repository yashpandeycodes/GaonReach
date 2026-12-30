import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors whitespace-nowrap",
  {
    variants: {
      variant: {
        emerald:
          "border-emerald-200 bg-[var(--gr-emerald-50)] text-emerald-800",
        forest:
          "border-[var(--gr-forest-700)]/20 bg-[var(--gr-forest-900)]/8 text-[var(--gr-forest-800)]",
        navy:
          "border-[var(--gr-navy-700)]/20 bg-[var(--gr-navy-900)]/8 text-[var(--gr-navy-800)]",
        warning:
          "border-[var(--gr-warning-border)] bg-[var(--gr-warning-bg)] text-[var(--gr-warning-fg)]",
        danger:
          "border-[var(--gr-danger-border)] bg-[var(--gr-danger-bg)] text-[var(--gr-danger-fg)]",
        info:
          "border-[var(--gr-info-border)] bg-[var(--gr-info-bg)] text-[var(--gr-info-fg)]",
        muted:
          "border-[var(--gr-border)] bg-[var(--gr-surface-muted)] text-[var(--gr-text-secondary)]",
      },
    },
    defaultVariants: {
      variant: "muted",
    },
  },
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return (
    <span className={cn(badgeVariants({ variant }), className)} {...props} />
  );
}
