"use client";

import * as React from "react";
import { useAppStore } from "@/store/app-store";
import { Sidebar } from "@/components/layout/sidebar";
import { Header } from "@/components/layout/header";
import { ToastViewport } from "@/components/ui/toast-viewport";
import { cn } from "@/lib/utils";

export function AppShell({ children }: { children: React.ReactNode }) {
  const sidebarCollapsed = useAppStore((state) => state.sidebarCollapsed);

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
          <div className="mx-auto w-full max-w-6xl">{children}</div>
        </main>
        <footer className="border-t border-[var(--gr-border)] bg-white/70 px-4 py-4 text-xs text-[var(--gr-text-muted)] sm:px-6 lg:px-8">
          <div className="mx-auto flex w-full max-w-6xl flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
            <span>GaonReach Frontend Foundation · Decision-support platform</span>
            <span>Not a substitute for official emergency dispatch or field verification.</span>
          </div>
        </footer>
      </div>
      <ToastViewport />
    </div>
  );
}
