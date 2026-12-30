"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import type {
  FacilityFeature,
  LandmarkFeature,
  MapMode,
  MapTheme,
  ResidentialAccessFeature,
  RoadObservation,
  RoadSegmentFeature,
  RouteOverlayItem,
  ScenarioOverlayConfig,
  SearchResultItem,
  SelectedLocation,
  VehicleCategory,
  VillageMapCallbacks,
  VillageNetworkData,
} from "../../gis/types";
import { MAP_CONFIG } from "../../gis/constants/mapConfig";
import { useGeolocation } from "../../gis/hooks/useGeolocation";
import { useMapLayers } from "../../gis/hooks/useMapLayers";
import { useMapSelection } from "../../gis/hooks/useMapSelection";
import { useVillageMap } from "../../gis/hooks/useVillageMap";
import { computeBoundsFromGeoJSON } from "../../gis/utils/bounds";
import { formatCoords } from "../../gis/utils/coordinateUtils";
import { snapToNearestNode } from "../../gis/utils/distance";
import { isValidVillageNetwork } from "../../gis/utils/geojsonUtils";
import { FacilityLayer } from "./FacilityLayer";
import { LandmarkLayer } from "./LandmarkLayer";
import { LocationMarker } from "./LocationMarker";
import { MapContainer } from "./MapContainer";
import { MapControls } from "./MapControls";
import { MapErrorState } from "./MapErrorState";
import { MapLegend } from "./MapLegend";
import { MapLoadingState } from "./MapLoadingState";
import { MapPopup } from "./MapPopup";
import { MapSearch } from "./MapSearch";
import { MapToolbar } from "./MapToolbar";
import { ResidentialLayer } from "./ResidentialLayer";
import { RoadDetailsPanel } from "./RoadDetailsPanel";
import { RoadLayer } from "./RoadLayer";
import { RouteLayer } from "./RouteLayer";
import { SimulationLayer } from "./SimulationLayer";
import styles from "./VillageMap.module.css";

export interface VillageMapProps extends VillageMapCallbacks {
  villageId: string;
  network: VillageNetworkData | null | undefined;
  selectedVehicle?: VehicleCategory;
  selectedRoadId?: string | null;
  origin?: SelectedLocation | null;
  destination?: SelectedLocation | null;
  routes?: RouteOverlayItem[];
  activeScenario?: ScenarioOverlayConfig | null;
  mode?: MapMode;
  theme?: MapTheme;
  useOfflineBasemap?: boolean;
  className?: string;
}

type ActivePointPopup =
  | { kind: "facility"; feature: FacilityFeature }
  | { kind: "landmark"; feature: LandmarkFeature }
  | { kind: "residential"; feature: ResidentialAccessFeature }
  | null;

export function VillageMap({
  villageId,
  network,
  selectedVehicle = "ambulance",
  selectedRoadId: controlledRoadId,
  origin: controlledOrigin,
  destination: controlledDestination,
  routes = [],
  activeScenario = null,
  mode = "citizen",
  theme = "light",
  useOfflineBasemap = false,
  className,
  onRoadSelect,
  onLocationSelect,
  onOriginChange,
  onDestinationChange,
  onReportIssue,
  onRouteSelect,
  onRequestRoute,
  onMapReady,
}: VillageMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const scaleControlAddedRef = useRef(false);

  const validNetwork = isValidVillageNetwork(network);

  const bounds = useMemo(() => {
    if (!validNetwork || !network) return null;
    return computeBoundsFromGeoJSON([
      network.nodes,
      network.roads,
      network.facilities,
      network.landmarks,
      network.residentialAccess,
    ]);
  }, [validNetwork, network]);

  const { map, isLoaded, isOfflineFallback, error, warning, styleRevision, resetView, retryInit } =
    useVillageMap({
      containerRef,
      bounds,
      theme,
      useOfflineBasemap,
      onMapReady: () => onMapReady?.(),
    });

  const {
    visibility,
    toggleLayer,
    viewMode,
    setViewMode,
    resetLayers,
    showAllLayers,
  } = useMapLayers(mode);

  const selection = useMapSelection({
    initialRoadId: controlledRoadId ?? null,
    initialOrigin: controlledOrigin ?? null,
    initialDestination: controlledDestination ?? null,
    onRoadSelect,
    onOriginChange,
    onDestinationChange,
  });

  const { geolocation, requestLocation } = useGeolocation(bounds);
  const [hoveredRoadLabel, setHoveredRoadLabel] = useState<string | null>(null);
  const [pointPopup, setPointPopup] = useState<ActivePointPopup>(null);

  const activeRoadId =
    controlledRoadId !== undefined ? controlledRoadId : selection.selectedRoadId;
  const activeOrigin =
    controlledOrigin !== undefined ? controlledOrigin : selection.origin;
  const activeDestination =
    controlledDestination !== undefined ? controlledDestination : selection.destination;

  useEffect(() => {
    if (!map) {
      scaleControlAddedRef.current = false;
      return;
    }
    if (!isLoaded || scaleControlAddedRef.current) return;
    map.addControl(new maplibregl.ScaleControl({ maxWidth: 110, unit: "metric" }), "bottom-left");
    scaleControlAddedRef.current = true;
  }, [map, isLoaded]);

  useEffect(() => {
    if (!map || !validNetwork || !network) return;
    const handleClick = (e: maplibregl.MapMouseEvent) => {
      if (selection.selectionMode === "none") return;
      const snap = snapToNearestNode(
        [e.lngLat.lng, e.lngLat.lat],
        network.nodes,
        MAP_CONFIG.maxSnapDistanceM,
      );
      if (!snap.location) {
        selection.setSnapMessage(snap.rejectedReason);
        return;
      }
      onLocationSelect?.(snap.location);
      if (selection.selectionMode === "origin") {
        selection.setOrigin(snap.location);
      } else {
        selection.setDestination(snap.location);
      }
      selection.setSelectionMode("none");
      selection.setSnapMessage(
        `Snapped to ${snap.location.name} (${snap.location.nodeId}) • ${snap.distanceM} m offset`,
      );
    };
    map.on("click", handleClick);
    return () => {
      map.off("click", handleClick);
    };
  }, [map, validNetwork, network, selection, onLocationSelect]);

  const observationsBySeg = useMemo(() => {
    const out = new Map<string, RoadObservation>();
    if (network?.observations?.observations) {
      for (const obs of network.observations.observations) {
        const prev = out.get(obs.segment_id);
        if (!prev || obs.observed_at > prev.observed_at) {
          out.set(obs.segment_id, obs);
        }
      }
    }
    return out;
  }, [network]);

  const selectedRoadFeature: RoadSegmentFeature | null = useMemo(() => {
    if (!activeRoadId || !network) return null;
    return network.roads.features.find((f) => f.properties.id === activeRoadId) ?? null;
  }, [activeRoadId, network]);

  const handleHoverRoad = useCallback(
    (id: string | null, name?: string | null) => {
      selection.setHoveredRoadId(id);
      setHoveredRoadLabel(id ? `${name ?? "Road"} (${id})` : null);
    },
    [selection],
  );

  const handleSelectRoad = useCallback(
    (id: string) => {
      setPointPopup(null);
      selection.selectRoad(id);
    },
    [selection],
  );

  const handleSelectFacility = useCallback(
    (feature: FacilityFeature) => {
      selection.selectRoad(null);
      setPointPopup({ kind: "facility", feature });
    },
    [selection],
  );

  const handleSelectLandmark = useCallback(
    (feature: LandmarkFeature) => {
      selection.selectRoad(null);
      setPointPopup({ kind: "landmark", feature });
    },
    [selection],
  );

  const handleSelectResidential = useCallback(
    (feature: ResidentialAccessFeature) => {
      selection.selectRoad(null);
      setPointPopup({ kind: "residential", feature });
    },
    [selection],
  );

  const handleSearchSelect = useCallback(
    (item: SearchResultItem) => {
      map?.flyTo({ center: item.coordinates, zoom: 16, duration: 500 });
      if (item.category === "road" && item.segmentId) {
        handleSelectRoad(item.segmentId);
      } else if (item.category === "facility" && network) {
        const f = network.facilities.features.find((x) => x.properties.id === item.id);
        if (f) handleSelectFacility(f);
      } else if (item.category === "landmark" && network) {
        const f = network.landmarks.features.find((x) => x.properties.id === item.id);
        if (f) handleSelectLandmark(f);
      } else if (item.category === "residential" && network) {
        const f = network.residentialAccess.features.find((x) => x.properties.id === item.id);
        if (f) handleSelectResidential(f);
      } else if (item.nodeId) {
        const loc: SelectedLocation = {
          id: item.id,
          name: item.label,
          coordinates: item.coordinates,
          nodeId: item.nodeId,
          type: "junction",
        };
        onLocationSelect?.(loc);
      }
    },
    [map, network, handleSelectRoad, handleSelectFacility, handleSelectLandmark, handleSelectResidential, onLocationSelect],
  );

  const roadToLocation = (road: RoadSegmentFeature, useEnd: boolean): SelectedLocation => {
    const nodeId = useEnd ? road.properties.end_node_id : road.properties.start_node_id;
    const node = network?.nodes.features.find((n) => n.properties.id === nodeId);
    const coords = (node?.geometry.coordinates ??
      road.geometry.coordinates[useEnd ? road.geometry.coordinates.length - 1 : 0]) as [
      number,
      number,
    ];
    return {
      id: road.properties.id,
      name: `${road.properties.name} (${nodeId})`,
      coordinates: [coords[0], coords[1]],
      nodeId,
      type: "junction",
    };
  };

  if (!validNetwork || !network) {
    return (
      <MapContainer theme={theme} className={className}>
        <MapErrorState message={`Village network data for ${villageId} is missing or invalid GeoJSON.`} />
      </MapContainer>
    );
  }

  const hasSimulation = Boolean(activeScenario && activeScenario.affected_segments.length > 0);

  return (
    <MapContainer theme={theme} className={className}>
      <div ref={containerRef} className={styles.canvas} />

      {!isLoaded && !error ? <MapLoadingState /> : null}
      {error ? <MapErrorState message={error} onRetry={retryInit} /> : null}
      {warning && !error ? (
        <div className={styles.statusToast} style={{ position: "absolute", bottom: 12, left: "50%", transform: "translateX(-50%)", zIndex: 13 }} role="status">
          Map warning: {warning}
        </div>
      ) : null}

      <div className={styles.syntheticBadge}>
        SYNTHETIC DEMO DATA • {network.village.name} ({villageId})
      </div>

      {hasSimulation && activeScenario ? (
        <div className={styles.simBanner}>
          SIMULATION ACTIVE: {activeScenario.name} (non-destructive overlay)
        </div>
      ) : null}

      <div className={styles.topLeftStack}>
        <MapSearch network={network} onSelectResult={handleSearchSelect} />
        <MapToolbar
          viewMode={viewMode}
          onViewModeChange={setViewMode}
          selectionMode={selection.selectionMode}
          onSelectionModeChange={selection.setSelectionMode}
          visibility={visibility}
          onToggleLayer={toggleLayer}
          onShowAllLayers={showAllLayers}
          onResetLayers={() => resetLayers(mode)}
          hasOriginOrDestination={Boolean(activeOrigin || activeDestination)}
          onSwapLocations={selection.swapLocations}
          onClearLocations={selection.clearLocations}
        />
        {selection.snapMessage ? (
          <div className={styles.statusToast} role="status">
            {selection.snapMessage}
          </div>
        ) : null}
        {geolocation.message ? (
          <div className={styles.statusToast} role="status">
            {geolocation.message}
          </div>
        ) : null}
        {activeOrigin && activeDestination && onRequestRoute ? (
          <button
            type="button"
            className={`${styles.btn} ${styles.btnActive}`}
            onClick={() => onRequestRoute(activeOrigin, activeDestination, selectedVehicle)}
          >
            Request {selectedVehicle.replace(/_/g, " ")} route
          </button>
        ) : null}
      </div>

      <div className={styles.topRightStack}>
        {isOfflineFallback ? (
          <span className={styles.offlinePill} title="External map tiles unavailable">
            Offline Basemap
          </span>
        ) : null}
        <MapControls
          map={map}
          containerRef={containerRef}
          onResetView={resetView}
          onLocateUser={requestLocation}
          isLocating={geolocation.status === "loading"}
        />
      </div>

      <div className={styles.bottomLeftStack}>
        <MapLegend
          visibility={visibility}
          hasRoutes={routes.length > 0 && visibility.routes}
          hasSimulation={hasSimulation}
        />
      </div>

      {hoveredRoadLabel && !selectedRoadFeature && !pointPopup ? (
        <div className={styles.hoverTooltip}>{hoveredRoadLabel}</div>
      ) : null}

      {selectedRoadFeature ? (
        <RoadDetailsPanel
          road={selectedRoadFeature}
          observation={observationsBySeg.get(selectedRoadFeature.properties.id)}
          selectedVehicle={selectedVehicle}
          onClose={() => selection.selectRoad(null)}
          onSetOrigin={(r) => selection.setOrigin(roadToLocation(r, false))}
          onSetDestination={(r) => selection.setDestination(roadToLocation(r, true))}
          onReportIssue={onReportIssue}
        />
      ) : null}

      {pointPopup?.kind === "facility" ? (
        <MapPopup
          title={pointPopup.feature.properties.name}
          subtitle={`${pointPopup.feature.properties.id} • Facility`}
          details={[
            { label: "Category", value: pointPopup.feature.properties.category.replace(/_/g, " ") },
            { label: "Access Node", value: pointPopup.feature.properties.access_node_id },
            { label: "Coordinates", value: formatCoords(pointPopup.feature.geometry.coordinates as [number, number]) },
            { label: "Source", value: pointPopup.feature.properties.source },
            { label: "Description", value: pointPopup.feature.properties.description },
          ]}
          onClose={() => setPointPopup(null)}
          onSetDestination={() => {
            const p = pointPopup.feature.properties;
            selection.setDestination({
              id: p.id,
              name: p.name,
              coordinates: pointPopup.feature.geometry.coordinates as [number, number],
              nodeId: p.access_node_id,
              type: "facility",
            });
            setPointPopup(null);
          }}
        />
      ) : null}

      {pointPopup?.kind === "landmark" ? (
        <MapPopup
          title={pointPopup.feature.properties.name}
          subtitle={`${pointPopup.feature.properties.id} • Landmark`}
          details={[
            { label: "Category", value: pointPopup.feature.properties.category.replace(/_/g, " ") },
            { label: "Aliases", value: [...(pointPopup.feature.properties.local_aliases ?? []), ...(pointPopup.feature.properties.hindi_aliases ?? [])].join(", ") || "None" },
            { label: "Node", value: pointPopup.feature.properties.node_id },
            { label: "Source", value: pointPopup.feature.properties.source },
          ]}
          onClose={() => setPointPopup(null)}
          onSetDestination={() => {
            const p = pointPopup.feature.properties;
            selection.setDestination({
              id: p.id,
              name: p.name,
              coordinates: pointPopup.feature.geometry.coordinates as [number, number],
              nodeId: p.node_id,
              type: "landmark",
            });
            setPointPopup(null);
          }}
        />
      ) : null}

      {pointPopup?.kind === "residential" ? (
        <MapPopup
          title={pointPopup.feature.properties.name}
          subtitle={`${pointPopup.feature.properties.id} • Synthetic Access`}
          details={[
            { label: "Cluster", value: pointPopup.feature.properties.cluster },
            { label: "Node", value: pointPopup.feature.properties.node_id },
            { label: "Source", value: pointPopup.feature.properties.source },
          ]}
          onClose={() => setPointPopup(null)}
          onSetDestination={() => {
            const p = pointPopup.feature.properties;
            selection.setDestination({
              id: p.id,
              name: p.name,
              coordinates: pointPopup.feature.geometry.coordinates as [number, number],
              nodeId: p.node_id,
              type: "residential",
            });
            setPointPopup(null);
          }}
        />
      ) : null}

      <RoadLayer
        map={map}
        styleRevision={styleRevision}
        roads={network.roads}
        observations={network.observations?.observations}
        criticalSegmentIds={network.criticalSegmentIds}
        theme={theme}
        visibility={visibility}
        selectedRoadId={activeRoadId}
        hoveredRoadId={selection.hoveredRoadId}
        onHoverRoad={handleHoverRoad}
        onSelectRoad={handleSelectRoad}
      />
      <SimulationLayer
        map={map}
        styleRevision={styleRevision}
        roads={network.roads}
        nodes={network.nodes}
        scenario={activeScenario}
        visible={visibility.simulation}
      />
      <RouteLayer
        map={map}
        styleRevision={styleRevision}
        routes={routes}
        visible={visibility.routes}
        onSelectRoute={onRouteSelect}
      />
      <ResidentialLayer
        map={map}
        styleRevision={styleRevision}
        nodes={network.nodes}
        residentialAccess={network.residentialAccess}
        theme={theme}
        showResidential={visibility.residential}
        showJunctions={visibility.junctions}
        showNodeLabels={visibility.nodeLabels}
        onSelectResidential={handleSelectResidential}
      />
      <LandmarkLayer
        map={map}
        styleRevision={styleRevision}
        landmarks={network.landmarks}
        theme={theme}
        visible={visibility.landmarks}
        onSelectLandmark={handleSelectLandmark}
      />
      <FacilityLayer
        map={map}
        styleRevision={styleRevision}
        facilities={network.facilities}
        theme={theme}
        visible={visibility.facilities}
        onSelectFacility={handleSelectFacility}
      />
      <LocationMarker
        map={map}
        coordinates={activeOrigin?.coordinates ?? null}
        variant="origin"
        label="Origin"
      />
      <LocationMarker
        map={map}
        coordinates={activeDestination?.coordinates ?? null}
        variant="destination"
        label="Destination"
      />
      <LocationMarker
        map={map}
        coordinates={geolocation.coordinates}
        variant="gps"
        label="GPS Location"
      />
    </MapContainer>
  );
}
