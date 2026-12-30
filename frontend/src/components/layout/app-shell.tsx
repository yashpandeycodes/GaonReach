"use client";

import * as React from "react";
import { usePathname } from "next/navigation";
import { useAppStore } from "@/store/app-store";
import { Sidebar } from "@/components/layout/sidebar";
import { Header } from "@/components/layout/header";
import { BrandLoader } from "@/components/layout/brand-loader";
import { ToastViewport } from "@/components/ui/toast-viewport";
import { cn } from "@/lib/utils";

const SPLASH_KEY = "gaonreach_splash_shown_v1";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const sidebarCollapsed = useAppStore((state) => state.sidebarCollapsed);
  const [showSplash, setShowSplash] = React.useState(false);

  React.useEffect(() => {
    try {
      if (!window.sessionStorage.getItem(SPLASH_KEY)) {
        window.sessionStorage.setItem(SPLASH_KEY, "1");
        setShowSplash(true);
        const timer = window.setTimeout(() => setShowSplash(false), 2000);
        return () => window.clearTimeout(timer);
      }
    } catch {
      // sessionStorage unavailable; skip splash safely
    }
    return undefined;
  }, []);

  const isStandaloneRoute =
    pathname === "/" || pathname === "/login" || pathname === "/signup";
  const isWideMapRoute =
    pathname === "/emergency" ||
    pathname.startsWith("/emergency/") ||
    pathname === "/monsoon" ||
    pathname.startsWith("/monsoon/");

  return (
    <>
      {showSplash ? <BrandLoader message="Mapping last-mile reachability…" /> : null}
      {isStandaloneRoute ? (
        <>
          {children}
          <ToastViewport />
        </>
      ) : (
        <div className="min-h-screen bg-[var(--gr-bg)] text-[var(--gr-text-primary)]">
          <Sidebar />
          <div
            className={cn(
              "flex min-h-screen flex-col transition-[padding] duration-200 ease-out",
              sidebarCollapsed
                ? "lg:pl-[var(--gr-sidebar-collapsed-width)]"
                : "lg:pl-[var(--gr-sidebar-width)]",
            )}
          >
            <Header />
            <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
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
