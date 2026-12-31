"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import { Ambulance, CheckCircle2, Lock, ShieldCheck, Users } from "lucide-react";

const ROLE_CARDS = [
  {
    id: "citizen",
    role: "Citizen",
    eyebrow: "Community Input",
    tagline: "Every resident becomes a road intelligence sensor.",
    icon: Users,
    accent: "from-sky-500/25 via-sky-400/10 to-transparent",
    ring: "border-sky-400/40",
    pill: "bg-sky-400/15 text-sky-200 border-sky-400/30",
    allowed: [
      "Upload road photos, Hindi/English voice notes & live GPS",
      "Explore India's mapped road network & public routing",
      "Auto-register any unmapped village across India",
    ],
    restricted: "Blocked (403) from verifying reports or viewing private residential nodes.",
  },
  {
    id: "responder",
    role: "Emergency Responder",
    eyebrow: "Rapid Reachability",
    tagline: "Built for ambulances, fire trucks & rescue teams.",
    icon: Ambulance,
    accent: "from-emerald-400/30 via-emerald-500/10 to-transparent",
    ring: "border-emerald-400/50",
    pill: "bg-emerald-400/15 text-emerald-200 border-emerald-400/30",
    allowed: [
      "All citizen reporting & live routing capabilities",
      "Unlock protected residential household access nodes",
      "Query responder-level AI passability endpoints",
    ],
    restricted: "Blocked (403) from approving or rejecting citizen submissions.",
  },
  {
    id: "admin",
    role: "Panchayat Admin",
    eyebrow: "Trusted Governance",
    tagline: "Human verification before any report becomes truth.",
    icon: ShieldCheck,
    accent: "from-indigo-400/25 via-indigo-500/10 to-transparent",
    ring: "border-indigo-400/45",
    pill: "bg-indigo-400/15 text-indigo-200 border-indigo-400/30",
    allowed: [
      "Inspect original citizen road photos & AI confidence",
      "Verify, dispute, or reject reports via admin JWT",
      "Access full village administration & bottleneck analytics",
    ],
    restricted: "Protected by server-side Supabase JWT + PostgreSQL role check.",
  },
] as const;

export function RoleAccessShowcase() {
  const [activeId, setActiveId] = useState<string>("responder");

  return (
    <section className="relative overflow-hidden bg-[#062c22] py-20 text-white lg:py-28">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_20%_20%,rgba(16,185,129,0.16),transparent_42%),radial-gradient(circle_at_80%_80%,rgba(14,165,233,0.12),transparent_45%)]" />

      <div className="relative mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.25 }}
          transition={{ duration: 0.55 }}
          className="mb-12 flex flex-col justify-between gap-4 md:flex-row md:items-end"
        >
          <div className="space-y-2">
            <p className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-[0.18em] text-emerald-300">
              <Lock className="h-3.5 w-3.5" />
              Built with Server-Side Trust
            </p>
            <h2 className="font-display text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
              Three roles. One verified network.
            </h2>
          </div>
          <p className="max-w-md text-sm leading-relaxed text-emerald-100/80">
            Access is enforced on the backend via Supabase JWT verification and PostgreSQL{" "}
            <code className="rounded bg-white/10 px-1.5 py-0.5 text-xs text-emerald-200">
              profiles.role
            </code>
            — protecting citizen privacy while empowering emergency response.
          </p>
        </motion.div>

        {/* Apple-style interactive expanding cards */}
        <div className="flex flex-col gap-4 md:h-[360px] md:flex-row">
          {ROLE_CARDS.map((card) => {
            const Icon = card.icon;
            const isActive = activeId === card.id;
            return (
              <motion.button
                key={card.id}
                type="button"
                onMouseEnter={() => setActiveId(card.id)}
                onClick={() => setActiveId(card.id)}
                layout
                transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
                className={`group relative flex w-full cursor-pointer flex-col justify-between overflow-hidden rounded-3xl border bg-[#0b3d30]/70 p-5 text-left backdrop-blur-xl transition-colors duration-300 sm:p-6 ${
                  isActive
                    ? `${card.ring} md:flex-[1.9] shadow-[0_24px_70px_-24px_rgba(0,0,0,0.65)]`
                    : "md:flex-[1] border-white/10 hover:border-white/25"
                }`}
              >
                <div
                  className={`pointer-events-none absolute inset-0 bg-gradient-to-br transition-opacity duration-500 ${card.accent} ${
                    isActive ? "opacity-100" : "opacity-35"
                  }`}
                />

                <div className="relative flex items-center justify-between gap-2">
                  <span
                    className={`inline-flex h-11 w-11 items-center justify-center rounded-2xl border ${card.pill}`}
                  >
                    <Icon className="h-5 w-5" />
                  </span>
                  <span
                    className={`rounded-full border px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider ${card.pill}`}
                  >
                    {card.eyebrow}
                  </span>
                </div>

                <div className="relative mt-6 space-y-3">
                  <div>
                    <h3 className="font-display text-2xl font-extrabold tracking-tight text-white">
                      {card.role}
                    </h3>
                    <p className="mt-1 text-sm text-emerald-100/80">{card.tagline}</p>
                  </div>

                  <motion.div
                    initial={false}
                    animate={{
                      opacity: isActive ? 1 : 0,
                      height: isActive ? "auto" : 0,
                    }}
                    transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
                    className="overflow-hidden"
                  >
                    <ul className="space-y-2 border-t border-white/10 pt-3 text-xs leading-relaxed text-emerald-50/90">
                      {card.allowed.map((line) => (
                        <li key={line} className="flex items-start gap-2">
                          <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-300" />
                          <span>{line}</span>
                        </li>
                      ))}
                    </ul>
                    <p className="mt-3 text-[11px] font-medium text-emerald-200/70">
                      {card.restricted}
                    </p>
                  </motion.div>
                </div>
              </motion.button>
            );
          })}
        </div>
      </div>
    </section>
  );
}
