"use client";

import { useState } from "react";
import { LiveIndiaMap } from "@/components/maps/live-india-map";
import { VillageRoadIntelligence } from "@/components/emergency/village-road-intelligence";

export default function EmergencyRoadIntelligencePage() {
  const [view, setView] = useState<"india" | "detailed">("india");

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
          Live India Emergency Map
        </button>
        <button
          type="button"
          onClick={() => setView("detailed")}
          className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold transition cursor-pointer ${
            view === "detailed"
              ? "bg-emerald-700 text-white"
              : "text-slate-600 hover:text-slate-900"
          }`}
        >
          Detailed Segment Inspector (V-001)
        </button>
      </div>

      {view === "india" ? (
        <LiveIndiaMap
          title="Live India Emergency Access & Routing"
          eyebrow="Emergency Responder Intelligence · Pan-India OpenStreetMap + OSRM"
          defaultFloodLevel={0}
          defaultVehicle="ambulance"
        />
      ) : (
        <VillageRoadIntelligence />
      )}
    </div>
  );
}
