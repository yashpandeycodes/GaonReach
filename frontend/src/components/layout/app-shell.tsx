"use client";

import * as React from "react";
import { usePathname } from "next/navigation";
import { useAppStore } from "@/store/app-store";
import { Sidebar } from "@/components/layout/sidebar";
import { Header } from "@/components/layout/header";
import { BrandLoader } from "@/components/layout/brand-loader";
import { ToastViewport } from "@/components/ui/toast-viewport";
import { cn } from "@/lib/utils";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const sidebarCollapsed = useAppStore((state) => state.sidebarCollapsed);
  // Show the animated brand loader for 2s on every full page load / reload.
  const [showSplash, setShowSplash] = React.useState(true);

  React.useEffect(() => {
    const timer = window.setTimeout(() => setShowSplash(false), 2000);
    return () => window.clearTimeout(timer);
  }, []);

  const isStandaloneRoute =
    pathname === "/" || pathname === "/login" || pathname === "/signup";
  const isWideMapRoute =
    pathname === "/emergency" ||
    pathname.startsWith("/emergency/") ||
    pathname === "/monsoon" ||
    pathname.startsWith("/monsoon/") ||
    pathname === "/live-map" ||
    pathname.startsWith("/live-map/");

  return (
    <>
      {showSplash ? <BrandLoader message="Mapping last-mile reachability…" /> : null}
      {isStandaloneRoute ? (
        <>
          {children}
          <ToastViewport />
        </>
      ) : (
        <div className="min-h-screen overflow-x-clip bg-[var(--gr-bg)] text-[var(--gr-text-primary)]">
          <Sidebar />
          <div
            className={cn(
              "flex min-h-screen min-w-0 flex-col transition-[padding] duration-200 ease-out",
              sidebarCollapsed
                ? "lg:pl-[var(--gr-sidebar-collapsed-width)]"
                : "lg:pl-[var(--gr-sidebar-width)]",
            )}
          >
            <Header />
            <main className="min-w-0 flex-1 overflow-x-clip px-3 py-4 sm:px-6 sm:py-6 lg:px-8">
              <div className={cn("mx-auto w-full", isWideMapRoute ? "max-w-[1600px]" : "max-w-6xl")}>
                {children}
              </div>
            </main>
            <footer className="border-t border-[var(--gr-border)] bg-white/70 px-4 py-4 text-xs text-[var(--gr-text-muted)] sm:px-6 lg:px-8">
              <div
                className={cn(
                  "mx-auto flex w-full flex-col gap-1 sm:flex-row sm:items-center sm:justify-between",
                  isWideMapRoute ? "max-w-[1600px]" : "max-w-6xl",
                )}
              >
                <span>GaonReach · Rural Last-Mile Reachability &amp; Emergency Intelligence</span>
                <span>Decision-support platform — confirm critical routes with local field checks.</span>
              </div>
            </footer>
          </div>
          <ToastViewport />
        </div>
      )}
    </>
  );
}
