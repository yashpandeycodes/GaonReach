"use client";

import { useMemo, useState } from "react";
import type {
  MapMode,
  MapTheme,
  RouteOverlayItem,
  ScenarioOverlayConfig,
  SelectedLocation,
  VehicleCategory,
  VillageNetworkData,
} from "../../gis/types";
import { buildFixtureLineStringFromSegments } from "../../gis/utils/geojsonUtils";
import { formatDistanceM } from "../../gis/utils/distance";
import { VillageMap } from "./VillageMap";

export interface PrecomputedRouteEntry {
  o: string;
  d: string;
  s: string[];
  r: number[];
  m: number;
}

export interface PrecomputedRoutesIndex {
  village_id: string;
  provenance: string;
  is_vehicle_aware: boolean;
  algorithm: string;
  pair_count: number;
  pairs: Record<string, PrecomputedRouteEntry>;
}

export interface MapPreviewProps {
  network: VillageNetworkData;
  scenarios: Record<string, ScenarioOverlayConfig>;
  precomputedRoutes?: PrecomputedRoutesIndex | null;
}

/**
 * Compact standalone testing wrapper that exercises the real ``VillageMap``.
 * Uses precomputed Python NetworkX Dijkstra outputs when supplied — does NOT
 * pretend a live backend API is connected.
 */
export function MapPreview({
  network,
  scenarios,
  precomputedRoutes = null,
}: MapPreviewProps) {
  const [mode, setMode] = useState<MapMode>("emergency");
  const [vehicle, setVehicle] = useState<VehicleCategory>("ambulance");
  const [theme, setTheme] = useState<MapTheme>("light");
  const [scenarioKey, setScenarioKey] = useState<string>("none");
  const [originNodeId, setOriginNodeId] = useState<string>("N-001");
  const [destNodeId, setDestNodeId] = useState<string>("N-011");
  const [activeRoute, setActiveRoute] = useState<RouteOverlayItem | null>(null);
  const [routeMessage, setRouteMessage] = useState<string | null>(null);

  const activeScenario = scenarioKey === "none" ? null : scenarios[scenarioKey] ?? null;

  const nodeById = useMemo(
    () => new Map(network.nodes.features.map((f) => [f.properties.id, f])),
    [network.nodes.features],
  );
  const roadById = useMemo(
    () => new Map(network.roads.features.map((f) => [f.properties.id, f])),
    [network.roads.features],
  );

  const makeLocation = (nodeId: string): SelectedLocation | null => {
    const feat = nodeById.get(nodeId);
    if (!feat) return null;
    return {
      id: feat.properties.id,
      name: feat.properties.name,
      coordinates: [feat.geometry.coordinates[0], feat.geometry.coordinates[1]],
      nodeId: feat.properties.id,
      type: feat.properties.is_entry_point ? "entrance" : "junction",
    };
  };

  const originLoc = useMemo(() => makeLocation(originNodeId), [originNodeId, nodeById]);
  const destLoc = useMemo(() => makeLocation(destNodeId), [destNodeId, nodeById]);

  const clearRoute = () => {
    setActiveRoute(null);
    setRouteMessage(null);
  };

  const handleCalculate = () => {
    if (!precomputedRoutes) {
      setActiveRoute(null);
      setRouteMessage("No precomputed Python route index loaded.");
      return;
    }
    if (originNodeId === destNodeId) {
      setActiveRoute(null);
      setRouteMessage(`Origin and destination are both ${originNodeId} (0 m).`);
      return;
    }
    const entry = precomputedRoutes.pairs[`${originNodeId}__${destNodeId}`];
    if (!entry) {
      setActiveRoute(null);
      setRouteMessage(`No route found between ${originNodeId} and ${destNodeId}.`);
      return;
    }
    const geom = buildFixtureLineStringFromSegments(network, entry.s);
    if (!geom) {
      setActiveRoute(null);
      setRouteMessage("Unable to reconstruct continuous LineString from route segments.");
      return;
    }
    setActiveRoute({
      id: `ref_${originNodeId}_${destNodeId}`,
      label: `Precomputed Dijkstra (${originNodeId} → ${destNodeId})`,
      role: "reference",
      geometry: geom,
      segmentIds: entry.s,
      totalDistanceM: entry.m,
      isFixture: false,
      isSimulated: false,
      explanation: `Distance-only precomputed Python ${precomputedRoutes.algorithm.toUpperCase()} route (${entry.m.toFixed(2)} m across ${entry.s.length} segments). Vehicle suitability not yet applied.`,
      uncertaintyFlags: ["distance_only_reference_route"],
    });
    setRouteMessage(null);
  };

  const handleSwap = () => {
    setOriginNodeId(destNodeId);
    setDestNodeId(originNodeId);
    clearRoute();
  };

  const sortedNodes = useMemo(
    () =>
      [...network.nodes.features].sort((a, b) =>
        a.properties.id.localeCompare(b.properties.id),
      ),
    [network.nodes.features],
  );

  const orderedRoadNames = activeRoute
    ? activeRoute.segmentIds.map((id) => {
        const road = roadById.get(id);
        return road ? `${road.properties.name} (${id})` : id;
      })
    : [];

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        height: "100vh",
        background: theme === "dark" ? "#020617" : "#f8fafc",
        color: theme === "dark" ? "#f8fafc" : "#0f172a",
        fontFamily: "system-ui, -apple-system, Segoe UI, sans-serif",
      }}
    >
      <div
        style={{
          padding: "8px 14px",
          borderBottom: "1px solid #cbd5e1",
          display: "flex",
          flexWrap: "wrap",
          gap: 8,
          alignItems: "center",
          fontSize: 12,
        }}
      >
        <strong>GaonReach MapPreview (Phase 3)</strong>
        <label>
          Origin:{" "}
          <select
            value={originNodeId}
            onChange={(e) => {
              setOriginNodeId(e.target.value);
              clearRoute();
            }}
          >
            {sortedNodes.map((n) => (
              <option key={n.properties.id} value={n.properties.id}>
                {n.properties.id} — {n.properties.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Dest:{" "}
          <select
            value={destNodeId}
            onChange={(e) => {
              setDestNodeId(e.target.value);
              clearRoute();
            }}
          >
            {sortedNodes.map((n) => (
              <option key={n.properties.id} value={n.properties.id}>
                {n.properties.id} — {n.properties.name}
              </option>
            ))}
          </select>
        </label>
        <button type="button" onClick={handleCalculate}>
          Calculate Route
        </button>
        <button type="button" onClick={handleSwap}>
          Swap
        </button>
        <button type="button" onClick={clearRoute}>
          Clear Route
        </button>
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
        <button type="button" onClick={() => setTheme((t) => (t === "light" ? "dark" : "light"))}>
          Theme: {theme}
        </button>
      </div>

      {activeRoute || routeMessage ? (
        <div
          style={{
            padding: "6px 14px",
            borderBottom: "1px solid #cbd5e1",
            fontSize: 12,
            background: theme === "dark" ? "#0f172a" : "#eff6ff",
            color: theme === "dark" ? "#e2e8f0" : "#1e3a8a",
          }}
        >
          {activeRoute ? (
            <>
              <strong>
                {originLoc?.name ?? originNodeId} → {destLoc?.name ?? destNodeId}
              </strong>{" "}
              • {formatDistanceM(activeRoute.totalDistanceM)} • {activeRoute.segmentIds.length}{" "}
              segments • Precomputed Python Dijkstra (distance-only reference)
              <div style={{ fontSize: 11, opacity: 0.85, marginTop: 2 }}>
                Roads: {orderedRoadNames.join(" → ")}
              </div>
            </>
          ) : (
            <span>{routeMessage}</span>
          )}
        </div>
      ) : null}

      <div style={{ flex: 1, minHeight: 0, padding: 8 }}>
        <VillageMap
          villageId={network.village.village_id}
          network={network}
          selectedVehicle={vehicle}
          origin={originLoc}
          destination={destLoc}
          routes={activeRoute ? [activeRoute] : []}
          activeScenario={activeScenario}
          mode={mode}
          theme={theme}
          useOfflineBasemap
          onOriginChange={(loc) => {
            if (loc) {
              setOriginNodeId(loc.nodeId);
              clearRoute();
            }
          }}
          onDestinationChange={(loc) => {
            if (loc) {
              setDestNodeId(loc.nodeId);
              clearRoute();
            }
          }}
          onRequestRoute={handleCalculate}
        />
      </div>
    </div>
  );
}
