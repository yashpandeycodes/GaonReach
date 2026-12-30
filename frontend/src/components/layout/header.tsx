"use client";

import { Bell, LogOut, MapPin, Menu } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { clearGaonReachSession } from "@/components/auth/login-form";
import { ROLE_LABELS } from "@/lib/constants";
import type { UserRole } from "@/lib/types";
import { useAppStore } from "@/store/app-store";
import { useNotifications } from "@/hooks/use-notifications";
import { isMockMode } from "@/services/api-client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const ROLES: UserRole[] = ["citizen", "emergency", "admin"];

const FOCUS_RING_CLASS =
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gr-focus-ring)]/70 focus-visible:ring-offset-1";

export function Header() {
  const activeRole = useAppStore((state) => state.activeRole);
  const activeVillageName = useAppStore((state) => state.activeVillageName);
  const setActiveRole = useAppStore((state) => state.setActiveRole);
  const setMobileMenuOpen = useAppStore((state) => state.setMobileMenuOpen);
  const pathname = usePathname();
  const router = useRouter();
  const { notify } = useNotifications();
  const headerLocationLabel = pathname?.startsWith("/live-map")
    ? "India Live Map"
    : pathname?.startsWith("/emergency")
      ? "Emergency Route Intelligence"
      : pathname?.startsWith("/monsoon")
        ? "Monsoon Scenario Lab"
        : activeVillageName;

  const mockActive = isMockMode();

  const handleSignOut = () => {
    clearGaonReachSession();
    notify({
      title: "Signed out",
      message: "Your session has been cleared.",
      variant: "info",
    });
    router.push("/login");
  };

  const handleRoleChange = (role: UserRole) => {
    setActiveRole(role);
    notify({
      title: `Switched view context to ${ROLE_LABELS[role].label}`,
      message: ROLE_LABELS[role].description,
      variant: "success",
    });
  };

  return (
    <header className="sticky top-0 z-20 shrink-0 border-b border-[var(--gr-border)] bg-[var(--gr-surface)]">
      {/* Primary header row */}
      <div className="flex h-[var(--gr-header-height)] items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
        {/* Left: Mobile drawer trigger, location, and API status */}
        <div className="flex min-w-0 items-center gap-2.5 sm:gap-3">
          <Button
            variant="ghost"
            size="icon"
            className={cn(
              "-ml-1.5 h-9 w-9 shrink-0 text-[var(--gr-text-secondary)] hover:bg-[var(--gr-surface-hover)] hover:text-[var(--gr-navy-900)] lg:hidden",
              FOCUS_RING_CLASS,
            )}
            onClick={() => setMobileMenuOpen(true)}
            aria-label="Open navigation menu"
          >
            <Menu className="h-[18px] w-[18px]" />
          </Button>

          <div className="flex min-w-0 items-center gap-2">
            <span
              aria-hidden="true"
              className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-[var(--gr-emerald-500)]/20 bg-[var(--gr-emerald-50)] text-[var(--gr-emerald-600)]"
            >
              <MapPin className="h-3.5 w-3.5" />
            </span>
            <span
              className="truncate text-sm font-semibold tracking-tight text-[var(--gr-navy-900)]"
              title={headerLocationLabel}
            >
              {headerLocationLabel}
            </span>
          </div>

          <span
            aria-hidden="true"
            className="hidden h-4 w-px shrink-0 bg-[var(--gr-border)] sm:block"
          />

          {mockActive ? (
            <Badge
              variant="warning"
              title="Preview Mode"
              className="shrink-0 px-2 py-0.5 text-[11px] font-medium"
            >
              <span
                aria-hidden="true"
                className="h-1.5 w-1.5 rounded-full bg-amber-500"
              />
              <span className="hidden sm:inline">Preview Mode</span>
              <span className="sm:hidden">Preview</span>
            </Badge>
          ) : (
            <Badge
              variant="emerald"
              title="Live Connected"
              className="shrink-0 px-2 py-0.5 text-[11px] font-medium"
            >
              <span
                aria-hidden="true"
                className="h-1.5 w-1.5 rounded-full bg-[var(--gr-emerald-500)]"
              />
              <span className="hidden sm:inline">Live Connected</span>
              <span className="sm:hidden">Live</span>
            </Badge>
          )}
        </div>

        {/* Right: Desktop role context switcher and notification button */}
        <div className="flex shrink-0 items-center gap-2.5">
          <div
            role="group"
            aria-label="Select user role context"
            className="hidden h-9 items-center rounded-lg border border-[var(--gr-border)] bg-[var(--gr-surface-muted)] p-0.5 sm:flex"
          >
            {ROLES.map((role) => {
              const active = activeRole === role;
              return (
                <button
                  key={role}
                  type="button"
                  aria-pressed={active}
                  onClick={() => handleRoleChange(role)}
                  className={cn(
                    "inline-flex h-full items-center gap-1.5 rounded-md px-3 text-xs font-semibold transition-colors duration-150 cursor-pointer",
                    FOCUS_RING_CLASS,
                    active
                      ? "bg-[var(--gr-surface)] text-[var(--gr-forest-800)] shadow-[var(--gr-shadow-xs)] ring-1 ring-inset ring-[var(--gr-border)]"
                      : "text-[var(--gr-text-muted)] hover:text-[var(--gr-navy-900)]",
                  )}
                >
                  {active ? (
                    <span
                      aria-hidden="true"
                      className="h-1.5 w-1.5 rounded-full bg-[var(--gr-emerald-500)]"
                    />
                  ) : null}
                  {ROLE_LABELS[role].shortLabel}
                </button>
              );
            })}
          </div>

          <Button
            variant="outline"
            size="icon"
            aria-label="Notifications"
            title="Notifications"
            className={cn(
              "h-9 w-9 shrink-0 border-[var(--gr-border)] bg-[var(--gr-surface)] text-[var(--gr-text-secondary)] shadow-none hover:border-[var(--gr-border-strong)] hover:bg-[var(--gr-surface-hover)] hover:text-[var(--gr-navy-900)]",
              FOCUS_RING_CLASS,
            )}
            onClick={() =>
              notify({
                title: "All systems operational",
                message: "You're up to date with the latest road updates.",
                variant: "info",
              })
            }
          >
            <Bell className="h-4 w-4" />
          </Button>

          <Button
            variant="outline"
            size="sm"
            aria-label="Sign out"
            title="Sign out"
            className={cn(
              "h-9 shrink-0 gap-1.5 border-[var(--gr-border)] bg-[var(--gr-surface)] px-2.5 text-xs font-semibold text-[var(--gr-text-secondary)] shadow-none hover:border-rose-300 hover:bg-rose-50 hover:text-rose-700",
              FOCUS_RING_CLASS,
            )}
            onClick={handleSignOut}
          >
            <LogOut className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Sign out</span>
          </Button>
        </div>
      </div>

      {/* Mobile role context row — keeps all three roles accessible without crowding */}
      <div className="flex items-center justify-between gap-2 border-t border-[var(--gr-border)] bg-[var(--gr-bg)] px-4 py-2 sm:hidden">
        <div
          role="group"
          aria-label="Select user role context"
          className="grid w-full grid-cols-3 rounded-lg border border-[var(--gr-border)] bg-[var(--gr-surface-muted)] p-0.5"
        >
          {ROLES.map((role) => {
            const active = activeRole === role;
            return (
              <button
                key={role}
                type="button"
                aria-pressed={active}
                onClick={() => handleRoleChange(role)}
                className={cn(
                  "inline-flex h-8 items-center justify-center gap-1.5 rounded-md px-2 text-xs font-semibold transition-colors duration-150 cursor-pointer",
                  FOCUS_RING_CLASS,
                  active
                    ? "bg-[var(--gr-surface)] text-[var(--gr-forest-800)] shadow-[var(--gr-shadow-xs)] ring-1 ring-inset ring-[var(--gr-border)]"
                    : "text-[var(--gr-text-muted)] hover:text-[var(--gr-navy-900)]",
                )}
              >
                {active ? (
                  <span
                    aria-hidden="true"
                    className="h-1.5 w-1.5 rounded-full bg-[var(--gr-emerald-500)]"
                  />
                ) : null}
                {ROLE_LABELS[role].shortLabel}
              </button>
            );
          })}
        </div>
      </div>
    </header>
  );
}
