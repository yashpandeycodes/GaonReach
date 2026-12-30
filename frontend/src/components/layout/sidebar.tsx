"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { AnimatePresence, motion } from "framer-motion";
import {
  BarChart3,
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
    <div className="flex h-full flex-col bg-gradient-to-b from-[var(--gr-navy-900)] via-[var(--gr-navy-900)] to-[var(--gr-forest-950)] text-slate-200">
      <div
        className={cn(
          "flex h-16 shrink-0 items-center border-b border-white/10 px-4",
          collapsed ? "justify-center" : "justify-between",
        )}
      >
        <Link href="/" className="focus:outline-none" onClick={onNavigate}>
          <BrandLogo collapsed={collapsed} tone="light" />
        </Link>
        {showCollapseToggle && !collapsed ? (
          <button
            type="button"
            onClick={toggleSidebar}
            aria-label="Collapse sidebar"
            className="rounded-md p-1.5 text-slate-400 transition-colors hover:bg-white/10 hover:text-white cursor-pointer"
          >
            <PanelLeftClose className="h-4 w-4" />
          </button>
        ) : null}
      </div>

      {showCollapseToggle && collapsed ? (
        <div className="flex justify-center pt-3">
          <button
            type="button"
            onClick={toggleSidebar}
            aria-label="Expand sidebar"
            className="rounded-md p-1.5 text-slate-400 transition-colors hover:bg-white/10 hover:text-white cursor-pointer"
          >
            <PanelLeftOpen className="h-4 w-4" />
          </button>
        </div>
      ) : null}

      <nav aria-label="Primary navigation" className="flex-1 overflow-y-auto px-3 py-5">
        {!collapsed ? (
          <p className="mb-2.5 px-2.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-400">
            Workspace Modules
          </p>
        ) : null}
        <ul className="space-y-1">
          {PRIMARY_NAVIGATION.map((item) => {
            const Icon = ICON_MAP[item.icon];
            const isActive = !item.planned && pathname === item.href;

            return (
              <li key={item.id}>
                <Link
                  href={item.href}
                  onClick={(e) => handleNavClick(item, e)}
                  title={collapsed ? item.label : undefined}
                  className={cn(
                    "group flex items-center rounded-lg px-2.5 py-2.5 text-sm font-medium transition-all duration-150",
                    collapsed ? "justify-center" : "justify-between",
                    isActive
                      ? "bg-[var(--gr-emerald-600)]/20 text-white ring-1 ring-inset ring-emerald-400/30"
                      : "text-slate-300 hover:bg-white/8 hover:text-white",
                  )}
                >
                  <span className="flex items-center gap-3 min-w-0">
                    <Icon
                      className={cn(
                        "h-4.5 w-4.5 shrink-0 transition-colors",
                        isActive
                          ? "text-[var(--gr-emerald-400)]"
                          : "text-slate-400 group-hover:text-emerald-300",
                      )}
                    />
                    {!collapsed ? (
                      <span className="truncate">{item.label}</span>
                    ) : null}
                  </span>
                  {!collapsed && item.badge ? (
                    <span className="ml-2 rounded-full bg-white/8 px-2 py-0.5 text-[10px] font-medium text-slate-300">
                      {item.badge}
                    </span>
                  ) : null}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>

      <div className="border-t border-white/10 p-4">
        {!collapsed ? (
          <div className="rounded-lg border border-emerald-400/15 bg-white/5 p-3">
            <div className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-[var(--gr-emerald-400)]" />
              <span className="text-xs font-semibold text-white">Phase 0 Foundation</span>
            </div>
            <p className="mt-1 text-[11px] leading-relaxed text-slate-400">
              API layer configured for mock mode until shared backend contracts arrive.
            </p>
          </div>
        ) : (
          <div className="flex justify-center" title="Phase 0 Foundation">
            <span className="h-2.5 w-2.5 rounded-full bg-[var(--gr-emerald-400)]" />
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
          "hidden lg:fixed lg:inset-y-0 lg:left-0 lg:z-30 lg:block transition-[width] duration-200 ease-out border-r border-white/10",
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
              className="fixed inset-0 bg-[var(--gr-navy-950)]/60 backdrop-blur-[2px]"
              onClick={() => setMobileMenuOpen(false)}
              aria-hidden="true"
            />
            <motion.aside
              initial={{ x: "-100%" }}
              animate={{ x: 0 }}
              exit={{ x: "-100%" }}
              transition={{ duration: 0.22, ease: "easeOut" }}
              className="relative flex h-full w-72 max-w-[82vw] flex-col shadow-2xl"
              aria-label="Mobile navigation"
            >
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close navigation menu"
                className="absolute top-4 right-3 z-10 rounded-md p-1.5 text-slate-300 hover:bg-white/10 hover:text-white cursor-pointer"
              >
                <X className="h-4.5 w-4.5" />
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
