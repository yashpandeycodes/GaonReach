"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { BrandLogo } from "@/components/layout/brand-logo";
import { cn } from "@/lib/utils";

interface AuthShellProps {
  children: React.ReactNode;
}

const SLIDES = [
  {
    headline: "A mapped road is not always a reachable road.",
    caption:
      "Real-time community reports, AI verification, and vehicle-aware routing for rural India.",
  },
  {
    headline: "Every minute counts for emergency response.",
    caption:
      "Guide ambulances, cars, two-wheelers, and fire tenders around waterlogging and blocked lanes.",
  },
  {
    headline: "Prepare before the monsoon cuts off a village.",
    caption:
      "Identify vulnerable bridges and critical corridors so Panchayats can act early.",
  },
] as const;

export function AuthShell({ children }: AuthShellProps) {
  const [activeSlide, setActiveSlide] = useState(0);
  const current = SLIDES[activeSlide];

  useEffect(() => {
    const id = window.setInterval(() => {
      setActiveSlide((prev) => (prev + 1) % SLIDES.length);
    }, 5000);
    return () => window.clearInterval(id);
  }, []);

  return (
    <div className="flex min-h-screen items-center justify-center bg-[radial-gradient(circle_at_top_left,#e6f4ee_0%,#f4f7f6_45%,#fdf6e9_100%)] px-4 py-8 sm:px-6 lg:px-8">
      <div className="grid w-full max-w-[1080px] overflow-hidden rounded-3xl border border-emerald-900/10 bg-white shadow-[0_24px_70px_-20px_rgba(6,78,59,0.22)] lg:grid-cols-12">
        {/* Left photographic editorial panel */}
        <aside className="relative hidden min-h-[640px] flex-col justify-between overflow-hidden p-8 text-white lg:col-span-6 lg:flex">
          <img
            src="/images/auth-rural-road.jpg"
            alt="Winding rural Indian road flanked by lush green monsoon fields at dawn"
            className="absolute inset-0 h-full w-full object-cover"
          />
          <div
            aria-hidden="true"
            className="absolute inset-0 bg-[linear-gradient(180deg,rgba(4,28,22,0.78)_0%,rgba(6,54,41,0.45)_45%,rgba(4,23,18,0.92)_100%)]"
          />

          <div className="relative flex items-center justify-between gap-3">
            <Link href="/" className="inline-block focus:outline-none">
              <BrandLogo tone="light" size="md" />
            </Link>
            <Link
              href="/"
              className="inline-flex items-center gap-1.5 rounded-full border border-white/25 bg-black/25 px-3.5 py-1.5 text-xs font-medium text-white backdrop-blur-md transition hover:bg-white/20"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Home
            </Link>
          </div>

          <div className="relative space-y-5">
            <div className="inline-flex items-center gap-2 rounded-full border border-amber-300/35 bg-amber-400/15 px-3 py-1 text-[11px] font-semibold tracking-wide text-amber-200 uppercase backdrop-blur-sm">
              <span className="h-1.5 w-1.5 rounded-full bg-amber-300" />
              India&apos;s Last-Mile Road Intelligence
            </div>
            <div className="space-y-2.5">
              <h2 className="font-display text-3xl font-extrabold leading-tight tracking-tight text-white">
                {current.headline}
              </h2>
              <p className="max-w-md text-sm leading-relaxed text-emerald-50/90">
                {current.caption}
              </p>
            </div>

            <div className="flex items-center gap-2 pt-1" role="tablist" aria-label="Platform highlights">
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
                      "h-1.5 rounded-full transition-all duration-300 cursor-pointer",
                      active ? "w-9 bg-amber-400" : "w-3.5 bg-white/35 hover:bg-white/60",
                    )}
                  />
                );
              })}
            </div>
          </div>
        </aside>

        {/* Right form panel */}
        <main className="flex flex-col justify-between p-6 sm:p-10 lg:col-span-6 lg:p-12">
          <div className="mb-6 flex items-center justify-between lg:hidden">
            <Link href="/" className="inline-block">
              <BrandLogo tone="dark" size="sm" />
            </Link>
            <Link
              href="/"
              className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 hover:underline"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Home
            </Link>
          </div>

          <div className="my-auto w-full max-w-md mx-auto">{children}</div>

          <p className="mt-8 text-center text-[11px] text-slate-500">
            Secure session authentication · GaonReach Reachability Intelligence
          </p>
        </main>
      </div>
    </div>
  );
}
