import { cn } from "@/lib/utils";

interface BrandLogoProps {
  collapsed?: boolean;
  tone?: "light" | "dark";
  size?: "sm" | "md" | "lg";
  className?: string;
}

export function BrandLogo({
  collapsed = false,
  tone = "light",
  size = "md",
  className,
}: BrandLogoProps) {
  const isLight = tone === "light";
  const boxClass =
    size === "lg" ? "h-12 w-12 rounded-xl" : size === "sm" ? "h-8 w-8 rounded-lg" : "h-9 w-9 rounded-xl";
  const iconSize = size === "lg" ? 28 : size === "sm" ? 18 : 22;

  return (
    <div className={cn("inline-flex items-center gap-2.5 select-none", className)}>
      <span
        className={cn(
          "relative flex shrink-0 items-center justify-center overflow-hidden shadow-sm ring-1",
          boxClass,
          isLight
            ? "bg-gradient-to-br from-[#0b3b2e] via-[#065f46] to-[#047857] ring-emerald-400/35"
            : "bg-gradient-to-br from-[#0b3b2e] via-[#065f46] to-[#047857] ring-emerald-700/20",
        )}
        aria-hidden="true"
      >
        <svg
          width={iconSize}
          height={iconSize}
          viewBox="0 0 64 64"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <defs>
            <linearGradient id="brandRouteGrad" x1="16" y1="48" x2="48" y2="16" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#fbbf24" />
              <stop offset="55%" stopColor="#34d399" />
              <stop offset="100%" stopColor="#a7f3d0" />
            </linearGradient>
          </defs>
          {/* Subtle terrain contour */}
          <path
            d="M12 40C20 40 24 46 33 46C42 46 46 39 52 39"
            stroke="#ffffff"
            strokeOpacity="0.22"
            strokeWidth="2.2"
            strokeLinecap="round"
          />
          {/* Winding last-mile route */}
          <path
            d="M18 46C18 35 28 36 32 28C36 20 44 22 46 16"
            stroke="url(#brandRouteGrad)"
            strokeWidth="5"
            strokeLinecap="round"
          />
          {/* Origin village node */}
          <circle cx="18" cy="46" r="5" fill="#fbbf24" />
          {/* Waypoint */}
          <circle cx="32" cy="28" r="3.4" fill="#ffffff" />
          {/* Reachable destination beacon */}
          <circle cx="46" cy="16" r="5.5" fill="#34d399" />
          <circle cx="46" cy="16" r="9.5" stroke="#34d399" strokeOpacity="0.45" strokeWidth="2" />
        </svg>
      </span>
      {!collapsed ? (
        <div className="flex flex-col leading-none">
          <span
            className={cn(
              "font-display font-extrabold tracking-tight",
              size === "lg" ? "text-xl" : "text-base",
              isLight ? "text-white" : "text-[var(--gr-navy-900)]",
            )}
          >
            Gaon
            <span className={isLight ? "text-emerald-400" : "text-emerald-600"}>
              Reach
            </span>
          </span>
          <span
            className={cn(
              "mt-1 hidden text-[10px] font-semibold uppercase tracking-[0.14em] sm:block",
              isLight ? "text-emerald-200/80" : "text-[var(--gr-text-muted)]",
            )}
          >
            Reachability Intelligence
          </span>
        </div>
      ) : null}
    </div>
  );
}
