"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { APP_META } from "@/lib/constants";
import { BrandLogo } from "@/components/layout/brand-logo";
import { cn } from "@/lib/utils";

interface AuthShellProps {
  children: React.ReactNode;
}

const SLIDES = [
  {
    headline: APP_META.philosophy,
    caption: "Last-mile road condition intelligence for rural India.",
  },
  {
    headline: "Vehicle-aware emergency access.",
    caption: "Route planning adapted for ambulances, cars, two-wheelers, and fire tenders.",
  },
  {
    headline: "Monsoon reachability simulation.",
    caption: "Identify vulnerable corridors and at-risk landmarks before heavy stress.",
  },
] as const;

export function AuthShell({ children }: AuthShellProps) {
  const [activeSlide, setActiveSlide] = useState(0);
  const current = SLIDES[activeSlide];

  return (
    <div className="flex min-h-screen items-center justify-center bg-[var(--gr-bg)] px-4 py-8 sm:px-6 lg:px-8">
      {/* Floating split-card frame inspired by modern SaaS auth layouts */}
      <div className="grid w-full max-w-[1040px] overflow-hidden rounded-2xl border border-[var(--gr-border)] bg-[var(--gr-surface)] shadow-[var(--gr-shadow-lg)] lg:grid-cols-2">
        {/* Inset left visual panel (desktop) */}
        <div className="hidden p-3 lg:block">
          <aside className="relative flex h-full min-h-[580px] flex-col justify-between overflow-hidden rounded-xl bg-[linear-gradient(160deg,var(--gr-navy-700)_0%,var(--gr-forest-800)_58%,var(--gr-forest-700)_100%)] p-7 text-white">
            {/* Subtle geospatial coordinate grid */}
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 opacity-45"
              style={{
                backgroundImage:
                  "linear-gradient(to right, rgba(52, 211, 153, 0.08) 1px, transparent 1px), linear-gradient(to bottom, rgba(52, 211, 153, 0.08) 1px, transparent 1px)",
                backgroundSize: "30px 30px",
              }}
            />

            {/* Minimal geometric terrain / route contour accent */}
            <svg
              aria-hidden="true"
              viewBox="0 0 400 220"
              fill="none"
              className="pointer-events-none absolute right-0 bottom-20 left-0 w-full opacity-35"
            >
              <path
                d="M-10 165 C 60 120, 120 175, 195 110 C 265 50, 325 115, 415 65"
                stroke="#10b981"
                strokeWidth="2"
              />
              <path
                d="M-10 185 C 75 150, 150 200, 235 138 C 300 90, 345 140, 415 100"
                stroke="#34d399"
                strokeWidth="1.25"
                strokeDasharray="4 4"
              />
              <circle cx="195" cy="110" r="4" fill="#34d399" />
              <circle cx="325" cy="90" r="3" fill="#f8fafc" fillOpacity="0.85" />
            </svg>

            {/* Top bar: Brand + Back to overview pill */}
            <div className="relative flex items-center justify-between gap-3">
              <Link href="/" className="inline-block focus:outline-none">
                <BrandLogo tone="light" />
              </Link>
              <Link
                href="/dashboard"
                className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/10 px-3 py-1 text-[11px] font-medium text-slate-100 backdrop-blur-xs transition-colors hover:bg-white/18"
              >
                Back to app
                <ArrowRight className="h-3 w-3" />
              </Link>
            </div>

            {/* Bottom headline & carousel dots */}
            <div className="relative space-y-4 text-center">
              <div className="space-y-1.5 px-2">
                <h2 className="font-display text-[22px] font-bold leading-snug tracking-tight text-white">
                  {current.headline}
                </h2>
                <p className="text-xs leading-relaxed text-slate-300">
                  {current.caption}
                </p>
              </div>

              <div className="flex items-center justify-center gap-1.5 pt-1" role="tablist" aria-label="Platform highlights">
                {SLIDES.map((slide, idx) => {
                  const active = idx === activeSlide;
                  return (
                    <button
                      key={slide.headline}
                      role="tab"
                      type="button"
                      aria-selected={active}
                      aria-label={`Highlight ${idx + 1}`}
                      onClick={() => setActiveSlide(idx)}
                      className={cn(
                        "h-1 rounded-full transition-all duration-200 cursor-pointer",
                        active
                          ? "w-7 bg-[var(--gr-emerald-400)]"
                          : "w-3.5 bg-white/25 hover:bg-white/45",
                      )}
                    />
                  );
                })}
              </div>
            </div>
          </aside>
        </div>

        {/* Right clean white form area */}
        <main className="flex flex-col justify-center px-6 py-8 sm:px-10 lg:px-12 lg:py-10">
          <div className="mb-6 flex items-center justify-between lg:hidden">
            <Link href="/">
              <BrandLogo tone="dark" />
            </Link>
            <Link
              href="/"
              className="inline-flex items-center gap-1 rounded-full border border-[var(--gr-border)] bg-[var(--gr-bg)] px-2.5 py-1 text-[11px] font-medium text-[var(--gr-text-secondary)]"
            >
              Back
              <ArrowRight className="h-3 w-3" />
            </Link>
          </div>

          <div className="mx-auto w-full max-w-[400px]">{children}</div>
        </main>
      </div>
    </div>
  );
}
