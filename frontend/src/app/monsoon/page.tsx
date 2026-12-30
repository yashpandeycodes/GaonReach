"use client";

import { useState } from "react";
import { LiveIndiaMap } from "@/components/maps/live-india-map";
import { MonsoonSimulatorWorkspace } from "@/components/emergency/monsoon-simulator-workspace";

export default function MonsoonSimulatorPage() {
  const [view, setView] = useState<"india" | "presets">("india");

  return (
    <div className="space-y-4">
      <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 shadow-xs">
        <button
          type="button"
          onClick={() => setView("india")}
          className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold transition cursor-pointer ${
            view === "india"
              ? "bg-emerald-700 text-white"
              : "text-slate-600 hover:text-slate-900"
          }`}
        >
          Live India Monsoon Simulator
        </button>
        <button
          type="button"
          onClick={() => setView("presets")}
          className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold transition cursor-pointer ${
            view === "presets"
              ? "bg-emerald-700 text-white"
              : "text-slate-600 hover:text-slate-900"
          }`}
        >
          Saved Scenario Presets (V-001)
        </button>
      </div>

      {view === "india" ? (
        <LiveIndiaMap
          title="Live India Monsoon Reachability Simulator"
          eyebrow="Live Open-Meteo Weather + OSRM + Vehicle Passability Engine"
          defaultFloodLevel={50}
          defaultVehicle="ambulance"
        />
      ) : (
        <MonsoonSimulatorWorkspace />
      )}
    </div>
  );
}
