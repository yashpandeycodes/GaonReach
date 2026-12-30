import type { Map as MapLibreMap } from "maplibre-gl";

/**
 * Checks whether a MapLibre map's style definition is parsed and safe for
 * adding/updating custom GeoJSON sources and layers.
 *
 * Unlike `map.isStyleLoaded()` alone — which returns `false` while external
 * raster tiles (e.g. OpenStreetMap) are still fetching — checking the parsed
 * style object lets custom vector layers register immediately after `style.load`.
 */
export function hasLoadedStyle(map: MapLibreMap): boolean {
  try {
    if (map.isStyleLoaded()) return true;
    const style = map.getStyle();
    return Boolean(style && Array.isArray(style.layers) && style.layers.length > 0);
  } catch {
    return false;
  }
}

/**
 * Runs a source/layer registration callback as soon as the MapLibre style is
 * ready, retrying cleanly on the next `style.load` (and `idle` fallback) if
 * `setStyle()` is still in flight. Returns a cleanup function that cancels any
 * pending listeners and runs the callback's optional teardown.
 */
export function runWhenStyleReady(
  map: MapLibreMap,
  register: () => (() => void) | void,
): () => void {
  let cancelled = false;
  let teardown: (() => void) | void;
  let listening = false;

  const cleanupListeners = () => {
    if (!listening) return;
    listening = false;
    map.off("style.load", tryRegister);
    map.off("idle", tryRegister);
  };

  const tryRegister = () => {
    if (cancelled) return;
    if (!hasLoadedStyle(map)) {
      if (!listening) {
        listening = true;
        map.on("style.load", tryRegister);
        map.on("idle", tryRegister);
      }
      return;
    }

    cleanupListeners();
    try {
      teardown = register();
    } catch (err) {
      // If MapLibre reports the style is still transitioning during a rapid
      // setStyle() switch, retry on the next style.load / idle tick.
      const msg = err instanceof Error ? err.message : "";
      if (msg.toLowerCase().includes("style is not done loading")) {
        listening = true;
        map.on("style.load", tryRegister);
        map.on("idle", tryRegister);
        return;
      }
      console.error("[GaonReach MapLibre] Failed to register GIS layer:", err);
    }
  };

  tryRegister();

  return () => {
    cancelled = true;
    cleanupListeners();
    if (typeof teardown === "function") {
      teardown();
    }
  };
}
