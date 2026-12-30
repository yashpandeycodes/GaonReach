export type UserRole = "citizen" | "emergency" | "admin";

export type NotificationVariant = "info" | "success" | "warning" | "error";

export interface NotificationItem {
  id: string;
  title: string;
  message?: string;
  variant: NotificationVariant;
  durationMs?: number;
}

export interface NavigationItem {
  id: string;
  label: string;
  href: string;
  icon: "home" | "file-warning" | "route" | "shield-check" | "bar-chart" | "cloud-rain";
  description: string;
  badge?: string;
  planned?: boolean;
}

export interface ApiErrorShape {
  message: string;
  status?: number;
  code?: string;
  details?: unknown;
}

export interface FoundationModuleSummary {
  id: string;
  name: string;
  directory: string;
  role: UserRole;
  status: "ready" | "scaffolded" | "external";
  description: string;
}
