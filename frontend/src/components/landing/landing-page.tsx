"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  Activity,
  Ambulance,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  CloudRain,
  Quote,
  Sparkles,
} from "lucide-react";
import { BrandLogo } from "@/components/layout/brand-logo";
import { Button } from "@/components/ui/button";
import { HeroRouteVisual } from "@/components/landing/hero-route-visual";
import { RoleAccessShowcase } from "@/components/landing/role-access-showcase";
import { StickyVisionSection } from "@/components/landing/sticky-vision-section";

const WHY_ITEMS = [
  {
    tag: "Monsoon Emergency Delay",
    title: "When standing water stops an ambulance 800m from the village",
    summary:
      "Standard navigation apps still show a flooded village lane as open. Without real-time waterlogging intelligence, responders lose critical golden-hour minutes trying to reach patients.",
    impact: "GaonReach reroutes responders around flooded segments before dispatch.",
    image: "/images/incident-waterlogging.jpg",
    alt: "Monsoon-waterlogged rural Indian road with an ambulance stopped safely before the water",
    imageLeft: true,
  },
  {
    tag: "Single-Bridge Vulnerability",
    title: "One submerged culvert can isolate an entire cluster of homes",
    summary:
      "Across rural India, hundreds of families often rely on a single bridge or narrow embankment. When it fails, schools, markets, and primary health centres become unreachable overnight.",
    impact: "GaonReach flags single-point-of-failure corridors early for Panchayat action.",
    image: "/images/incident-bridge.jpg",
    alt: "Narrow concrete rural bridge over a swollen monsoon stream in eastern India",
    imageLeft: false,
  },
  {
    tag: "Unmapped Last-Mile Reality",
    title: "A road existing on a map does not mean a vehicle can pass it",
    summary:
      "Mud, erosion, potholes, and narrow turns affect motorcycles, cars, ambulances, and fire tenders differently—requiring vehicle-aware passability intelligence grounded in local evidence.",
    impact: "GaonReach combines citizen photos, voice notes, and field verification into trusted status.",
    image: "/images/auth-rural-road.jpg",
    alt: "Winding paved rural Indian road flanked by emerald green monsoon fields",
    imageLeft: true,
  },
] as const;

const CAPABILITIES = [
  {
    title: "Emergency Route Intelligence",
    description:
      "Vehicle-specific routing for ambulances, cars, two-wheelers, and heavy emergency vehicles—with transparent alternative routes and handover points.",
    image: "/images/preview-emergency.png",
    icon: Ambulance,
  },
  {
    title: "Monsoon Reachability Simulator",
    description:
      "Test heavy rainfall, waterlogging, and bridge-closure scenarios without touching live verified data, revealing which communities risk isolation.",
    image: "/images/preview-monsoon.png",
    icon: CloudRain,
  },
  {
    title: "Panchayat Analytics & Priority",
    description:
      "Turn scattered community reports into verified infrastructure insights, bottleneck rankings, and actionable maintenance priorities.",
    image: "/images/preview-analytics.png",
    icon: Activity,
  },
] as const;

const PRODUCTS = [
  {
    title: "A. Village Mapper — citizen application",
    description:
      "Local residents can record village roads using their phones. They capture GPS paths, photographs, road conditions, and voice descriptions in their language.",
    image: "/images/product-village-mapper.jpg",
    alt: "Person holding a smartphone showing a local village street map with GPS markers",
  },
  {
    title: "B. AI Road Intelligence Engine",
    description:
      "AI analyses road images, identifies road conditions, understands voice reports, and estimates whether different vehicle types can use particular road segments.",
    image: "/images/product-ai-engine.jpg",
    alt: "Civil engineer beside a rural road analyzing map overlays on a laptop",
  },
  {
    title: "C. Emergency and Panchayat Dashboard",
    description:
      "Emergency-route planning, road accessibility information, recurring problem areas, and infrastructure repair prioritisation in one unified console.",
    image: "/images/preview-emergency.png",
    alt: "GaonReach emergency and Panchayat dashboard displaying road network status",
  },
] as const;

const HISTORICAL_CONTEXT = [
  {
    date: "July 2026",
    source: "Ministry of Panchayati Raj — Public Consultation",
    quote:
      "On July 10, 2026, the Ministry of Panchayati Raj published a public consultation on an Intra-Village Road Coding and Grading System. It explicitly identified undocumented village roads, ambulance navigation difficulties, emergency response delays, and poor last-mile navigation as problems. The consultation closed on July 14, 2026.",
    category: "National Policy Context",
  },
  {
    date: "Recurring Monsoon Challenge",
    source: "Rural Emergency Accessibility Pattern",
    quote:
      "Every monsoon, low-lying rural approach lanes and single-span culverts across India become temporarily impassable—leaving residents to rely on word-of-mouth updates while conventional maps continue to mark the same stretches open.",
    category: "Field Reality",
  },
  {
    date: "Last-Mile Navigation Gap",
    source: "Vehicle-Specific Rural Mobility",
    quote:
      "A lane navigable by a two-wheeler can halt an ambulance or fire tender. Bridging that gap requires combining local resident knowledge, structured verification, and vehicle-aware reachability intelligence.",
    category: "Product Motivation",
  },
] as const;

export function LandingPage() {
  const [activeContext, setActiveContext] = useState(0);

  useEffect(() => {
    const id = window.setInterval(() => {
      setActiveContext((prev) => (prev + 1) % HISTORICAL_CONTEXT.length);
    }, 7000);
    return () => window.clearInterval(id);
  }, []);

  const currentContext = HISTORICAL_CONTEXT[activeContext];

  return (
    <div className="min-h-screen overflow-x-clip bg-white text-slate-900">
      {/* Top navigation */}
      <header className="sticky top-0 z-30 border-b border-emerald-950/10 bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-2 px-3 sm:gap-4 sm:px-6 lg:px-8">
          <Link href="/" className="shrink-0">
            <BrandLogo tone="dark" size="sm" />
          </Link>
          <nav className="hidden items-center gap-7 text-sm font-medium text-slate-700 md:flex">
            <a href="#why-it-matters" className="hover:text-emerald-700 transition-colors">
              Why It Matters
            </a>
            <a href="#vision" className="hover:text-emerald-700 transition-colors">
              Our Vision
            </a>
            <a href="#platform" className="hover:text-emerald-700 transition-colors">
              Platform
            </a>
            <a href="#products" className="hover:text-emerald-700 transition-colors">
              Products
            </a>
            <a href="#context" className="hover:text-emerald-700 transition-colors">
              Public Context
            </a>
          </nav>
          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2.5">
            <Button asChild variant="ghost" size="sm" className="px-2 text-xs text-slate-700 sm:px-3 sm:text-sm">
              <Link href="/login">Sign in</Link>
            </Button>
            <Button
              asChild
              size="sm"
              className="rounded-xl bg-gradient-to-r from-emerald-700 to-emerald-600 px-2.5 text-xs text-white hover:from-emerald-800 hover:to-emerald-700 sm:px-3.5 sm:text-sm"
            >
              <Link href="/signup">
                Get Started
                <ArrowRight className="hidden h-3.5 w-3.5 sm:inline" />
              </Link>
            </Button>
          </div>
        </div>
      </header>

      {/* 1. HERO — Deep Forest Green with Live 3D Interactive Route Visual */}
      <section className="relative overflow-hidden bg-[linear-gradient(145deg,#07271e_0%,#0b3b2e_55%,#065f46_100%)] text-white">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 opacity-20"
          style={{
            backgroundImage:
              "radial-gradient(circle at 80% 20%, #fbbf24 0%, transparent 35%), radial-gradient(circle at 20% 80%, #34d399 0%, transparent 40%)",
          }}
        />
        <div className="relative mx-auto grid max-w-7xl items-center gap-8 px-4 py-12 sm:px-6 sm:py-16 md:py-24 lg:grid-cols-12 lg:gap-12 lg:px-8">
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6 }}
            className="space-y-6 lg:col-span-6"
          >
            <div className="inline-flex items-center gap-2 rounded-full border border-amber-300/35 bg-amber-400/15 px-3.5 py-1.5 text-xs font-semibold text-amber-200">
              <Sparkles className="h-3.5 w-3.5" />
              AI-Powered Rural Road Reachability for India
            </div>

            <h1 className="font-display text-4xl font-extrabold leading-[1.08] tracking-tight sm:text-5xl lg:text-6xl">
              Gaon<span className="text-emerald-400">Reach</span>
            </h1>

            <p className="font-display text-xl font-semibold text-emerald-100 sm:text-2xl">
              A mapped road is not always a reachable road.
            </p>

            <p className="max-w-xl text-sm leading-relaxed text-emerald-100/85 sm:text-base">
              GaonReach combines citizen photos, Hindi &amp; English voice reports, AI road analysis,
              field verification, and vehicle-aware routing so ambulances, responders, and Panchayats
              know which village roads are truly usable right now.
            </p>

            <div className="flex flex-wrap gap-3 pt-2">
              <Button
                asChild
                size="lg"
                className="rounded-xl bg-amber-400 font-bold text-emerald-950 hover:bg-amber-300"
              >
                <Link href="/login">
                  Open Platform
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
              <Button
                asChild
                size="lg"
                variant="outline"
                className="rounded-xl border-white/25 bg-white/10 text-white hover:bg-white/20"
              >
                <a href="#vision">Read Our Vision</a>
              </Button>
            </div>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, scale: 0.94 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.7, delay: 0.1 }}
            className="lg:col-span-6"
          >
            <HeroRouteVisual />
          </motion.div>
        </div>
      </section>

      {/* 2. WHY GAONREACH MATTERS — Clean White (3 zig-zag rows) */}
      <section id="why-it-matters" className="bg-white py-16 lg:py-24">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.3 }}
            transition={{ duration: 0.55 }}
            className="mx-auto mb-14 max-w-2xl text-center space-y-2"
          >
            <p className="text-xs font-bold uppercase tracking-[0.16em] text-emerald-700">
              Why GaonReach Matters
            </p>
            <h2 className="font-display text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
              Last-mile failures cost lives and livelihoods
            </h2>
          </motion.div>

          <div className="space-y-14 lg:space-y-20">
            {WHY_ITEMS.map((item, idx) => (
              <motion.div
                key={item.tag}
                initial={{ opacity: 0, y: 26 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.2 }}
                transition={{ duration: 0.55, delay: idx * 0.05 }}
                className="grid items-center gap-8 lg:grid-cols-12 lg:gap-12"
              >
                <div className={item.imageLeft ? "lg:col-span-6" : "lg:order-2 lg:col-span-6"}>
                  <div className="overflow-hidden rounded-3xl border border-emerald-950/10 bg-white p-2 shadow-[0_18px_45px_-24px_rgba(6,78,59,0.28)]">
                    <img
                      src={item.image}
                      alt={item.alt}
                      className="aspect-[16/10] w-full rounded-2xl object-cover"
                    />
                  </div>
                </div>

                <div
                  className={
                    item.imageLeft
                      ? "space-y-4 lg:col-span-6"
                      : "space-y-4 lg:order-1 lg:col-span-6"
                  }
                >
                  <span className="inline-flex rounded-full bg-amber-100 px-3 py-1 text-xs font-semibold text-amber-800">
                    {item.tag}
                  </span>
                  <h3 className="font-display text-2xl font-extrabold leading-snug text-slate-900 sm:text-3xl">
                    {item.title}
                  </h3>
                  <p className="text-sm leading-relaxed text-slate-600 sm:text-base">
                    {item.summary}
                  </p>
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50/80 px-4 py-3 text-xs font-semibold text-emerald-900 sm:text-sm">
                    {item.impact}
                  </div>
                </div>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* 3. OUR VISION — Deep Forest Green (Sticky Scroll-Locked Highlight) */}
      <StickyVisionSection />

      {/* 4. ONE CONNECTED PLATFORM — Clean White */}
      <section id="platform" className="bg-white py-16 lg:py-24">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.3 }}
            transition={{ duration: 0.55 }}
            className="mx-auto mb-12 max-w-2xl text-center space-y-2"
          >
            <p className="text-xs font-bold uppercase tracking-[0.16em] text-emerald-700">
              One Connected Platform
            </p>
            <h2 className="font-display text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
              From citizen report to emergency action
            </h2>
          </motion.div>

          <div className="grid gap-6 md:grid-cols-3">
            {CAPABILITIES.map(({ title, description, image, icon: Icon }, idx) => (
              <motion.div
                key={title}
                initial={{ opacity: 0, y: 22 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.2 }}
                transition={{ duration: 0.5, delay: idx * 0.08 }}
                className="group overflow-hidden rounded-2xl border border-slate-200 bg-[#f9fbfa] transition hover:-translate-y-1 hover:border-emerald-300 hover:shadow-lg"
              >
                <div className="overflow-hidden border-b border-slate-200">
                  <img
                    src={image}
                    alt={title}
                    className="aspect-[16/10] w-full object-cover transition duration-300 group-hover:scale-[1.03]"
                  />
                </div>
                <div className="space-y-2.5 p-5">
                  <div className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-100 text-emerald-700">
                    <Icon className="h-4.5 w-4.5" />
                  </div>
                  <h3 className="font-display text-lg font-bold text-slate-900">{title}</h3>
                  <p className="text-xs leading-relaxed text-slate-600">{description}</p>
                </div>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* 5. THREE INTERCONNECTED PRODUCTS — Deep Forest Green */}
      <section
        id="products"
        className="relative overflow-hidden bg-[linear-gradient(145deg,#062c22_0%,#0b3b2e_55%,#065f46_100%)] py-16 text-white lg:py-24"
      >
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 opacity-15"
          style={{
            backgroundImage:
              "radial-gradient(circle at 85% 20%, #fbbf24 0%, transparent 38%), radial-gradient(circle at 15% 85%, #34d399 0%, transparent 40%)",
          }}
        />
        <div className="relative mx-auto max-w-5xl px-4 sm:px-6 lg:px-8">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.3 }}
            transition={{ duration: 0.55 }}
            className="mb-10 space-y-2"
          >
            <p className="text-xs font-bold uppercase tracking-[0.16em] text-amber-300">
              Platform Architecture
            </p>
            <h2 className="font-display text-2xl font-extrabold tracking-tight text-white sm:text-3xl">
              Think of GaonReach as three interconnected products.
            </h2>
          </motion.div>

          <div className="divide-y divide-white/10 rounded-3xl border border-white/15 bg-white/8 shadow-2xl shadow-black/25 backdrop-blur-sm">
            {PRODUCTS.map((product, idx) => (
              <motion.div
                key={product.title}
                initial={{ opacity: 0, x: -16 }}
                whileInView={{ opacity: 1, x: 0 }}
                viewport={{ once: true, amount: 0.25 }}
                transition={{ duration: 0.5, delay: idx * 0.08 }}
                className="flex flex-col gap-5 p-6 sm:flex-row sm:items-center sm:gap-7 sm:p-7"
              >
                <div className="shrink-0 overflow-hidden rounded-2xl border border-white/20 bg-black/20 sm:h-28 sm:w-40">
                  <img
                    src={product.image}
                    alt={product.alt}
                    className="h-44 w-full object-cover sm:h-full sm:w-full"
                  />
                </div>
                <div className="space-y-2">
                  <h3 className="font-display text-lg font-extrabold text-white sm:text-xl">
                    {product.title}
                  </h3>
                  <p className="text-sm leading-relaxed text-emerald-100/85 sm:text-[15px]">
                    {product.description}
                  </p>
                </div>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* 6. PUBLIC RECORD & HISTORICAL CONTEXT — Clean White */}
      <section id="context" className="bg-white py-16 lg:py-24">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.2 }}
          transition={{ duration: 0.55 }}
          className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8"
        >
          <div className="mb-8 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div className="space-y-1.5">
              <p className="text-xs font-bold uppercase tracking-[0.16em] text-emerald-700">
                Public Record &amp; Context
              </p>
              <h2 className="font-display text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">
                Why India is talking about last-mile village roads
              </h2>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                aria-label="Previous note"
                onClick={() =>
                  setActiveContext(
                    (prev) => (prev - 1 + HISTORICAL_CONTEXT.length) % HISTORICAL_CONTEXT.length,
                  )
                }
                className="flex h-10 w-10 items-center justify-center rounded-full border border-emerald-900/15 bg-white text-slate-700 shadow-xs transition hover:border-emerald-500 hover:text-emerald-700 cursor-pointer"
              >
                <ChevronLeft className="h-5 w-5" />
              </button>
              <button
                type="button"
                aria-label="Next note"
                onClick={() =>
                  setActiveContext((prev) => (prev + 1) % HISTORICAL_CONTEXT.length)
                }
                className="flex h-10 w-10 items-center justify-center rounded-full border border-emerald-900/15 bg-white text-slate-700 shadow-xs transition hover:border-emerald-500 hover:text-emerald-700 cursor-pointer"
              >
                <ChevronRight className="h-5 w-5" />
              </button>
            </div>
          </div>

          <div className="rounded-3xl border border-emerald-900/10 bg-[#f6f9f7] p-7 shadow-[0_18px_50px_-28px_rgba(6,78,59,0.22)] sm:p-10">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-800">
                <Quote className="h-3.5 w-3.5" />
                {currentContext.category}
              </span>
              <span className="text-xs font-medium text-slate-500">{currentContext.date}</span>
            </div>

            <blockquote className="text-base leading-relaxed font-medium text-slate-800 sm:text-lg">
              &ldquo;{currentContext.quote}&rdquo;
            </blockquote>

            <div className="mt-6 flex flex-wrap items-center justify-between gap-4 border-t border-emerald-900/10 pt-4">
              <p className="text-xs font-semibold text-emerald-800">{currentContext.source}</p>
              <div className="flex items-center gap-2">
                {HISTORICAL_CONTEXT.map((item, idx) => (
                  <button
                    key={item.source}
                    type="button"
                    aria-label={`View note ${idx + 1}`}
                    onClick={() => setActiveContext(idx)}
                    className={`h-1.5 rounded-full transition-all cursor-pointer ${
                      idx === activeContext ? "w-8 bg-emerald-600" : "w-3 bg-slate-300 hover:bg-slate-400"
                    }`}
                  />
                ))}
              </div>
            </div>
          </div>
        </motion.div>
      </section>

      {/* 6B. APPLE-STYLE INTERACTIVE ROLE ACCESS SHOWCASE — Deep Forest Green */}
      <RoleAccessShowcase />

      {/* 7. FOOTER — Deep Midnight Forest */}
      <footer className="bg-[#041812] text-emerald-100/85">
        <div className="mx-auto grid max-w-7xl gap-10 px-4 py-14 sm:px-6 md:grid-cols-4 lg:px-8">
          <div className="space-y-3 md:col-span-2">
            <BrandLogo tone="light" size="md" />
            <p className="max-w-md text-xs leading-relaxed text-emerald-100/75">
              GaonReach helps rural communities, emergency responders, and local administrators
              turn scattered road observations into reliable, vehicle-aware reachability intelligence.
            </p>
          </div>
          <div className="space-y-2.5 text-xs">
            <h4 className="font-semibold uppercase tracking-wider text-white">Platform</h4>
            <ul className="space-y-2">
              <li>
                <Link href="/login" className="hover:text-emerald-300 transition-colors">
                  Sign in
                </Link>
              </li>
              <li>
                <Link href="/signup" className="hover:text-emerald-300 transition-colors">
                  Create account
                </Link>
              </li>
              <li>
                <a href="#vision" className="hover:text-emerald-300 transition-colors">
                  Our Vision
                </a>
              </li>
              <li>
                <a href="#why-it-matters" className="hover:text-emerald-300 transition-colors">
                  Why It Matters
                </a>
              </li>
            </ul>
          </div>
          <div className="space-y-2.5 text-xs">
            <h4 className="font-semibold uppercase tracking-wider text-white">Trust &amp; Safety</h4>
            <p className="leading-relaxed text-emerald-100/70">
              AI predictions are clearly marked and never replace local field verification before
              critical emergency dispatch.
            </p>
          </div>
        </div>
        <div className="border-t border-white/10">
          <div className="mx-auto flex max-w-7xl flex-col gap-2 px-4 py-4 text-[11px] text-emerald-200/60 sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
            <span>© {new Date().getFullYear()} GaonReach · Rural Last-Mile Reachability Intelligence</span>
            <span>Built for resilient rural infrastructure across India.</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
