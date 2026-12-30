"use client";

import * as React from "react";
import { usePathname } from "next/navigation";
import { useAppStore } from "@/store/app-store";
import { Sidebar } from "@/components/layout/sidebar";
import { Header } from "@/components/layout/header";
import { ToastViewport } from "@/components/ui/toast-viewport";
import { cn } from "@/lib/utils";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const sidebarCollapsed = useAppStore((state) => state.sidebarCollapsed);
  const isStandaloneRoute =
    pathname === "/" || pathname === "/login" || pathname === "/signup";
  const isWideMapRoute =
    pathname === "/emergency" ||
    pathname.startsWith("/emergency/") ||
    pathname === "/monsoon" ||
    pathname.startsWith("/monsoon/");

  if (isStandaloneRoute) {
    return (
      <>
        {children}
        <ToastViewport />
      </>
    );
  }

  return (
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
            <span>GaonReach Frontend Foundation · Decision-support platform</span>
            <span>Not a substitute for official emergency dispatch or field verification.</span>
          </div>
        </footer>
      </div>
      <ToastViewport />
    </div>
  );
}
