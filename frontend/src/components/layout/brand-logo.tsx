import { cn } from "@/lib/utils";

interface BrandLogoProps {
  collapsed?: boolean;
  tone?: "light" | "dark";
  className?: string;
}

export function BrandLogo({
  collapsed = false,
  tone = "light",
  className,
}: BrandLogoProps) {
  const isLight = tone === "light";

  return (
    <div className={cn("inline-flex items-center gap-2.5 select-none", className)}>
      <span
        className={cn(
          "flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border",
          isLight
            ? "border-emerald-400/30 bg-[var(--gr-emerald-600)]/20 text-[var(--gr-emerald-400)]"
            : "border-[var(--gr-forest-700)]/20 bg-[var(--gr-forest-900)] text-[var(--gr-emerald-400)]",
        )}
        aria-hidden="true"
      >
        {/* Geometric last-mile route mark */}
        <svg
          width="20"
          height="20"
          viewBox="0 0 24 24"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <path
            d="M5 18C5 13 9 13 12 10C15 7 19 7 19 5"
            stroke="currentColor"
            strokeWidth="2.2"
            strokeLinecap="round"
          />
          <circle cx="5" cy="18" r="2.2" fill="currentColor" />
          <circle cx="19" cy="5" r="2.2" fill="currentColor" />
          <circle cx="12" cy="10" r="1.4" fill="white" fillOpacity="0.85" />
        </svg>
      </span>
      {!collapsed ? (
        <div className="flex flex-col leading-none">
          <span
            className={cn(
              "font-display text-base font-bold tracking-tight",
              isLight ? "text-white" : "text-[var(--gr-navy-900)]",
            )}
          >
            Gaon<span className="text-[var(--gr-emerald-400)]">Reach</span>
          </span>
          <span
            className={cn(
              "mt-1 text-[10px] font-medium uppercase tracking-[0.12em]",
              isLight ? "text-slate-400" : "text-[var(--gr-text-muted)]",
            )}
          >
            Geo Intelligence
          </span>
        </div>
      ) : null}
    </div>
  );
}
