"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { AnimatePresence, motion } from "framer-motion";
import {
  BarChart3,
  ChevronRight,
  CloudRain,
  Compass,
  FileWarning,
  PanelLeftClose,
  PanelLeftOpen,
  Route,
  ShieldCheck,
  X,
} from "lucide-react";
import { PRIMARY_NAVIGATION } from "@/lib/constants";
import type { NavigationItem } from "@/lib/types";
import { useAppStore } from "@/store/app-store";
import { useNotifications } from "@/hooks/use-notifications";
import { cn } from "@/lib/utils";
import { BrandLogo } from "@/components/layout/brand-logo";

const ICON_MAP: Record<NavigationItem["icon"], typeof Compass> = {
  home: Compass,
  "file-warning": FileWarning,
  route: Route,
  "cloud-rain": CloudRain,
  "shield-check": ShieldCheck,
  "bar-chart": BarChart3,
};

const GENERAL_IDS = new Set(["foundation", "reports", "emergency", "monsoon"]);

const FOCUS_RING_CLASS =
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gr-focus-ring)]/75 focus-visible:ring-offset-0";

function isRouteActive(pathname: string, item: NavigationItem): boolean {
  if (item.planned) return false;
  if (item.href === "/") return pathname === "/";
  return pathname === item.href || pathname.startsWith(`${item.href}/`);
}

function SidebarContent({
  collapsed,
  onNavigate,
  showCollapseToggle = true,
}: {
  collapsed: boolean;
  onNavigate?: () => void;
  showCollapseToggle?: boolean;
}) {
  const pathname = usePathname();
  const toggleSidebar = useAppStore((state) => state.toggleSidebar);
  const { notify } = useNotifications();

  const handleNavClick = (item: NavigationItem, event: React.MouseEvent) => {
    if (item.planned) {
      event.preventDefault();
      notify({
        title: `${item.label} is scheduled next`,
        message: `${item.description}. This foundation keeps the navigation slot ready for upcoming phases.`,
        variant: "info",
      });
    }
    onNavigate?.();
  };

  return (
    <div className="flex h-full flex-col bg-[linear-gradient(180deg,var(--gr-navy-700)_0%,var(--gr-forest-800)_60%,var(--gr-forest-700)_100%)] text-slate-100">
      {/* Brand header */}
      <div
        className={cn(
          "flex h-[var(--gr-header-height)] shrink-0 items-center border-b border-white/[0.08] bg-[var(--gr-navy-950)]/25 px-4",
          collapsed ? "justify-center px-3" : "justify-between",
        )}
      >
        <Link
          href="/dashboard"
          onClick={onNavigate}
          className={cn("rounded-lg p-0.5 transition-opacity hover:opacity-95", FOCUS_RING_CLASS)}
        >
          <BrandLogo collapsed={collapsed} tone="light" />
        </Link>
        {showCollapseToggle && !collapsed ? (
          <button
            type="button"
            onClick={toggleSidebar}
            aria-label="Collapse sidebar"
            title="Collapse sidebar"
            className={cn(
              "rounded-md p-1.5 text-slate-400 transition-colors hover:bg-white/[0.07] hover:text-[var(--gr-text-inverse)] cursor-pointer",
              FOCUS_RING_CLASS,
            )}
          >
            <PanelLeftClose className="h-4 w-4" />
          </button>
        ) : null}
      </div>

      {/* Expand control in collapsed desktop mode */}
      {showCollapseToggle && collapsed ? (
        <div className="flex justify-center border-b border-white/[0.06] py-2.5">
          <button
            type="button"
            onClick={toggleSidebar}
            aria-label="Expand sidebar"
            title="Expand sidebar"
            className={cn(
              "rounded-md p-1.5 text-slate-400 transition-colors hover:bg-white/[0.07] hover:text-[var(--gr-text-inverse)] cursor-pointer",
              FOCUS_RING_CLASS,
            )}
          >
            <PanelLeftOpen className="h-4 w-4" />
          </button>
        </div>
      ) : null}

      {/* Primary navigation — grouped Pro Sidebar rhythm in GaonReach palette */}
      <nav
        aria-label="Primary navigation"
        className={cn(
          "flex-1 overflow-y-auto py-5",
          collapsed ? "px-2.5" : "px-3.5",
        )}
      >
        {[
          {
            heading: "General",
            items: PRIMARY_NAVIGATION.filter((item) => GENERAL_IDS.has(item.id)),
          },
          {
            heading: "Operations",
            items: PRIMARY_NAVIGATION.filter((item) => !GENERAL_IDS.has(item.id)),
          },
        ]
          .filter((group) => group.items.length > 0)
          .map((group, groupIndex) => (
            <div
              key={group.heading}
              className={cn(groupIndex > 0 ? "mt-6" : undefined)}
            >
              {!collapsed ? (
                <p className="mb-2.5 px-3 text-[11px] font-semibold tracking-wide text-slate-400/75">
                  {group.heading}
                </p>
              ) : groupIndex > 0 ? (
                <div
                  aria-hidden="true"
                  className="mx-auto my-3 h-px w-6 bg-white/[0.08]"
                />
              ) : null}

              <ul className="space-y-1">
                {group.items.map((item) => {
                  const Icon = ICON_MAP[item.icon];
                  const isActive = isRouteActive(pathname, item);

                  return (
                    <li key={item.id}>
                      <Link
                        href={item.href}
                        onClick={(e) => handleNavClick(item, e)}
                        aria-current={isActive ? "page" : undefined}
                        aria-label={collapsed ? item.label : undefined}
                        title={collapsed ? item.label : undefined}
                        className={cn(
                          "group relative flex items-center rounded-lg py-2.5 text-[13.5px] font-medium transition-all duration-150",
                          collapsed
                            ? "justify-center px-2"
                            : "justify-between gap-2 px-3",
                          FOCUS_RING_CLASS,
                          isActive
                            ? "bg-[var(--gr-emerald-500)]/[0.12] text-[var(--gr-text-inverse)] ring-1 ring-inset ring-[var(--gr-emerald-400)]/25"
                            : "text-slate-300/90 hover:bg-white/[0.05] hover:text-[var(--gr-text-inverse)]",
                        )}
                      >
                        {/* Emerald active-state rail */}
                        {isActive ? (
                          <span
                            aria-hidden="true"
                            className="absolute top-2 bottom-2 left-0 w-[3px] rounded-r-full bg-[var(--gr-emerald-400)]"
                          />
                        ) : null}

                        <span
                          className={cn(
                            "flex min-w-0 items-center",
                            collapsed ? "justify-center gap-1.5" : "gap-3",
                          )}
                        >
                          <Icon
                            className={cn(
                              "h-[18px] w-[18px] shrink-0 transition-colors duration-150",
                              isActive
                                ? "text-[var(--gr-emerald-400)]"
                                : "text-[var(--gr-emerald-400)]/75 group-hover:text-[var(--gr-emerald-400)]",
                            )}
                          />
                          {!collapsed ? (
                            <span className="truncate leading-5">
                              {item.label}
                            </span>
                          ) : (
                            <span
                              aria-hidden="true"
                              className={cn(
                                "h-1 w-1 rounded-full transition-colors",
                                isActive
                                  ? "bg-[var(--gr-emerald-400)]"
                                  : "bg-white/25 group-hover:bg-[var(--gr-emerald-400)]/70",
                              )}
                            />
                          )}
                        </span>

                        {!collapsed ? (
                          <span className="flex shrink-0 items-center gap-2">
                            {item.badge ? (
                              <span
                                className={cn(
                                  "rounded-full px-2 py-0.5 text-[10px] font-semibold leading-none tracking-wide",
                                  isActive
                                    ? "bg-[var(--gr-emerald-500)]/25 text-[var(--gr-emerald-100)]"
                                    : "bg-[var(--gr-emerald-500)]/15 text-[var(--gr-emerald-300)] group-hover:bg-[var(--gr-emerald-500)]/25",
                                )}
                              >
                                {item.badge}
                              </span>
                            ) : null}
                            <ChevronRight
                              className={cn(
                                "h-3.5 w-3.5 transition-transform duration-150 group-hover:translate-x-0.5",
                                isActive
                                  ? "text-[var(--gr-emerald-400)]"
                                  : "text-slate-500 group-hover:text-slate-300",
                              )}
                            />
                          </span>
                        ) : null}
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
      </nav>

      {/* Bottom status panel */}
      <div
        className={cn(
          "border-t border-white/[0.08]",
          collapsed ? "p-3" : "p-3.5",
        )}
      >
        {!collapsed ? (
          <div className="rounded-lg border border-[var(--gr-emerald-500)]/20 bg-[var(--gr-forest-900)]/55 px-3 py-2.5">
            <div className="flex items-center gap-2">
              <span
                aria-hidden="true"
                className="h-2 w-2 shrink-0 rounded-full bg-[var(--gr-emerald-400)] ring-4 ring-[var(--gr-emerald-500)]/15"
              />
              <span className="text-xs font-semibold tracking-tight text-[var(--gr-text-inverse)]">
                Phase 0 Foundation
              </span>
            </div>
            <p className="mt-1.5 text-[11px] leading-[1.45] text-slate-300/80">
              UI shell ready. Mock mode active until shared backend contracts are connected.
            </p>
          </div>
        ) : (
          <div
            className="flex justify-center py-1"
            role="status"
            aria-label="Phase 0 Foundation"
            title="Phase 0 Foundation"
          >
            <span
              aria-hidden="true"
              className="h-2.5 w-2.5 rounded-full bg-[var(--gr-emerald-400)] ring-4 ring-[var(--gr-emerald-500)]/15"
            />
          </div>
        )}
      </div>
    </div>
  );
}

export function Sidebar() {
  const sidebarCollapsed = useAppStore((state) => state.sidebarCollapsed);
  const mobileMenuOpen = useAppStore((state) => state.mobileMenuOpen);
  const setMobileMenuOpen = useAppStore((state) => state.setMobileMenuOpen);

  return (
    <>
      {/* Desktop persistent sidebar */}
      <aside
        className={cn(
          "hidden lg:fixed lg:inset-y-0 lg:left-0 lg:z-30 lg:block border-r border-white/[0.08] transition-[width] duration-200 ease-out",
          sidebarCollapsed
            ? "lg:w-[var(--gr-sidebar-collapsed-width)]"
            : "lg:w-[var(--gr-sidebar-width)]",
        )}
      >
        <SidebarContent collapsed={sidebarCollapsed} />
      </aside>

      {/* Mobile slide-over drawer */}
      <AnimatePresence>
        {mobileMenuOpen ? (
          <div className="fixed inset-0 z-50 lg:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.18 }}
              className="fixed inset-0 bg-[var(--gr-navy-950)]/65 backdrop-blur-[2px]"
              onClick={() => setMobileMenuOpen(false)}
              aria-hidden="true"
            />
            <motion.aside
              role="dialog"
              aria-modal="true"
              aria-label="Mobile navigation"
              initial={{ x: "-100%" }}
              animate={{ x: 0 }}
              exit={{ x: "-100%" }}
              transition={{ duration: 0.22, ease: "easeOut" }}
              className="relative flex h-full w-72 max-w-[82vw] flex-col border-r border-white/[0.08] shadow-2xl"
            >
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close navigation menu"
                className={cn(
                  "absolute top-4 right-3 z-10 rounded-md p-1.5 text-slate-300 transition-colors hover:bg-white/[0.08] hover:text-[var(--gr-text-inverse)] cursor-pointer",
                  FOCUS_RING_CLASS,
                )}
              >
                <X className="h-[18px] w-[18px]" />
              </button>
              <SidebarContent
                collapsed={false}
                showCollapseToggle={false}
                onNavigate={() => setMobileMenuOpen(false)}
              />
            </motion.aside>
          </div>
        ) : null}
      </AnimatePresence>
    </>
  );
}
