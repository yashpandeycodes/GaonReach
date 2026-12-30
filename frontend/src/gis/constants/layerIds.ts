export const SOURCE_IDS = {
  roads: "gaonreach-roads-src",
  nodes: "gaonreach-nodes-src",
  facilities: "gaonreach-facilities-src",
  landmarks: "gaonreach-landmarks-src",
  residential: "gaonreach-residential-src",
  routes: "gaonreach-routes-src",
  simulation: "gaonreach-simulation-src",
  simulationNodes: "gaonreach-simulation-nodes-src",
} as const;

export const LAYER_IDS = {
  roadsCasing: "gaonreach-roads-casing",
  roadsBase: "gaonreach-roads-base",
  roadsAgricultural: "gaonreach-roads-agricultural",
  roadsCondition: "gaonreach-roads-condition",
  roadsCritical: "gaonreach-roads-critical",
  roadsWaterlogging: "gaonreach-roads-waterlogging",
  roadsHover: "gaonreach-roads-hover",
  roadsSelected: "gaonreach-roads-selected",
  roadsHit: "gaonreach-roads-hit",
  roadLabels: "gaonreach-road-labels",

  simulationCasing: "gaonreach-simulation-casing",
  simulationOverlay: "gaonreach-simulation-overlay",
  simulationDisconnectedNodes: "gaonreach-simulation-disconnected-nodes",

  routesCasing: "gaonreach-routes-casing",
  routesReference: "gaonreach-routes-reference",
  routesAlternative: "gaonreach-routes-alternative",
  routesPrimary: "gaonreach-routes-primary",
  routesRestricted: "gaonreach-routes-restricted",

  nodesBase: "gaonreach-nodes-base",
  nodesSpecial: "gaonreach-nodes-special",
  nodeLabels: "gaonreach-node-labels",

  residentialCircles: "gaonreach-residential-circles",
  landmarksCircles: "gaonreach-landmarks-circles",
  facilitiesCircles: "gaonreach-facilities-circles",
} as const;
