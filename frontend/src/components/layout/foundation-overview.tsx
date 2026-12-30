"use client";

import { useRef, useState } from "react";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  BellRing,
  CheckCircle2,
  FolderTree,
  Inbox,
  Loader2,
  Palette,
  SlidersHorizontal,
  Terminal,
  Type,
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
import { cn } from "@/lib/utils";

type StatePreview = "empty" | "loading" | "error";

const FOCUS_RING_CLASS =
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gr-focus-ring)]/70 focus-visible:ring-offset-1";

const PREVIEW_TABS: {
  id: StatePreview;
  label: string;
  icon: typeof Inbox;
}[] = [
  { id: "empty", label: "Empty", icon: Inbox },
  { id: "loading", label: "Loading", icon: Loader2 },
  { id: "error", label: "Error", icon: AlertTriangle },
];

const DESIGN_TOKENS = [
  {
    name: "Deep Forest Green",
    variable: "--gr-forest-800",
    hex: "#0f3d32",
    swatchClass: "bg-[var(--gr-forest-800)]",
  },
  {
    name: "Midnight Navy",
    variable: "--gr-navy-900",
    hex: "#0b1426",
    swatchClass: "bg-[var(--gr-navy-900)]",
  },
  {
    name: "Emerald Accent",
    variable: "--gr-emerald-500",
    hex: "#10b981",
    swatchClass: "bg-[var(--gr-emerald-500)]",
  },
  {
    name: "Workspace Surface",
    variable: "--gr-bg",
    hex: "#f6f8f7",
    swatchClass: "bg-[var(--gr-bg)] border border-[var(--gr-border-strong)]",
  },
  {
    name: "Surface White",
    variable: "--gr-surface",
    hex: "#ffffff",
    swatchClass: "bg-[var(--gr-surface)] border border-[var(--gr-border-strong)]",
  },
] as const;

export function FoundationOverview() {
  const activeRole = useAppStore((state) => state.activeRole);
  const { notify } = useNotifications();
  const [previewState, setPreviewState] = useState<StatePreview>("empty");
  const tabRefs = useRef<Partial<Record<StatePreview, HTMLButtonElement | null>>>({});

  const statusBadgeVariant = (status: "ready" | "scaffolded" | "external") => {
    if (status === "ready") return "emerald" as const;
    if (status === "external") return "navy" as const;
    return "forest" as const;
  };

  const getModuleFooterLabel = (status: "ready" | "scaffolded" | "external") => {
    if (status === "external") return "External Ownership";
    if (status === "ready") return "Implemented";
    return "Directory Scaffolded";
  };

  const handleTabKeyDown = (
    event: React.KeyboardEvent<HTMLButtonElement>,
    currentIndex: number,
  ) => {
    let nextIndex = currentIndex;
    if (event.key === "ArrowRight") {
      nextIndex = (currentIndex + 1) % PREVIEW_TABS.length;
    } else if (event.key === "ArrowLeft") {
      nextIndex = (currentIndex - 1 + PREVIEW_TABS.length) % PREVIEW_TABS.length;
    } else if (event.key === "Home") {
      nextIndex = 0;
    } else if (event.key === "End") {
      nextIndex = PREVIEW_TABS.length - 1;
    } else {
      return;
    }

    event.preventDefault();
    const nextTab = PREVIEW_TABS[nextIndex];
    setPreviewState(nextTab.id);
    tabRefs.current[nextTab.id]?.focus();
  };

  return (
    <div className="space-y-7">
      {/* Page header */}
      <PageHeader
        eyebrow="Phase 0 · Frontend Architecture"
        title="GaonReach Foundation"
        description={APP_META.philosophy}
        className="pb-5"
        actions={
          <>
            <Badge
              variant="emerald"
              className="h-8 rounded-md px-2.5 text-xs font-medium"
            >
              <CheckCircle2 className="h-3.5 w-3.5" />
              TypeScript Strict
            </Badge>
            <Button
              variant="emerald"
              size="sm"
              className={cn("h-8 rounded-md px-3", FOCUS_RING_CLASS)}
              onClick={() =>
                notify({
                  title: "Foundation notification verified",
                  message:
                    "Toast viewport, Framer Motion, and Zustand store are connected.",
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

      {/* Analytical hero & runtime configuration summary */}
      <motion.section
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.22, ease: "easeOut" }}
        className="relative overflow-hidden rounded-xl border border-[var(--gr-emerald-500)]/25 bg-[linear-gradient(135deg,var(--gr-navy-700)_0%,var(--gr-forest-800)_55%,var(--gr-forest-700)_100%)] text-[var(--gr-text-inverse)] shadow-[var(--gr-shadow-md)]"
      >
        {/* Subtle geospatial coordinate grid texture */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 opacity-60"
          style={{
            backgroundImage:
              "linear-gradient(to right, rgba(52, 211, 153, 0.06) 1px, transparent 1px), linear-gradient(to bottom, rgba(52, 211, 153, 0.06) 1px, transparent 1px)",
            backgroundSize: "32px 32px",
          }}
        />
        <div className="relative grid gap-6 p-5 sm:p-6 lg:grid-cols-12 lg:items-center lg:gap-8 lg:p-7">
          <div className="space-y-3 lg:col-span-7 xl:col-span-8">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-md border border-[var(--gr-emerald-400)]/30 bg-[var(--gr-emerald-500)]/12 px-2.5 py-1 text-[11px] font-semibold tracking-wide text-[var(--gr-emerald-100)]">
                <span
                  aria-hidden="true"
                  className="h-1.5 w-1.5 rounded-full bg-[var(--gr-emerald-400)]"
                />
                Active Context: {ROLE_LABELS[activeRole].label}
              </span>
            </div>

            <div className="space-y-2">
              <h2 className="font-display text-xl font-bold leading-[var(--gr-leading-tight)] tracking-tight text-white sm:text-2xl lg:text-[26px]">
                {APP_META.tagline}
              </h2>
              <p className="max-w-2xl text-sm leading-relaxed text-slate-300/95">
                {ROLE_LABELS[activeRole].description} This workspace establishes
                the reusable layout shell, design tokens, Axios API client, and
                Zustand state foundation prior to dashboard development.
              </p>
            </div>
          </div>

          {/* Runtime configuration panel */}
          <div className="rounded-lg border border-white/[0.1] bg-[var(--gr-navy-950)]/45 lg:col-span-5 xl:col-span-4">
            <div className="flex items-center gap-2 border-b border-white/[0.08] px-4 py-2.5">
              <Terminal className="h-3.5 w-3.5 text-[var(--gr-emerald-400)]" />
              <span className="text-[11px] font-semibold uppercase tracking-[0.12em] text-slate-300">
                Runtime Configuration
              </span>
            </div>

            <dl className="grid grid-cols-2 divide-x divide-white/[0.08]">
              <div className="px-4 py-3">
                <dt className="text-[10.5px] font-medium uppercase tracking-wider text-slate-400">
                  API Mode
                </dt>
                <dd className="mt-1 flex items-center gap-1.5 text-sm font-semibold text-white">
                  <span
                    aria-hidden="true"
                    className={cn(
                      "h-1.5 w-1.5 shrink-0 rounded-full",
                      API_CONFIG.useMockData
                        ? "bg-amber-400"
                        : "bg-[var(--gr-emerald-400)]",
                    )}
                  />
                  <span>{API_CONFIG.useMockData ? "Mock Ready" : "Live API"}</span>
                </dd>
              </div>
              <div className="px-4 py-3">
                <dt className="text-[10.5px] font-medium uppercase tracking-wider text-slate-400">
                  Environment
                </dt>
                <dd className="mt-1 text-sm font-semibold capitalize text-white">
                  {API_CONFIG.environment}
                </dd>
              </div>
            </dl>

            <div className="border-t border-white/[0.08] px-4 py-3">
              <dt className="text-[10.5px] font-medium uppercase tracking-wider text-slate-400">
                Configured Base URL
              </dt>
              <dd
                className="mt-1 truncate font-mono text-xs text-[var(--gr-emerald-400)]"
                title={API_CONFIG.baseURL}
              >
                {API_CONFIG.baseURL}
              </dd>
            </div>
          </div>
        </div>
      </motion.section>

      {/* Modular architecture status */}
      <section className="space-y-4">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <FolderTree className="h-4 w-4 text-[var(--gr-forest-700)]" />
              <h2 className="font-display text-[var(--gr-text-section)] font-bold leading-[var(--gr-leading-snug)] tracking-tight text-[var(--gr-navy-900)]">
                Modular Architecture Status
              </h2>
              <span className="rounded-full border border-[var(--gr-border)] bg-[var(--gr-surface-muted)] px-2 py-0.5 text-[11px] font-medium text-[var(--gr-text-secondary)]">
                {FOUNDATION_MODULES.length} modules
              </span>
            </div>
            <p className="text-xs text-[var(--gr-text-muted)]">
              Directory boundaries reserved for upcoming phases and team ownership.
            </p>
          </div>
          <span className="text-xs font-medium text-[var(--gr-text-secondary)]">
            Scoped strictly to Member 1 frontend ownership
          </span>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {FOUNDATION_MODULES.map((mod, index) => (
            <motion.div
              key={mod.id}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.18, delay: index * 0.03 }}
              className="h-full"
            >
              <Card className="flex h-full flex-col border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)] transition-colors duration-150 hover:border-[var(--gr-border-strong)] hover:shadow-[var(--gr-shadow-sm)]">
                <CardHeader className="pb-2.5">
                  <div className="flex items-start justify-between gap-2">
                    <CardTitle className="text-[15px] font-semibold text-[var(--gr-navy-900)]">
                      {mod.name}
                    </CardTitle>
                    <Badge
                      variant={statusBadgeVariant(mod.status)}
                      className="shrink-0 rounded-md px-2 py-0.5 text-[10.5px] font-semibold"
                    >
                      {mod.status === "external" ? "Member 4" : "Scaffolded"}
                    </Badge>
                  </div>
                  <div className="pt-0.5">
                    <code className="inline-block rounded border border-[var(--gr-border)] bg-[var(--gr-surface-muted)] px-2 py-0.5 font-mono text-[11px] text-[var(--gr-forest-800)]">
                      {mod.directory}
                    </code>
                  </div>
                </CardHeader>
                <CardContent className="flex-1 pt-0 pb-4">
                  <CardDescription className="text-[13px] leading-relaxed text-[var(--gr-text-secondary)]">
                    {mod.description}
                  </CardDescription>
                </CardContent>
                <div className="mt-auto flex items-center justify-between border-t border-[var(--gr-border)]/75 bg-[var(--gr-bg)]/55 px-5 py-2.5 text-[11px] text-[var(--gr-text-muted)]">
                  <span>
                    Context:{" "}
                    <span className="font-semibold text-[var(--gr-text-secondary)]">
                      {ROLE_LABELS[mod.role].shortLabel}
                    </span>
                  </span>
                  <span className="font-medium text-[var(--gr-text-secondary)]">
                    {getModuleFooterLabel(mod.status)}
                  </span>
                </div>
              </Card>
            </motion.div>
          ))}
        </div>
      </section>

      {/* Reusable UI states preview & design system reference */}
      <section className="grid gap-5 lg:grid-cols-12">
        {/* UI Component Preview */}
        <Card className="flex flex-col border-[var(--gr-border)] shadow-[var(--gr-shadow-xs)] lg:col-span-7">
          <CardHeader className="flex flex-col gap-3.5 border-b border-[var(--gr-border)]/80 pb-4 sm:flex-row sm:items-start sm:justify-between">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <SlidersHorizontal className="h-4 w-4 shrink-0 text-[var(--gr-forest-700)]" />
                <CardTitle className="text-[15px] font-semibold text-[var(--gr-navy-900)]">
                  Reusable UI State Components
                </CardTitle>
              </div>
              <CardDescription className="text-xs leading-relaxed text-[var(--gr-text-muted)]">
                Switch tabs to inspect standardized empty, loading, and error states before feature integration.
              </CardDescription>
            </div>

            <div
              role="tablist"
              aria-label="Preview UI state"
              className="inline-flex h-9 w-full shrink-0 items-center rounded-lg border border-[var(--gr-border)] bg-[var(--gr-surface-muted)] p-0.5 sm:w-auto"
            >
              {PREVIEW_TABS.map((tab, index) => {
                const Icon = tab.icon;
                const active = previewState === tab.id;
                return (
                  <button
                    key={tab.id}
                    ref={(el) => {
                      tabRefs.current[tab.id] = el;
                    }}
                    id={`state-tab-${tab.id}`}
                    role="tab"
                    type="button"
                    aria-selected={active}
                    aria-controls={`state-panel-${tab.id}`}
                    tabIndex={active ? 0 : -1}
                    onClick={() => setPreviewState(tab.id)}
                    onKeyDown={(e) => handleTabKeyDown(e, index)}
                    className={cn(
                      "inline-flex h-full flex-1 items-center justify-center gap-1.5 rounded-md px-2.5 text-xs font-semibold transition-colors duration-150 cursor-pointer sm:flex-none",
                      FOCUS_RING_CLASS,
                      active
                        ? "bg-[var(--gr-surface)] text-[var(--gr-forest-800)] shadow-[var(--gr-shadow-xs)] ring-1 ring-inset ring-[var(--gr-border)]"
                        : "text-[var(--gr-text-muted)] hover:text-[var(--gr-navy-900)]",
                    )}
                  >
                    <Icon
                      aria-hidden="true"
                      className={cn(
                        "h-3.5 w-3.5 shrink-0",
                        active && tab.id === "loading" && "animate-spin text-[var(--gr-emerald-600)]",
                        active && tab.id === "error" && "text-[var(--gr-danger-fg)]",
                        active && tab.id === "empty" && "text-[var(--gr-forest-700)]",
                      )}
                    />
                    {tab.label}
                  </button>
                );
              })}
            </div>
          </CardHeader>

          <CardContent className="flex flex-1 flex-col pt-5">
            <div
              id={`state-panel-${previewState}`}
              role="tabpanel"
              aria-labelledby={`state-tab-${previewState}`}
              tabIndex={0}
              className={cn(
                "flex flex-1 items-center justify-center rounded-lg border p-4 transition-colors duration-150 sm:p-5",
                FOCUS_RING_CLASS,
                previewState === "error"
                  ? "border-[var(--gr-danger-border)]/80 bg-[var(--gr-danger-bg)]/25"
                  : previewState === "loading"
                    ? "border-[var(--gr-emerald-500)]/25 bg-[var(--gr-emerald-50)]/30"
                    : "border-[var(--gr-border)] bg-[var(--gr-bg)]/65",
              )}
            >
              <div className="w-full">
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
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Design System Tokens */}
        <Card className="flex flex-col border-[var(--gr-border)] shadow-[var(--gr-shadow-xs)] lg:col-span-5">
          <CardHeader className="border-b border-[var(--gr-border)]/80 pb-4">
            <div className="flex items-center gap-2">
              <Palette className="h-4 w-4 shrink-0 text-[var(--gr-emerald-600)]" />
              <CardTitle className="text-[15px] font-semibold text-[var(--gr-navy-900)]">
                Design System Tokens
              </CardTitle>
            </div>
            <CardDescription className="text-xs leading-relaxed text-[var(--gr-text-muted)]">
              Core geospatial palette sourced directly from{" "}
              <code className="rounded bg-[var(--gr-surface-muted)] px-1 py-0.5 font-mono text-[11px] text-[var(--gr-forest-800)]">
                src/styles/tokens.css
              </code>
              .
            </CardDescription>
          </CardHeader>

          <CardContent className="flex flex-1 flex-col gap-4 pt-4">
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-1">
              {DESIGN_TOKENS.map((token) => (
                <div
                  key={token.variable}
                  className="flex items-center justify-between gap-3 rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)]/45 px-3 py-2"
                >
                  <div className="flex min-w-0 items-center gap-2.5">
                    <span
                      aria-hidden="true"
                      className={cn("h-6 w-6 shrink-0 rounded-md shadow-xs", token.swatchClass)}
                    />
                    <div className="min-w-0">
                      <p className="truncate text-xs font-semibold text-[var(--gr-navy-900)]">
                        {token.name}
                      </p>
                      <p className="truncate font-mono text-[10.5px] text-[var(--gr-text-muted)]">
                        {token.variable}
                      </p>
                    </div>
                  </div>
                  <span className="shrink-0 rounded border border-[var(--gr-border)] bg-[var(--gr-surface)] px-1.5 py-0.5 font-mono text-[11px] font-medium text-[var(--gr-text-secondary)]">
                    {token.hex}
                  </span>
                </div>
              ))}
            </div>

            {/* Typography specimen */}
            <div className="mt-auto rounded-lg border border-[var(--gr-border)] bg-[var(--gr-surface-muted)]/60 p-3.5">
              <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--gr-text-secondary)]">
                <Type className="h-3.5 w-3.5 shrink-0 text-[var(--gr-emerald-600)]" />
                Typography Scale
              </div>
              <div className="mt-2.5 space-y-2">
                <div className="flex items-baseline justify-between gap-2">
                  <span className="font-display text-base font-bold tracking-tight text-[var(--gr-navy-900)]">
                    Manrope Display
                  </span>
                  <span className="shrink-0 font-mono text-[10px] text-[var(--gr-text-muted)]">
                    700 / headings
                  </span>
                </div>
                <div className="flex items-baseline justify-between gap-2 border-t border-[var(--gr-border)]/70 pt-1.5">
                  <span className="font-sans text-xs text-[var(--gr-text-secondary)]">
                    Inter UI &amp; Body
                  </span>
                  <span className="shrink-0 font-mono text-[10px] text-[var(--gr-text-muted)]">
                    400–500 / body
                  </span>
                </div>
                <div className="flex items-baseline justify-between gap-2 border-t border-[var(--gr-border)]/70 pt-1.5">
                  <code className="font-mono text-[11px] text-[var(--gr-forest-800)]">
                    --gr-emerald-500
                  </code>
                  <span className="shrink-0 font-mono text-[10px] text-[var(--gr-text-muted)]">
                    400 / technical
                  </span>
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      </section>
    </div>
  );
}
