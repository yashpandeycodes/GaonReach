"use client";

import { useEffect } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { AlertCircle, CheckCircle2, Info, TriangleAlert, X } from "lucide-react";
import { useAppStore } from "@/store/app-store";
import type { NotificationItem, NotificationVariant } from "@/lib/types";
import { cn } from "@/lib/utils";

const VARIANT_STYLES: Record<
  NotificationVariant,
  { container: string; icon: typeof Info; iconColor: string }
> = {
  info: {
    container: "border-[var(--gr-info-border)] bg-white",
    icon: Info,
    iconColor: "text-[var(--gr-info-fg)]",
  },
  success: {
    container: "border-emerald-200 bg-white",
    icon: CheckCircle2,
    iconColor: "text-[var(--gr-emerald-600)]",
  },
  warning: {
    container: "border-[var(--gr-warning-border)] bg-white",
    icon: TriangleAlert,
    iconColor: "text-[var(--gr-warning-fg)]",
  },
  error: {
    container: "border-[var(--gr-danger-border)] bg-white",
    icon: AlertCircle,
    iconColor: "text-[var(--gr-danger-fg)]",
  },
};

function ToastCard({
  item,
  onDismiss,
}: {
  item: NotificationItem;
  onDismiss: (id: string) => void;
}) {
  const style = VARIANT_STYLES[item.variant];
  const Icon = style.icon;

  useEffect(() => {
    const duration = item.durationMs ?? 4500;
    if (duration <= 0) return;

    const timer = window.setTimeout(() => onDismiss(item.id), duration);
    return () => window.clearTimeout(timer);
  }, [item.durationMs, item.id, onDismiss]);

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 12, scale: 0.98 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, y: 8, scale: 0.98 }}
      transition={{ duration: 0.18, ease: "easeOut" }}
      role="status"
      aria-live="polite"
      className={cn(
        "pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-xl border p-3.5 shadow-[var(--gr-shadow-lg)]",
        style.container,
      )}
    >
      <Icon className={cn("mt-0.5 h-4 w-4 shrink-0", style.iconColor)} />
      <div className="min-w-0 flex-1">
        <p className="text-sm font-semibold text-[var(--gr-text-primary)]">{item.title}</p>
        {item.message ? (
          <p className="mt-0.5 text-xs leading-relaxed text-[var(--gr-text-secondary)]">
            {item.message}
          </p>
        ) : null}
      </div>
      <button
        type="button"
        onClick={() => onDismiss(item.id)}
        aria-label="Dismiss notification"
        className="rounded-md p-1 text-[var(--gr-text-muted)] transition-colors hover:bg-[var(--gr-surface-muted)] hover:text-[var(--gr-text-primary)] cursor-pointer"
      >
        <X className="h-3.5 w-3.5" />
      </button>
    </motion.div>
  );
}

export function ToastViewport() {
  const notifications = useAppStore((state) => state.notifications);
  const dismissNotification = useAppStore((state) => state.dismissNotification);

  return (
    <div
      aria-label="Notifications"
      className="pointer-events-none fixed right-4 bottom-4 z-50 flex flex-col gap-2.5 sm:right-6 sm:bottom-6"
    >
      <AnimatePresence mode="popLayout">
        {notifications.map((item) => (
          <ToastCard
            key={item.id}
            item={item}
            onDismiss={dismissNotification}
          />
        ))}
      </AnimatePresence>
    </div>
  );
}
