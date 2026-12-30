import Image from "next/image";
import Link from "next/link";
import {
  ArrowRight,
  CloudRain,
  Compass,
  FileWarning,
  Layers,
  MapPin,
  Route,
  ShieldCheck,
} from "lucide-react";
import { BrandLogo } from "@/components/layout/brand-logo";
import { Button } from "@/components/ui/button";

const CAPABILITIES = [
  {
    icon: Compass,
    title: "Village Road Intelligence",
    description:
      "Understand rural road conditions, surface types, width constraints, and last-mile accessibility across village networks.",
    href: "/emergency",
    cta: "Open map view",
  },
  {
    icon: Route,
    title: "Emergency Route Planning",
    description:
      "Identify suitable routes and alternatives to essential facilities based on vehicle clearance and observed road conditions.",
    href: "/emergency",
    cta: "Explore routing",
  },
  {
    icon: FileWarning,
    title: "Citizen Road Reports",
    description:
      "Enable residents to report waterlogging, potholes, muddy stretches, and obstructions with location context and photos.",
    href: "/reports",
    cta: "View reports",
  },
  {
    icon: CloudRain,
    title: "Monsoon Impact Simulation",
    description:
      "Explore how adverse weather severity scenarios affect connectivity, vulnerable corridors, and emergency access.",
    href: "/monsoon",
    cta: "Try simulator",
  },
] as const;

const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Collect road-condition information",
    description:
      "Combine structured village road attributes with community-submitted observations, landmarks, and photos.",
  },
  {
    step: "02",
    title: "Analyze accessibility & connectivity",
    description:
      "Distinguish mapped roads from practical, vehicle-specific passability while surfacing uncertainty clearly.",
  },
  {
    step: "03",
    title: "Plan suitable emergency routes",
    description:
      "Evaluate recommended corridors and detours tailored to two-wheelers, cars, ambulances, and fire tenders.",
  },
  {
    step: "04",
    title: "Support informed decisions",
    description:
      "Give residents, responders, and Panchayat administrators clear evidence for inspections and planning.",
  },
] as const;

export function LandingPage() {
  return (
    <div className="min-h-screen bg-[var(--gr-bg)] text-[var(--gr-text-primary)]">
      {/* Top public navigation */}
      <header className="sticky top-0 z-30 border-b border-[var(--gr-border)] bg-[var(--gr-surface)]/95 backdrop-blur-sm">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <Link href="/" className="shrink-0 focus:outline-none">
            <BrandLogo tone="dark" />
          </Link>

          <nav
            aria-label="Landing page navigation"
            className="hidden items-center gap-6 text-sm font-medium text-[var(--gr-text-secondary)] md:flex"
          >
            <a href="#capabilities" className="transition-colors hover:text-[var(--gr-navy-900)]">
              Capabilities
            </a>
            <a href="#how-it-works" className="transition-colors hover:text-[var(--gr-navy-900)]">
              How it works
            </a>
            <a href="#preview" className="transition-colors hover:text-[var(--gr-navy-900)]">
              Platform preview
            </a>
          </nav>

          <div className="flex items-center gap-2">
            <Button asChild variant="ghost" size="sm" className="hidden sm:inline-flex">
              <Link href="/login">Log in</Link>
            </Button>
            <Button asChild variant="emerald" size="sm">
              <Link href="/signup">Create Account</Link>
            </Button>
          </div>
        </div>
      </header>

      {/* Hero section */}
      <section className="relative overflow-hidden border-b border-[var(--gr-emerald-500)]/25 bg-[linear-gradient(145deg,var(--gr-navy-700)_0%,var(--gr-forest-800)_55%,var(--gr-forest-700)_100%)] text-white">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 opacity-50"
          style={{
            backgroundImage:
              "linear-gradient(to right, rgba(52, 211, 153, 0.06) 1px, transparent 1px), linear-gradient(to bottom, rgba(52, 211, 153, 0.06) 1px, transparent 1px)",
            backgroundSize: "36px 36px",
          }}
        />

        <div className="relative mx-auto grid max-w-6xl gap-10 px-4 py-16 sm:px-6 sm:py-24 lg:grid-cols-12 lg:items-center lg:px-8">
          <div className="space-y-6 lg:col-span-7">
            <div className="inline-flex items-center gap-2 rounded-full border border-emerald-400/30 bg-emerald-500/12 px-3 py-1 text-xs font-medium text-emerald-200">
              <MapPin className="h-3.5 w-3.5 text-[var(--gr-emerald-400)]" />
              Civic Geospatial Intelligence · Prototype Preview
            </div>

            <h1 className="font-display text-3xl font-bold leading-[1.15] tracking-tight text-white sm:text-5xl">
              Connecting Every Village to Critical Services.
            </h1>

            <p className="max-w-xl text-base leading-relaxed text-slate-300">
              GaonReach brings rural road intelligence, emergency route planning and community-driven reporting together to help make essential services more reachable.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Button asChild variant="emerald" size="lg">
                <Link href="/login">
                  Explore Platform
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
              <Button
                asChild
                variant="outline"
                size="lg"
                className="border-white/20 bg-white/5 text-white hover:bg-white/12 hover:text-white"
              >
                <Link href="/signup">Create Account</Link>
              </Button>
            </div>
          </div>

          {/* Custom geospatial hero visual */}
          <div className="lg:col-span-5">
            <div className="relative overflow-hidden rounded-2xl border border-white/15 bg-[var(--gr-navy-950)] shadow-2xl">
              <div className="relative aspect-[16/10] w-full">
                <Image
                  src="/images/hero-geospatial.jpg"
                  alt="GaonReach rural geospatial connectivity and emergency route corridor concept"
                  fill
                  priority
                  sizes="(max-width: 1024px) 100vw, 480px"
                  className="object-cover"
                />
              </div>
              <div className="flex items-center justify-between border-t border-white/10 bg-[var(--gr-navy-950)]/95 px-4 py-2.5 text-[11px] text-slate-300">
                <span className="inline-flex items-center gap-2 font-medium text-white">
                  <Layers className="h-3.5 w-3.5 text-[var(--gr-emerald-400)]" />
                  Illustrative Network Visual
                </span>
                <span className="inline-flex items-center gap-3">
                  <span className="inline-flex items-center gap-1">
                    <span className="h-2 w-2 rounded-full bg-[#10b981]" />
                    Primary
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <span className="h-2 w-2 rounded-full bg-[#e9a23b]" />
                    Alternate
                  </span>
                </span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Capabilities */}
      <section id="capabilities" className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="max-w-2xl space-y-2">
          <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[var(--gr-emerald-600)]">
            Platform Capabilities
          </p>
          <h2 className="font-display text-2xl font-bold tracking-tight text-[var(--gr-navy-900)] sm:text-3xl">
            Built for last-mile rural accessibility
          </h2>
          <p className="text-sm leading-relaxed text-[var(--gr-text-secondary)]">
            Four focused modules work together to turn scattered local road knowledge into structured geospatial intelligence.
          </p>
        </div>

        <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {CAPABILITIES.map((cap) => {
            const Icon = cap.icon;
            return (
              <div
                key={cap.title}
                className="flex flex-col rounded-xl border border-[var(--gr-border)] bg-[var(--gr-surface)] p-5 shadow-[var(--gr-shadow-xs)] transition-shadow hover:shadow-[var(--gr-shadow-sm)]"
              >
                <span className="mb-4 flex h-10 w-10 items-center justify-center rounded-lg border border-emerald-200 bg-[var(--gr-emerald-50)] text-[var(--gr-forest-800)]">
                  <Icon className="h-5 w-5" />
                </span>
                <h3 className="font-display text-base font-semibold text-[var(--gr-navy-900)]">
                  {cap.title}
                </h3>
                <p className="mt-2 flex-1 text-xs leading-relaxed text-[var(--gr-text-secondary)]">
                  {cap.description}
                </p>
                <Link
                  href={cap.href}
                  className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-[var(--gr-emerald-600)] hover:underline"
                >
                  {cap.cta}
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            );
          })}
        </div>
      </section>

      {/* How GaonReach works */}
      <section
        id="how-it-works"
        className="border-y border-[var(--gr-border)] bg-[var(--gr-surface)] py-16"
      >
        <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl space-y-2">
            <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[var(--gr-emerald-600)]">
              How GaonReach Works
            </p>
            <h2 className="font-display text-2xl font-bold tracking-tight text-[var(--gr-navy-900)] sm:text-3xl">
              From local observation to route insight
            </h2>
          </div>

          <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {WORKFLOW_STEPS.map((item) => (
              <div key={item.step} className="space-y-2">
                <span className="font-mono text-xs font-semibold text-[var(--gr-emerald-600)]">
                  STEP {item.step}
                </span>
                <h3 className="font-display text-base font-semibold text-[var(--gr-navy-900)]">
                  {item.title}
                </h3>
                <p className="text-xs leading-relaxed text-[var(--gr-text-secondary)]">
                  {item.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Platform preview (honest demo links) */}
      <section id="preview" className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="rounded-2xl border border-[var(--gr-border)] bg-[var(--gr-surface)] p-6 shadow-[var(--gr-shadow-xs)] sm:p-8">
          <div className="flex flex-col gap-4 border-b border-[var(--gr-border)] pb-6 sm:flex-row sm:items-end sm:justify-between">
            <div className="space-y-1.5">
              <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[var(--gr-emerald-600)]">
                Platform Preview · Illustrative Demo Data
              </p>
              <h2 className="font-display text-2xl font-bold tracking-tight text-[var(--gr-navy-900)]">
                Explore the interactive frontend modules
              </h2>
              <p className="max-w-2xl text-xs leading-relaxed text-[var(--gr-text-secondary)]">
                All preview screens currently operate in mock/demo mode using the synthetic Anandapur (V-001) village fixture while live backend endpoints are being integrated.
              </p>
            </div>
            <Button asChild variant="outline" size="sm">
              <Link href="/dashboard">
                Open Foundation
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </Button>
          </div>

          {/* Real application screenshots */}
          <div className="mt-6 grid gap-4 md:grid-cols-3">
            <Link
              href="/emergency"
              className="group overflow-hidden rounded-xl border border-[var(--gr-border)] bg-[var(--gr-bg)] transition-shadow hover:shadow-[var(--gr-shadow-md)]"
            >
              <div className="relative aspect-[16/10] w-full overflow-hidden border-b border-[var(--gr-border)] bg-[var(--gr-navy-900)]">
                <Image
                  src="/images/preview-emergency.png"
                  alt="GaonReach Emergency Access dashboard showing Anandapur V-001 road network"
                  fill
                  sizes="(max-width: 768px) 100vw, 360px"
                  className="object-cover object-top transition-transform duration-300 group-hover:scale-[1.02]"
                />
              </div>
              <div className="flex items-center justify-between gap-2 px-4 py-3">
                <div className="min-w-0">
                  <p className="truncate font-display text-sm font-semibold text-[var(--gr-navy-900)]">
                    Emergency Access
                  </p>
                  <p className="truncate text-xs text-[var(--gr-text-muted)]">
                    /emergency · V-001 road network
                  </p>
                </div>
                <ArrowRight className="h-4 w-4 shrink-0 text-[var(--gr-emerald-600)]" />
              </div>
            </Link>

            <Link
              href="/monsoon"
              className="group overflow-hidden rounded-xl border border-[var(--gr-border)] bg-[var(--gr-bg)] transition-shadow hover:shadow-[var(--gr-shadow-md)]"
            >
              <div className="relative aspect-[16/10] w-full overflow-hidden border-b border-[var(--gr-border)] bg-[var(--gr-navy-900)]">
                <Image
                  src="/images/preview-monsoon.png"
                  alt="GaonReach Monsoon Reachability Simulator showing synthetic severity controls and map"
                  fill
                  sizes="(max-width: 768px) 100vw, 360px"
                  className="object-cover object-top transition-transform duration-300 group-hover:scale-[1.02]"
                />
              </div>
              <div className="flex items-center justify-between gap-2 px-4 py-3">
                <div className="min-w-0">
                  <p className="truncate font-display text-sm font-semibold text-[var(--gr-navy-900)]">
                    Monsoon Simulator
                  </p>
                  <p className="truncate text-xs text-[var(--gr-text-muted)]">
                    /monsoon · Synthetic severity map
                  </p>
                </div>
                <ArrowRight className="h-4 w-4 shrink-0 text-[var(--gr-emerald-600)]" />
              </div>
            </Link>

            <Link
              href="/analytics"
              className="group overflow-hidden rounded-xl border border-[var(--gr-border)] bg-[var(--gr-bg)] transition-shadow hover:shadow-[var(--gr-shadow-md)]"
            >
              <div className="relative aspect-[16/10] w-full overflow-hidden border-b border-[var(--gr-border)] bg-[var(--gr-bg)]">
                <Image
                  src="/images/preview-analytics.png"
                  alt="GaonReach Road Intelligence Analytics dashboard charts"
                  fill
                  sizes="(max-width: 768px) 100vw, 360px"
                  className="object-cover object-top transition-transform duration-300 group-hover:scale-[1.02]"
                />
              </div>
              <div className="flex items-center justify-between gap-2 px-4 py-3">
                <div className="min-w-0">
                  <p className="truncate font-display text-sm font-semibold text-[var(--gr-navy-900)]">
                    Road Analytics
                  </p>
                  <p className="truncate text-xs text-[var(--gr-text-muted)]">
                    /analytics · Recharts demo metrics
                  </p>
                </div>
                <ArrowRight className="h-4 w-4 shrink-0 text-[var(--gr-emerald-600)]" />
              </div>
            </Link>
          </div>

          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: "Emergency Access", desc: "Map & route planner", href: "/emergency" },
              { label: "Citizen Reports", desc: "Submit & track issues", href: "/reports" },
              { label: "Verification", desc: "Panchayat review queue", href: "/verification" },
              { label: "Analytics", desc: "Condition & report charts", href: "/analytics" },
            ].map((mod) => (
              <Link
                key={mod.href}
                href={mod.href}
                className="group rounded-xl border border-[var(--gr-border)] bg-[var(--gr-bg)]/60 p-4 transition-colors hover:border-[var(--gr-emerald-500)]/50 hover:bg-[var(--gr-emerald-50)]/40"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-display text-sm font-semibold text-[var(--gr-navy-900)]">
                    {mod.label}
                  </span>
                  <ShieldCheck className="h-4 w-4 text-[var(--gr-emerald-600)] transition-transform group-hover:translate-x-0.5" />
                </div>
                <p className="mt-1 text-xs text-[var(--gr-text-muted)]">{mod.desc}</p>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* Final CTA */}
      <section className="border-t border-[var(--gr-emerald-500)]/25 bg-[linear-gradient(135deg,var(--gr-navy-700)_0%,var(--gr-forest-800)_55%,var(--gr-forest-700)_100%)] py-16 text-white">
        <div className="mx-auto flex max-w-4xl flex-col items-center px-4 text-center sm:px-6">
          <h2 className="font-display text-2xl font-bold tracking-tight text-white sm:text-4xl">
            Make Every Village More Reachable.
          </h2>
          <p className="mt-3 max-w-xl text-sm leading-relaxed text-slate-300">
            Explore the GaonReach prototype or create a citizen account preview to experience the platform workflow.
          </p>
          <div className="mt-7 flex flex-wrap justify-center gap-3">
            <Button asChild variant="emerald" size="lg">
              <Link href="/login">
                Explore the Platform
                <ArrowRight className="h-4 w-4" />
              </Link>
            </Button>
            <Button
              asChild
              variant="outline"
              size="lg"
              className="border-white/20 bg-white/5 text-white hover:bg-white/12 hover:text-white"
            >
              <Link href="/signup">Create Account</Link>
            </Button>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-[var(--gr-border)] bg-[var(--gr-surface)] py-6 text-xs text-[var(--gr-text-muted)]">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
          <span>GaonReach · Decision-support platform (demo/mock mode)</span>
          <span>Not a substitute for official emergency dispatch or field verification.</span>
        </div>
      </footer>
    </div>
  );
}
