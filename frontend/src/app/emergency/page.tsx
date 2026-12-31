"use client";

import { LiveIndiaMap } from "@/components/maps/live-india-map";

export default function EmergencyRoadIntelligencePage() {
  return (
    <LiveIndiaMap
      title="Live India Emergency Access & Routing"
      eyebrow="Emergency Responder Intelligence · Pan-India OpenStreetMap + OSRM"
      defaultFloodLevel={0}
      defaultVehicle="ambulance"
    />
  );
}
