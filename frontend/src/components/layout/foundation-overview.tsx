"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import {
  BellRing,
  CheckCircle2,
  FolderTree,
  Layers,
  Shield,
  SlidersHorizontal,
} from "lucide-react";
import { APP_META, ROLE_LABELS } from "@/lib/constants";
import { FOUNDATION_MODULES } from "@/lib/mock-data";
import { useAppStore } from "@/store/app-store";
import { useNotifications } from "@/hooks/use-notifications";
import { API_CONFIG } from "@/services/api-client";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { LoadingState } from "@/components/ui/loading-state";

type StatePreview = "empty" | "loading" | "error";

export function FoundationOverview() {
  const activeRole = useAppStore((state) => state.activeRole);
  const { notify } = useNotifications();
  const [previewState, setPreviewState] = useState<StatePreview>("empty");

  const statusBadgeVariant = (status: "ready" | "scaffolded" | "external") => {
    if (status === "ready") return "emerald" as const;
    if (status === "external") return "navy" as const;
    return "forest" as const;
  };

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Phase 0 · Frontend Architecture"
        title="GaonReach Foundation"
        description={APP_META.philosophy}
        actions={
          <>
            <Badge variant="emerald">
              <CheckCircle2 className="h-3.5 w-3.5" />
              TypeScript Strict
            </Badge>
            <Button
              variant="emerald"
              size="sm"
              onClick={() =>
                notify({
                  title: "Foundation notification verified",
                  message: "Toast viewport, Framer Motion, and Zustand store are connected.",
                  variant: "success",
                })
              }
            >
              <BellRing className="h-3.5 w-3.5" />
              Test Notification
            </Button>
          </>
        }
      />

      {/* Restrained identity & environment summary banner */}
      <motion.section
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.25, ease: "easeOut" }}
        className="relative overflow-hidden rounded-2xl border border-[var(--gr-forest-800)]/20 bg-gradient-to-br from-[var(--gr-navy-900)] via-[var(--gr-forest-900)] to-[var(--gr-forest-800)] p-6 text-white shadow-[var(--gr-shadow-md)] sm:p-8"
      >
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 opacity-20"
          style={{
            backgroundImage:
              "radial-gradient(rgba(52, 211, 153, 0.55) 1px, transparent 1px)",
            backgroundSize: "24px 24px",
          }}
        />
        <div className="relative grid gap-6 lg:grid-cols-3 lg:items-center">
          <div className="space-y-2 lg:col-span-2">
            <Badge
              variant="emerald"
              className="border-emerald-400/30 bg-emerald-400/15 text-emerald-200"
            >
              Active Context: {ROLE_LABELS[activeRole].label}
            </Badge>
            <h2 className="text-xl font-bold tracking-tight sm:text-2xl">
              {APP_META.tagline}
            </h2>
            <p className="max-w-2xl text-sm leading-relaxed text-slate-300">
              {ROLE_LABELS[activeRole].description} This workspace establishes the
              reusable layout shell, design tokens, Axios API client, and Zustand
              state foundation prior to dashboard development.
            </p>
          </div>
          <div className="grid grid-cols-2 gap-3 rounded-xl border border-white/10 bg-white/5 p-4 backdrop-blur-xs">
            <div>
              <p className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                API Mode
              </p>
              <p className="mt-1 text-sm font-semibold text-white">
                {API_CONFIG.useMockData ? "Mock Ready" : "Live API"}
              </p>
            </div>
            <div>
              <p className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                Environment
              </p>
              <p className="mt-1 text-sm font-semibold capitalize text-white">
                {API_CONFIG.environment}
              </p>
            </div>
            <div className="col-span-2 border-t border-white/10 pt-2.5">
              <p className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                Configured Base URL
              </p>
              <p className="mt-0.5 truncate font-mono text-xs text-emerald-300">
                {API_CONFIG.baseURL}
              </p>
            </div>
          </div>
        </div>
      </motion.section>

      {/* Module ownership & folder readiness */}
      <section className="space-y-4">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <FolderTree className="h-4.5 w-4.5 text-[var(--gr-forest-700)]" />
            <h2 className="text-lg font-semibold tracking-tight text-[var(--gr-navy-900)]">
              Modular Architecture Status
            </h2>
          </div>
          <span className="text-xs text-[var(--gr-text-muted)]">
            Scoped strictly to Member 1 frontend ownership
          </span>
        </div>

        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {FOUNDATION_MODULES.map((mod, index) => (
            <motion.div
              key={mod.id}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.2, delay: index * 0.03 }}
            >
              <Card className="h-full hover:shadow-[var(--gr-shadow-md)]">
                <CardHeader className="pb-2">
                  <div className="flex items-start justify-between gap-2">
                    <CardTitle>{mod.name}</CardTitle>
                    <Badge variant={statusBadgeVariant(mod.status)}>
                      {mod.status === "external" ? "Member 4" : "Scaffolded"}
                    </Badge>
                  </div>
                  <p className="font-mono text-[11px] text-[var(--gr-emerald-600)]">
                    {mod.directory}
                  </p>
                </CardHeader>
                <CardContent>
                  <CardDescription>{mod.description}</CardDescription>
                </CardContent>
              </Card>
            </motion.div>
          ))}
        </div>
      </section>

      {/* Reusable feedback states preview */}
      <section className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="flex items-center gap-2">
                <SlidersHorizontal className="h-4 w-4 text-[var(--gr-forest-700)]" />
                <CardTitle>Reusable UI State Components</CardTitle>
              </div>
              <CardDescription className="mt-1">
                Verify standardized loading, empty, and error states before feature integration.
              </CardDescription>
            </div>
            <div className="flex items-center gap-1.5 rounded-lg border border-[var(--gr-border)] bg-[var(--gr-surface-muted)] p-1">
              {(["empty", "loading", "error"] as StatePreview[]).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  onClick={() => setPreviewState(mode)}
                  className={`rounded-md px-2.5 py-1 text-xs font-semibold capitalize transition-colors cursor-pointer ${
                    previewState === mode
                      ? "bg-white text-[var(--gr-forest-900)] shadow-xs"
                      : "text-[var(--gr-text-muted)] hover:text-[var(--gr-text-primary)]"
                  }`}
                >
                  {mode}
                </button>
              ))}
            </div>
          </CardHeader>
          <CardContent className="pt-2">
            {previewState === "empty" ? (
              <EmptyState
                title="No road reports loaded"
                description="Dashboards are intentionally not built in Phase 0. Connect Member 2's API contracts in subsequent phases."
                actionLabel="Show notification"
                onAction={() =>
                  notify({
                    title: "Empty-state action triggered",
                    message: "Reusable CTA callback is functioning as expected.",
                    variant: "info",
                  })
                }
              />
            ) : previewState === "loading" ? (
              <LoadingState
                variant="skeleton"
                label="Loading sample road intelligence card"
              />
            ) : (
              <ErrorState
                title="Sample API error state"
                message="Normalized errors from the Axios client render cleanly with a retry handler."
                onRetry={() => {
                  setPreviewState("empty");
                  notify({
                    title: "Retry triggered",
                    message: "Reset preview back to idle empty state.",
                    variant: "warning",
                  });
                }}
              />
            )}
          </CardContent>
        </Card>

        <Card className="bg-geo-grid">
          <CardHeader>
            <div className="flex items-center gap-2">
              <Shield className="h-4 w-4 text-[var(--gr-emerald-600)]" />
              <CardTitle>Design System Tokens</CardTitle>
            </div>
            <CardDescription>
              Core geospatial palette configured in `src/styles/tokens.css`.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {[
              { name: "Deep Forest Green", hex: "#0f3d32", swatch: "bg-[var(--gr-forest-800)]" },
              { name: "Dark Navy", hex: "#0b1426", swatch: "bg-[var(--gr-navy-900)]" },
              { name: "Emerald Accent", hex: "#10b981", swatch: "bg-[var(--gr-emerald-500)]" },
              { name: "Surface White", hex: "#ffffff", swatch: "bg-white border border-[var(--gr-border-strong)]" },
            ].map((token) => (
              <div
                key={token.name}
                className="flex items-center justify-between rounded-lg border border-[var(--gr-border)] bg-white px-3 py-2"
              >
                <div className="flex items-center gap-2.5">
                  <span className={`h-5 w-5 rounded-md ${token.swatch}`} />
                  <span className="text-xs font-semibold text-[var(--gr-text-primary)]">
                    {token.name}
                  </span>
                </div>
                <span className="font-mono text-[11px] text-[var(--gr-text-muted)]">
                  {token.hex}
                </span>
              </div>
            ))}
            <div className="flex items-center gap-2 pt-2 text-[11px] text-[var(--gr-text-secondary)]">
              <Layers className="h-3.5 w-3.5 text-[var(--gr-emerald-600)]" />
              Typography: <span className="font-semibold">Manrope / Inter</span>
            </div>
          </CardContent>
        </Card>
      </section>
    </div>
  );
}
