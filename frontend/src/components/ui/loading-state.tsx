import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { Skeleton } from "@/components/ui/skeleton";

interface LoadingStateProps {
  label?: string;
  description?: string;
  variant?: "inline" | "card" | "skeleton";
  className?: string;
}

export function LoadingState({
  label = "Loading data...",
  description,
  variant = "card",
  className,
}: LoadingStateProps) {
  if (variant === "inline") {
    return (
      <div
        role="status"
        className={cn("inline-flex items-center gap-2 text-sm text-[var(--gr-text-secondary)]", className)}
      >
        <Loader2 className="h-4 w-4 animate-spin text-[var(--gr-emerald-600)]" />
        <span>{label}</span>
      </div>
    );
  }

  if (variant === "skeleton") {
    return (
      <div
        role="status"
        aria-label={label}
        className={cn(
          "rounded-xl border border-[var(--gr-border)] bg-white p-5 space-y-3",
          className,
        )}
      >
        <div className="flex items-center justify-between gap-4">
          <Skeleton className="h-4 w-1/3" />
          <Skeleton className="h-5 w-16 rounded-full" />
        </div>
        <Skeleton className="h-3.5 w-full" />
        <Skeleton className="h-3.5 w-4/5" />
        <div className="pt-2 flex gap-2">
          <Skeleton className="h-8 w-24 rounded-lg" />
          <Skeleton className="h-8 w-20 rounded-lg" />
        </div>
      </div>
    );
  }

  return (
    <div
      role="status"
      className={cn(
        "flex flex-col items-center justify-center rounded-xl border border-[var(--gr-border)] bg-white px-6 py-10 text-center",
        className,
      )}
    >
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-[var(--gr-emerald-50)] text-[var(--gr-emerald-600)]">
        <Loader2 className="h-5 w-5 animate-spin" />
      </div>
      <p className="text-sm font-semibold text-[var(--gr-text-primary)]">{label}</p>
      {description ? (
        <p className="mt-1 max-w-sm text-xs text-[var(--gr-text-muted)]">{description}</p>
      ) : null}
    </div>
  );
}
