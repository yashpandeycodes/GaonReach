"use client";

import { motion } from "framer-motion";

interface BrandLoaderProps {
  message?: string;
}

export function BrandLoader({
  message = "Mapping last-mile reachability…",
}: BrandLoaderProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed inset-0 z-[100] flex flex-col items-center justify-center bg-[radial-gradient(circle_at_top,#0f4c3a_0%,#07271e_55%,#041712_100%)] text-white"
    >
      {/* Animated emblem */}
      <motion.div
        initial={{ opacity: 0, scale: 0.9 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.45, ease: "easeOut" }}
        className="relative flex h-24 w-24 items-center justify-center rounded-3xl bg-gradient-to-br from-[#0d4d3a] via-[#065f46] to-[#047857] shadow-2xl shadow-emerald-950/70 ring-1 ring-emerald-300/30"
      >
        <motion.span
          aria-hidden="true"
          className="absolute inset-0 rounded-3xl ring-2 ring-emerald-400/40"
          animate={{ scale: [1, 1.16, 1], opacity: [0.6, 0, 0.6] }}
          transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
        />
        <svg width="56" height="56" viewBox="0 0 64 64" fill="none" aria-hidden="true">
          <defs>
            <linearGradient id="loaderRouteGrad" x1="16" y1="48" x2="48" y2="16" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#fbbf24" />
              <stop offset="55%" stopColor="#34d399" />
              <stop offset="100%" stopColor="#d1fae5" />
            </linearGradient>
          </defs>
          <path
            d="M12 40C20 40 24 46 33 46C42 46 46 39 52 39"
            stroke="#ffffff"
            strokeOpacity="0.2"
            strokeWidth="2.2"
            strokeLinecap="round"
          />
          <motion.path
            d="M18 46C18 35 28 36 32 28C36 20 44 22 46 16"
            stroke="url(#loaderRouteGrad)"
            strokeWidth="5"
            strokeLinecap="round"
            initial={{ pathLength: 0 }}
            animate={{ pathLength: [0, 1, 1] }}
            transition={{ duration: 1.5, repeat: Infinity, ease: "easeInOut" }}
          />
          <motion.circle
            cx="18"
            cy="46"
            r="5"
            fill="#fbbf24"
            animate={{ scale: [0.9, 1.15, 0.9] }}
            transition={{ duration: 1.4, repeat: Infinity }}
          />
          <circle cx="32" cy="28" r="3.4" fill="#ffffff" />
          <motion.circle
            cx="46"
            cy="16"
            r="5.5"
            fill="#34d399"
            animate={{ scale: [0.95, 1.2, 0.95] }}
            transition={{ duration: 1.2, repeat: Infinity }}
          />
          <motion.circle
            cx="46"
            cy="16"
            r="10"
            stroke="#34d399"
            strokeWidth="1.8"
            animate={{ scale: [0.7, 1.45], opacity: [0.85, 0] }}
            transition={{ duration: 1.4, repeat: Infinity, ease: "easeOut" }}
          />
        </svg>
      </motion.div>

      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.2, duration: 0.45 }}
        className="mt-6 text-center"
      >
        <h1 className="font-display text-3xl font-extrabold tracking-tight text-white">
          Gaon<span className="text-emerald-400">Reach</span>
        </h1>
        <p className="mt-1.5 text-xs font-medium tracking-[0.16em] text-emerald-200/80 uppercase">
          {message}
        </p>
      </motion.div>

      {/* Progress shimmer bar */}
      <div className="mt-7 h-1 w-48 overflow-hidden rounded-full bg-white/15">
        <motion.div
          className="h-full rounded-full bg-gradient-to-r from-amber-400 via-emerald-400 to-teal-200"
          initial={{ width: "0%" }}
          animate={{ width: "100%" }}
          transition={{ duration: 1.85, ease: "easeInOut" }}
        />
      </div>
    </div>
  );
}
