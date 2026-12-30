"use client";

import { Bell, MapPin, Menu } from "lucide-react";
import { ROLE_LABELS } from "@/lib/constants";
import type { UserRole } from "@/lib/types";
import { useAppStore } from "@/store/app-store";
import { useNotifications } from "@/hooks/use-notifications";
import { isMockMode } from "@/services/api-client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const ROLES: UserRole[] = ["citizen", "emergency", "admin"];

export function Header() {
  const activeRole = useAppStore((state) => state.activeRole);
  const activeVillageName = useAppStore((state) => state.activeVillageName);
  const setActiveRole = useAppStore((state) => state.setActiveRole);
  const setMobileMenuOpen = useAppStore((state) => state.setMobileMenuOpen);
  const { notify } = useNotifications();

  const mockActive = isMockMode();

  const handleRoleChange = (role: UserRole) => {
    setActiveRole(role);
    notify({
      title: `Switched view context to ${ROLE_LABELS[role].label}`,
      message: ROLE_LABELS[role].description,
      variant: "success",
    });
  };

  return (
    <header className="sticky top-0 z-20 flex h-16 shrink-0 items-center justify-between gap-3 border-b border-[var(--gr-border)] bg-white/90 px-4 backdrop-blur-md sm:px-6">
      <div className="flex items-center gap-3 min-w-0">
        <Button
          variant="ghost"
          size="icon"
          className="lg:hidden"
          onClick={() => setMobileMenuOpen(true)}
          aria-label="Open navigation menu"
        >
          <Menu className="h-5 w-5" />
        </Button>

        <div className="hidden items-center gap-2 text-sm sm:flex">
          <MapPin className="h-4 w-4 text-[var(--gr-emerald-600)]" />
          <span className="font-semibold text-[var(--gr-navy-900)] truncate">
            {activeVillageName}
          </span>
        </div>

        {mockActive ? (
          <Badge variant="warning" className="hidden md:inline-flex">
            Mock Mode
          </Badge>
        ) : (
          <Badge variant="emerald" className="hidden md:inline-flex">
            API Connected
          </Badge>
        )}
      </div>

      <div className="flex items-center gap-2 sm:gap-3">
        {/* Role context preview switcher */}
        <div
          role="group"
          aria-label="Select user role context"
          className="hidden items-center rounded-lg border border-[var(--gr-border)] bg-[var(--gr-surface-muted)] p-0.5 sm:flex"
        >
          {ROLES.map((role) => {
            const active = activeRole === role;
            return (
              <button
                key={role}
                type="button"
                onClick={() => handleRoleChange(role)}
                className={cn(
                  "rounded-md px-2.5 py-1 text-xs font-semibold transition-all cursor-pointer",
                  active
                    ? "bg-white text-[var(--gr-forest-900)] shadow-xs"
                    : "text-[var(--gr-text-muted)] hover:text-[var(--gr-text-primary)]",
                )}
              >
                {ROLE_LABELS[role].shortLabel}
              </button>
            );
          })}
        </div>

        <Button
          variant="outline"
          size="icon"
          aria-label="Trigger sample notification"
          onClick={() =>
            notify({
              title: "System ready",
              message: "Global Zustand notification center is wired and active.",
              variant: "info",
            })
          }
        >
          <Bell className="h-4 w-4 text-[var(--gr-text-secondary)]" />
        </Button>
      </div>
    </header>
  );
}
