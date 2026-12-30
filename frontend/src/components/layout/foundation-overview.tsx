"use client";

import Link from "next/link";
import {
  Activity,
  Ambulance,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  CloudRain,
  FilePlus2,
  MapPin,
  ShieldCheck,
  Users,
} from "lucide-react";
import { DEMO_VILLAGES } from "@/lib/demo-roads";
import { useAppStore } from "@/store/app-store";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const WORKSPACES = [
  {
    title: "Citizen Reports",
    description:
      "Submit road photos, voice updates, and location details—or track reports awaiting review.",
    href: "/reports",
    cta: "Open Reports",
    icon: FilePlus2,
    accent: "bg-emerald-100 text-emerald-700",
    audience: "Citizens",
  },
  {
    title: "Emergency Route Planner",
    description:
      "Compare vehicle-specific routes for ambulances, cars, two-wheelers, and fire tenders with handover options.",
    href: "/emergency",
    cta: "Plan Route",
    icon: Ambulance,
    accent: "bg-amber-100 text-amber-700",
    audience: "Responders",
  },
  {
    title: "Monsoon Simulator",
    description:
      "Explore heavy rainfall, waterlogging, and bridge-closure scenarios to spot vulnerable corridors early.",
    href: "/monsoon",
    cta: "Run Simulation",
    icon: CloudRain,
    accent: "bg-sky-100 text-sky-700",
    audience: "Planning",
  },
  {
    title: "Verification Queue",
    description:
      "Review incoming citizen reports and AI observations to confirm current road usability.",
    href: "/verification",
    cta: "Review Queue",
    icon: ShieldCheck,
    accent: "bg-teal-100 text-teal-700",
    audience: "Panchayats",
  },
  {
    title: "Village Analytics",
    description:
      "Monitor accessibility coverage, critical bottlenecks, and maintenance priorities at a glance.",
    href: "/analytics",
    cta: "View Analytics",
    icon: BarChart3,
    accent: "bg-indigo-100 text-indigo-700",
    audience: "Administrators",
  },
] as const;

export function FoundationOverview() {
  const activeVillageName = useAppStore((s) => s.activeVillageName);
  const village = DEMO_VILLAGES[0];
  const totalRoads = village?.roads.length ?? 0;
  const criticalRoads = village?.roads.filter((r) => r.condition === "critical").length ?? 0;
  const warningRoads = village?.roads.filter((r) => r.condition === "warning").length ?? 0;
  const goodRoads = village?.roads.filter((r) => r.condition === "good").length ?? 0;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Command Overview"
        title={`Welcome to GaonReach`}
        description={`Operational overview for ${activeVillageName}. Submit reports, check vehicle-aware routes, and monitor road reachability in one place.`}
        actions={
          <div className="flex flex-wrap gap-2">
            <Button asChild size="sm" variant="emerald" className="h-9 rounded-lg px-3.5">
              <Link href="/reports">
                <FilePlus2 className="h-4 w-4" />
                Submit Report
              </Link>
            </Button>
            <Button asChild size="sm" variant="outline" className="h-9 rounded-lg px-3.5">
              <Link href="/emergency">
                <Ambulance className="h-4 w-4" />
                Emergency Map
              </Link>
            </Button>
          </div>
        }
      />

      {/* Clean user-facing KPI cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          {
            label: "Mapped Road Segments",
            value: totalRoads,
            hint: "Tracked across village network",
            icon: MapPin,
            tone: "text-slate-900",
            iconBg: "bg-slate-100 text-slate-700",
          },
          {
            label: "Passable Corridors",
            value: goodRoads,
            hint: "Currently open with normal caution",
            icon: CheckCircle2,
            tone: "text-emerald-700",
            iconBg: "bg-emerald-100 text-emerald-700",
          },
          {
            label: "Needs Caution",
            value: warningRoads,
            hint: "Surface wear or partial restriction",
            icon: Activity,
            tone: "text-amber-700",
            iconBg: "bg-amber-100 text-amber-700",
          },
          {
            label: "Priority Attention",
            value: criticalRoads,
            hint: "Flagged for urgent review or reroute",
            icon: ShieldCheck,
            tone: "text-rose-700",
            iconBg: "bg-rose-100 text-rose-700",
          },
        ].map((kpi) => {
          const Icon = kpi.icon;
          return (
            <Card key={kpi.label} className="border-[var(--gr-border)] shadow-xs">
              <CardContent className="flex items-start justify-between gap-3 p-5">
                <div className="space-y-1">
                  <p className="text-xs font-medium text-slate-500">{kpi.label}</p>
                  <p className={`font-display text-3xl font-extrabold tracking-tight ${kpi.tone}`}>
                    {kpi.value}
                  </p>
                  <p className="text-[11px] text-slate-500">{kpi.hint}</p>
                </div>
                <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${kpi.iconBg}`}>
                  <Icon className="h-5 w-5" />
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>

      {/* Quick Workspaces */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-lg font-bold text-slate-900">Workspaces</h2>
          <span className="text-xs text-slate-500">Choose a tool to get started</span>
        </div>

        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {WORKSPACES.map(({ title, description, href, cta, icon: Icon, accent, audience }) => (
            <Card
              key={href}
              className="group flex flex-col justify-between border-[var(--gr-border)] transition hover:-translate-y-0.5 hover:border-emerald-300 hover:shadow-md"
            >
              <CardHeader className="space-y-3 pb-3">
                <div className="flex items-center justify-between gap-2">
                  <div className={`flex h-10 w-10 items-center justify-center rounded-xl ${accent}`}>
                    <Icon className="h-5 w-5" />
                  </div>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-600">
                    {audience}
                  </span>
                </div>
                <div>
                  <CardTitle className="text-base font-bold text-slate-900">{title}</CardTitle>
                  <CardDescription className="mt-1 text-xs leading-relaxed text-slate-600">
                    {description}
                  </CardDescription>
                </div>
              </CardHeader>
              <CardContent className="pt-0">
                <Button
                  asChild
                  variant="ghost"
                  size="sm"
                  className="-ml-2 h-8 gap-1.5 text-xs font-semibold text-emerald-700 hover:bg-emerald-50 hover:text-emerald-800"
                >
                  <Link href={href}>
                    {cta}
                    <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" />
                  </Link>
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>

      {/* Simple workflow guide */}
      <Card className="border-emerald-200/70 bg-gradient-to-br from-emerald-50/80 to-white">
        <CardContent className="grid gap-6 p-6 md:grid-cols-3">
          {[
            {
              step: "1",
              icon: Users,
              title: "Report local conditions",
              text: "Citizens capture road issues using photos, voice notes, and familiar village landmarks.",
            },
            {
              step: "2",
              icon: ShieldCheck,
              title: "Review & verify",
              text: "AI flags visible conditions and uncertainty; Panchayat admins verify before marking roads confirmed.",
            },
            {
              step: "3",
              icon: Ambulance,
              title: "Route with confidence",
              text: "Emergency teams check vehicle-specific passability, alternative detours, and monsoon risk.",
            },
          ].map(({ step, icon: Icon, title, text }) => (
            <div key={step} className="flex items-start gap-3.5">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-emerald-700 text-xs font-bold text-white">
                {step}
              </div>
              <div className="space-y-1">
                <div className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
                  <Icon className="h-3.5 w-3.5 text-emerald-700" />
                  {title}
                </div>
                <p className="text-xs leading-relaxed text-slate-600">{text}</p>
              </div>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
