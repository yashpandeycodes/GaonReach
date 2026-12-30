"use client";

import { useMemo, useState } from "react";
import type {
  MapMode,
  MapTheme,
  RouteOverlayItem,
  ScenarioOverlayConfig,
  VehicleCategory,
  VillageNetworkData,
} from "../../gis/types";
import { buildFixtureLineStringFromSegments } from "../../gis/utils/geojsonUtils";
import { VillageMap } from "./VillageMap";

export interface MapPreviewProps {
  network: VillageNetworkData;
  scenarios: Record<string, ScenarioOverlayConfig>;
}

/**
 * Compact standalone testing wrapper that exercises the real ``VillageMap``.
 * Not a competing application dashboard.
 */
export function MapPreview({ network, scenarios }: MapPreviewProps) {
  const [mode, setMode] = useState<MapMode>("emergency");
  const [vehicle, setVehicle] = useState<VehicleCategory>("ambulance");
  const [theme, setTheme] = useState<MapTheme>("light");
  const [scenarioKey, setScenarioKey] = useState<string>("none");
  const [showFixtureRoute, setShowFixtureRoute] = useState(false);

  const activeScenario = scenarioKey === "none" ? null : scenarios[scenarioKey] ?? null;

  const fixtureRoutes = useMemo<RouteOverlayItem[]>(() => {
    if (!showFixtureRoute) return [];
    const primaryGeom = buildFixtureLineStringFromSegments(network, [
      "R-001",
      "R-002",
      "R-003",
      "R-004",
      "R-029",
    ]);
    const refGeom = buildFixtureLineStringFromSegments(network, [
      "R-001",
      "R-023",
      "R-024",
      "R-028",
      "R-027",
    ]);
    const list: RouteOverlayItem[] = [];
    if (primaryGeom) {
      list.push({
        id: "fixture_detour",
        label: "Dry Detour Fixture (Phase 1 verified)",
        role: "primary",
        geometry: primaryGeom,
        segmentIds: ["R-001", "R-002", "R-003", "R-004", "R-029"],
        totalDistanceM: 1045.26,
        isFixture: true,
        isSimulated: true,
      });
    }
    if (refGeom) {
      list.push({
        id: "fixture_baseline",
        label: "Baseline Pond-Side Fixture (Phase 1 verified)",
        role: "alternative",
        geometry: refGeom,
        segmentIds: ["R-001", "R-023", "R-024", "R-028", "R-027"],
        totalDistanceM: 976.63,
        isFixture: true,
      });
    }
    return list;
  }, [network, showFixtureRoute]);

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100vh", background: theme === "dark" ? "#020617" : "#f8fafc", color: theme === "dark" ? "#f8fafc" : "#0f172a" }}>
      <div style={{ padding: "8px 14px", borderBottom: "1px solid #cbd5e1", display: "flex", flexWrap: "wrap", gap: 10, alignItems: "center", fontSize: 12 }}>
        <strong>GaonReach MapPreview (Member 4)</strong>
        <label>
          Mode:{" "}
          <select value={mode} onChange={(e) => setMode(e.target.value as MapMode)}>
            <option value="citizen">citizen</option>
            <option value="emergency">emergency</option>
            <option value="admin">admin</option>
            <option value="simulation">simulation</option>
            <option value="preview">preview</option>
          </select>
        </label>
        <label>
          Vehicle:{" "}
          <select value={vehicle} onChange={(e) => setVehicle(e.target.value as VehicleCategory)}>
            <option value="ambulance">ambulance</option>
            <option value="car">car</option>
            <option value="two_wheeler">two_wheeler</option>
            <option value="fire_truck">fire_truck</option>
          </select>
        </label>
        <label>
          Scenario:{" "}
          <select value={scenarioKey} onChange={(e) => setScenarioKey(e.target.value)}>
            <option value="none">None (Live baseline)</option>
            {Object.keys(scenarios).map((k) => (
              <option key={k} value={k}>
                {scenarios[k].name}
              </option>
            ))}
          </select>
        </label>
        <label>
          <input
            type="checkbox"
            checked={showFixtureRoute}
            onChange={(e) => setShowFixtureRoute(e.target.checked)}
          />{" "}
          Show route fixture
        </label>
        <button type="button" onClick={() => setTheme((t) => (t === "light" ? "dark" : "light"))}>
          Theme: {theme}
        </button>
      </div>
      <div style={{ flex: 1, minHeight: 0, padding: 8 }}>
        <VillageMap
          villageId={network.village.village_id}
          network={network}
          selectedVehicle={vehicle}
          routes={fixtureRoutes}
          activeScenario={activeScenario}
          mode={mode}
          theme={theme}
          useOfflineBasemap
        />
      </div>
    </div>
  );
}
