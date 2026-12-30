"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import { AlertTriangle, Ambulance, CheckCircle2, Radio } from "lucide-react";

export function HeroRouteVisual() {
  const [tilt, setTilt] = useState({ rotateX: 4, rotateY: -6 });

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const x = (e.clientX - rect.left) / rect.width - 0.5;
    const y = (e.clientY - rect.top) / rect.height - 0.5;
    setTilt({
      rotateX: -y * 12,
      rotateY: x * 14,
    });
  };

  const handleMouseLeave = () => {
    setTilt({ rotateX: 4, rotateY: -6 });
  };

  return (
    <div
      className="relative mx-auto w-full max-w-[620px] [perspective:1200px]"
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
    >
      <motion.div
        animate={{ rotateX: tilt.rotateX, rotateY: tilt.rotateY }}
        transition={{ type: "spring", stiffness: 140, damping: 18 }}
        className="relative overflow-hidden rounded-3xl border border-emerald-300/25 bg-[linear-gradient(155deg,#071c22_0%,#082822_55%,#061a16_100%)] p-2 shadow-[0_32px_90px_-24px_rgba(0,0,0,0.65)] [transform-style:preserve-3d]"
      >
        <div className="relative aspect-[16/10] w-full overflow-hidden rounded-2xl bg-[#05181c]">
          {/* Animated subtle coordinate grid */}
          <div
            aria-hidden="true"
            className="absolute inset-0 opacity-35"
            style={{
              backgroundImage:
                "linear-gradient(to right, rgba(52,211,153,0.16) 1px, transparent 1px), linear-gradient(to bottom, rgba(52,211,153,0.16) 1px, transparent 1px)",
              backgroundSize: "40px 40px",
            }}
          />

          {/* Ambient glow */}
          <div
            aria-hidden="true"
            className="absolute inset-0"
            style={{
              backgroundImage:
                "radial-gradient(circle at 28% 58%, rgba(16,185,129,0.22) 0%, transparent 45%), radial-gradient(circle at 68% 35%, rgba(251,191,36,0.15) 0%, transparent 40%)",
            }}
          />

          {/* Live animated topographic & routing SVG */}
          <svg
            viewBox="0 0 640 400"
            fill="none"
            className="absolute inset-0 h-full w-full"
            aria-label="Interactive 3D geospatial route visualization"
          >
            {/* Topographic contour lines */}
            <path
              d="M-20 310 C 90 270, 140 340, 260 275 C 360 220, 440 280, 660 190"
              stroke="#34d399"
              strokeOpacity="0.14"
              strokeWidth="1.2"
            />
            <path
              d="M-20 250 C 100 205, 165 260, 290 205 C 395 160, 470 215, 660 130"
              stroke="#34d399"
              strokeOpacity="0.14"
              strokeWidth="1.2"
            />
            <path
              d="M-20 185 C 120 140, 210 190, 330 135 C 440 85, 515 140, 660 75"
              stroke="#34d399"
              strokeOpacity="0.14"
              strokeWidth="1.2"
            />
            <path
              d="M-20 360 C 120 325, 220 375, 360 315 C 470 270, 540 310, 660 265"
              stroke="#34d399"
              strokeOpacity="0.1"
              strokeWidth="1.2"
            />

            {/* Blocked / flooded amber detour path */}
            <motion.path
              d="M175 190 C 215 245, 285 280, 345 258 C 385 242, 390 195, 420 148"
              stroke="#fbbf24"
              strokeWidth="2.8"
              strokeDasharray="7 7"
              strokeLinecap="round"
              initial={{ pathLength: 0, opacity: 0.4 }}
              animate={{ pathLength: 1, opacity: 0.95 }}
              transition={{ duration: 2.2, repeat: Infinity, repeatType: "reverse", ease: "easeInOut" }}
            />

            {/* Glowing primary emerald route */}
            <path
              d="M0 325 C 80 285, 130 225, 175 190 C 235 145, 315 180, 375 150 C 420 128, 495 100, 620 0"
              stroke="#10b981"
              strokeOpacity="0.28"
              strokeWidth="11"
              strokeLinecap="round"
            />
            <motion.path
              d="M0 325 C 80 285, 130 225, 175 190 C 235 145, 315 180, 375 150 C 420 128, 495 100, 620 0"
              stroke="#34d399"
              strokeWidth="3.5"
              strokeLinecap="round"
              initial={{ pathLength: 0 }}
              animate={{ pathLength: 1 }}
              transition={{ duration: 2.6, ease: "easeOut" }}
            />

            {/* Pulsing nodes */}
            {[
              { cx: 70, cy: 282, color: "#34d399", delay: 0 },
              { cx: 175, cy: 190, color: "#34d399", delay: 0.5 },
              { cx: 345, cy: 258, color: "#fbbf24", delay: 0.9 },
              { cx: 420, cy: 148, color: "#34d399", delay: 1.2 },
              { cx: 525, cy: 82, color: "#a7f3d0", delay: 1.6 },
            ].map((node, i) => (
              <g key={i}>
                <motion.circle
                  cx={node.cx}
                  cy={node.cy}
                  r="10"
                  stroke={node.color}
                  strokeWidth="1.5"
                  initial={{ scale: 0.7, opacity: 0.85 }}
                  animate={{ scale: 2.4, opacity: 0 }}
                  transition={{
                    duration: 2.4,
                    delay: node.delay,
                    repeat: Infinity,
                    ease: "easeOut",
                  }}
                  style={{ transformOrigin: `${node.cx}px ${node.cy}px` }}
                />
                <circle cx={node.cx} cy={node.cy} r="5" fill={node.color} />
              </g>
            ))}
          </svg>

          {/* Floating live status chip (top-left) */}
          <motion.div
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.4, duration: 0.5 }}
            className="absolute top-3.5 left-3.5 flex items-center gap-2 rounded-full border border-emerald-400/30 bg-[#041812]/80 px-3 py-1.5 text-[11px] font-semibold text-emerald-200 backdrop-blur-md"
          >
            <Radio className="h-3.5 w-3.5 animate-pulse text-emerald-400" />
            Live Route Intelligence
          </motion.div>

          {/* Floating ambulance HUD card (bottom-left) */}
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: [0, -4, 0] }}
            transition={{
              opacity: { delay: 0.55, duration: 0.45 },
              y: { duration: 4, repeat: Infinity, ease: "easeInOut" },
            }}
            className="absolute bottom-3.5 left-3.5 flex items-center gap-2.5 rounded-xl border border-emerald-400/25 bg-[#041812]/85 px-3 py-2 backdrop-blur-md"
          >
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/20 text-emerald-300">
              <Ambulance className="h-4 w-4" />
            </div>
            <div className="leading-tight">
              <div className="flex items-center gap-1 text-[11px] font-bold text-white">
                <CheckCircle2 className="h-3 w-3 text-emerald-400" />
                Primary Spine Clear
              </div>
              <div className="text-[10px] text-emerald-200/75">Ambulance-verified corridor</div>
            </div>
          </motion.div>

          {/* Floating detour alert chip (bottom-right) */}
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: [0, 4, 0] }}
            transition={{
              opacity: { delay: 0.7, duration: 0.45 },
              y: { duration: 4.4, repeat: Infinity, ease: "easeInOut" },
            }}
            className="absolute right-3.5 bottom-3.5 hidden items-center gap-2 rounded-xl border border-amber-400/35 bg-[#231906]/85 px-3 py-2 backdrop-blur-md sm:flex"
          >
            <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />
            <div className="leading-tight">
              <div className="text-[11px] font-bold text-amber-200">Waterlogged Lane</div>
              <div className="text-[10px] text-amber-100/75">Rerouted safely</div>
            </div>
          </motion.div>
        </div>
      </motion.div>
    </div>
  );
}
