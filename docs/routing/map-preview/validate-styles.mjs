import path from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { validateStyleMin } from "@maplibre/maplibre-gl-style-spec";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, "../../..");

const entrySource = `
  export { buildRoadLayerSpecs } from "./frontend/src/gis/layers/roadStyles";
  export { buildRouteLayerSpecs } from "./frontend/src/gis/layers/routeStyles";
  export { buildMarkerCircleLayers } from "./frontend/src/gis/layers/markerStyles";
  export { createOfflineBaseStyle, createOsmRasterStyle } from "./frontend/src/gis/constants/mapConfig";
  export { SOURCE_IDS } from "./frontend/src/gis/constants/layerIds";
`;

const result = await build({
  stdin: {
    contents: entrySource,
    resolveDir: repoRoot,
    loader: "ts",
  },
  bundle: true,
  write: false,
  format: "esm",
  platform: "node",
  external: ["maplibre-gl"],
});

const code = result.outputFiles[0].text;
const modUrl = `data:text/javascript;base64,${Buffer.from(code).toString("base64")}`;
const mod = await import(modUrl);

const emptyGeoJson = { type: "FeatureCollection", features: [] };

function assertNoDataDrivenDasharray(layers) {
  for (const layer of layers) {
    const dash = layer?.paint?.["line-dasharray"];
    if (dash !== undefined) {
      if (!Array.isArray(dash) || !dash.every((n) => typeof n === "number")) {
        throw new Error(
          `Layer "${layer.id}" has unsupported non-constant line-dasharray: ${JSON.stringify(dash)}`,
        );
      }
    }
  }
}

for (const theme of ["light", "dark"]) {
  for (const baseStyle of [mod.createOfflineBaseStyle(theme), mod.createOsmRasterStyle(theme)]) {
    const customLayers = [
      ...mod.buildRoadLayerSpecs(theme),
      ...mod.buildMarkerCircleLayers(theme),
      ...mod.buildRouteLayerSpecs(),
    ];

    assertNoDataDrivenDasharray(customLayers);

    const fullStyle = {
      ...baseStyle,
      sources: {
        ...baseStyle.sources,
        [mod.SOURCE_IDS.roads]: { type: "geojson", data: emptyGeoJson },
        [mod.SOURCE_IDS.nodes]: { type: "geojson", data: emptyGeoJson },
        [mod.SOURCE_IDS.facilities]: { type: "geojson", data: emptyGeoJson },
        [mod.SOURCE_IDS.landmarks]: { type: "geojson", data: emptyGeoJson },
        [mod.SOURCE_IDS.residential]: { type: "geojson", data: emptyGeoJson },
        [mod.SOURCE_IDS.routes]: { type: "geojson", data: emptyGeoJson },
      },
      layers: [...baseStyle.layers, ...customLayers],
    };

    const errors = validateStyleMin(fullStyle);
    if (errors.length > 0) {
      throw new Error(
        `MapLibre style validation failed (${theme} / ${baseStyle.name}):\n` +
          errors.map((e) => `  - ${e.message}`).join("\n"),
      );
    }
  }
}

console.log("MapLibre style validation passed (light/dark x offline/OSM, all layers valid).");
