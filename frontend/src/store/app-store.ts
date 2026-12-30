"use client";

import { create } from "zustand";
import type { NotificationItem, UserRole } from "@/lib/types";
import { createClientId } from "@/lib/utils";

interface AppState {
  // Navigation layout state
  sidebarCollapsed: boolean;
  mobileMenuOpen: boolean;

  // Active workspace context
  activeRole: UserRole;
  activeVillageName: string;

  // Global notifications
  notifications: NotificationItem[];

  // Actions
  toggleSidebar: () => void;
  setSidebarCollapsed: (collapsed: boolean) => void;
  setMobileMenuOpen: (open: boolean) => void;
  setActiveRole: (role: UserRole) => void;
  setActiveVillageName: (name: string) => void;
  addNotification: (notification: Omit<NotificationItem, "id">) => string;
  dismissNotification: (id: string) => void;
  clearNotifications: () => void;
}

export const useAppStore = create<AppState>((set) => ({
  sidebarCollapsed: false,
  mobileMenuOpen: false,
  activeRole: "emergency",
  activeVillageName: "Anandapur Demo Village",
  notifications: [],

  toggleSidebar: () =>
    set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),

  setSidebarCollapsed: (collapsed) => set({ sidebarCollapsed: collapsed }),

  setMobileMenuOpen: (open) => set({ mobileMenuOpen: open }),

  setActiveRole: (role) => set({ activeRole: role }),

  setActiveVillageName: (name) => set({ activeVillageName: name }),

  addNotification: (notification) => {
    const id = createClientId("toast");
    set((state) => ({
      notifications: [
        ...state.notifications.slice(-4),
        { ...notification, id },
      ],
    }));
    return id;
  },

  dismissNotification: (id) =>
    set((state) => ({
      notifications: state.notifications.filter((item) => item.id !== id),
    })),

  clearNotifications: () => set({ notifications: [] }),
}));
