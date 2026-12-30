"use client";

import { useCallback } from "react";
import { useAppStore } from "@/store/app-store";
import type { NotificationVariant } from "@/lib/types";

interface NotifyOptions {
  title: string;
  message?: string;
  variant?: NotificationVariant;
  durationMs?: number;
}

export function useNotifications() {
  const notifications = useAppStore((state) => state.notifications);
  const addNotification = useAppStore((state) => state.addNotification);
  const dismissNotification = useAppStore((state) => state.dismissNotification);
  const clearNotifications = useAppStore((state) => state.clearNotifications);

  const notify = useCallback(
    ({ title, message, variant = "info", durationMs = 4500 }: NotifyOptions) =>
      addNotification({ title, message, variant, durationMs }),
    [addNotification],
  );

  return {
    notifications,
    notify,
    dismiss: dismissNotification,
    clear: clearNotifications,
  };
}
