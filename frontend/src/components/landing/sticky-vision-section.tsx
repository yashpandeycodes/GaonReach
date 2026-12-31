"use client";

import { useRef } from "react";
import { motion, useScroll, useTransform, type MotionValue } from "framer-motion";
import { Compass } from "lucide-react";

const PARAGRAPH_1 =
  "India has invested enormously in connecting rural habitations through roads. But there is another problem that receives far less attention: what happens when an ambulance reaches a village but cannot identify or navigate the exact road to someone's doorstep?";

const PARAGRAPH_2 =
  "We are building GaonReach, an AI-powered rural last-mile reachability network. It transforms unstructured village roads and local knowledge into intelligent, continuously updated road networks through computer vision, community-generated data, and vehicle-aware routing.";

const PARAGRAPH_3 =
  "Our vision is simple: no household should become difficult to locate simply because it lies inside an unmapped village lane.";

interface WordProps {
  word: string;
  progress: MotionValue<number>;
  range: [number, number];
  highlight?: boolean;
}

function StickyWord({ word, progress, range, highlight = false }: WordProps) {
  const opacity = useTransform(progress, range, [0.34, 1]);
  const color = useTransform(
    progress,
    range,
    highlight ? ["#a7f3d0", "#fbbf24"] : ["#cbd5e1", "#ffffff"],
  );
  return (
    <motion.span
      style={{ opacity, color }}
      className="mr-[0.26em] inline-block transition-colors duration-75"
    >
      {word}
    </motion.span>
  );
}

/**
 * Apple-style pinned (sticky) scrollytelling text reveal.
 * The section stays locked on screen until all words finish illuminating.
 */
export function StickyVisionSection() {
  const sectionRef = useRef<HTMLElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: sectionRef,
    offset: ["start start", "end end"],
  });

  const p1Words = PARAGRAPH_1.split(" ");
  const p2Words = PARAGRAPH_2.split(" ");
  const p3Words = PARAGRAPH_3.split(" ");
  const totalWords = p1Words.length + p2Words.length + p3Words.length;

  let cursor = 0;
  const makeRange = (): [number, number] => {
    const start = (cursor / totalWords) * 0.92;
    cursor += 1;
    const end = Math.min(0.98, start + (1.3 / totalWords) * 0.92);
    return [start, end];
  };

  const progressWidth = useTransform(scrollYProgress, [0, 0.96], ["0%", "100%"]);

  return (
    <section
      id="vision"
      ref={sectionRef}
      className="relative h-[220vh] scroll-mt-16 bg-[linear-gradient(145deg,#062c22_0%,#0b3b2e_55%,#065f46_100%)] text-white sm:h-[260vh]"
    >
      <div className="sticky top-0 flex min-h-screen w-full items-center overflow-hidden pt-20 pb-8 sm:h-screen sm:pt-16 sm:pb-0">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 opacity-20"
          style={{
            backgroundImage:
              "radial-gradient(circle at 85% 20%, #fbbf24 0%, transparent 38%), radial-gradient(circle at 15% 85%, #34d399 0%, transparent 40%)",
          }}
        />

        <div className="relative mx-auto w-full max-w-4xl px-4 sm:px-6 lg:px-8">
          <div className="mb-6 flex items-center justify-between gap-4">
            <div className="inline-flex items-center gap-2 rounded-full border border-amber-300/35 bg-amber-400/15 px-3.5 py-1.5 text-xs font-semibold tracking-wide text-amber-200 uppercase">
              <Compass className="h-3.5 w-3.5" />
              Our Vision
            </div>
            <span className="text-[11px] font-medium tracking-wider text-emerald-200/70 uppercase">
              Scroll to read
            </span>
          </div>

          <div className="space-y-4 sm:space-y-6">
            <p className="font-display text-[17px] font-bold leading-snug tracking-tight sm:text-2xl lg:text-[30px]">
              {p1Words.map((word, idx) => (
                <StickyWord
                  key={`p1-${idx}`}
                  word={word}
                  progress={scrollYProgress}
                  range={makeRange()}
                />
              ))}
            </p>

            <p className="text-sm font-medium leading-relaxed sm:text-lg lg:text-xl">
              {p2Words.map((word, idx) => (
                <StickyWord
                  key={`p2-${idx}`}
                  word={word}
                  progress={scrollYProgress}
                  range={makeRange()}
                />
              ))}
            </p>

            <div className="rounded-2xl border-l-4 border-amber-400 bg-white/10 p-4 backdrop-blur-sm sm:p-6">
              <p className="font-display text-base font-extrabold leading-snug sm:text-xl lg:text-2xl">
                {p3Words.map((word, idx) => (
                  <StickyWord
                    key={`p3-${idx}`}
                    word={word}
                    progress={scrollYProgress}
                    range={makeRange()}
                    highlight
                  />
                ))}
              </p>
            </div>
          </div>

          {/* Reading progress bar */}
          <div className="mt-8 h-1 w-full overflow-hidden rounded-full bg-white/15">
            <motion.div
              className="h-full rounded-full bg-gradient-to-r from-emerald-400 via-teal-300 to-amber-400"
              style={{ width: progressWidth }}
            />
          </div>
        </div>
      </div>
    </section>
  );
}
