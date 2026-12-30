import { AlertTriangle, RotateCcw } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

interface ErrorStateProps {
  title?: string;
  message?: string;
  onRetry?: () => void;
  retryLabel?: string;
  className?: string;
}

export function ErrorState({
  title = "Unable to load content",
  message = "An unexpected issue occurred while retrieving data. Please try again.",
  onRetry,
  retryLabel = "Try again",
  className,
}: ErrorStateProps) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col items-center justify-center rounded-xl border border-[var(--gr-danger-border)] bg-[var(--gr-danger-bg)]/60 px-6 py-9 text-center",
        className,
      )}
    >
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-white text-[var(--gr-danger-fg)] shadow-xs border border-[var(--gr-danger-border)]">
        <AlertTriangle className="h-5 w-5" />
      </div>
      <h4 className="text-sm font-semibold text-[var(--gr-danger-fg)]">{title}</h4>
      <p className="mt-1 max-w-md text-xs leading-relaxed text-red-900/80">{message}</p>
      {onRetry ? (
        <Button
          variant="outline"
          size="sm"
          onClick={onRetry}
          className="mt-4 border-[var(--gr-danger-border)] text-[var(--gr-danger-fg)] hover:bg-red-50"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          {retryLabel}
        </Button>
      ) : null}
    </div>
  );
}
