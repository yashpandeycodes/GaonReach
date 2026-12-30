import type { SearchResultItem, VillageNetworkData } from "../types";

/**
 * Case-insensitive partial local search across roads, facilities, landmarks
 * (including local and Hindi aliases), residential access points, and nodes.
 */
export function searchVillageFeatures(
  network: VillageNetworkData,
  rawQuery: string,
  limit = 16,
): SearchResultItem[] {
  const query = rawQuery.trim().toLowerCase();
  if (!query) return [];

  const results: SearchResultItem[] = [];

  for (const feat of network.facilities.features) {
    const p = feat.properties;
    const hay = `${p.id} ${p.name} ${p.category} ${p.description}`.toLowerCase();
    if (hay.includes(query)) {
      results.push({
        id: p.id,
        label: p.name,
        subtitle: `${p.id} • Facility (${p.category.replace(/_/g, " ")})`,
        category: "facility",
        coordinates: [feat.geometry.coordinates[0], feat.geometry.coordinates[1]],
        nodeId: p.access_node_id,
      });
    }
  }

  for (const feat of network.landmarks.features) {
    const p = feat.properties;
    const aliases = [...(p.local_aliases ?? []), ...(p.hindi_aliases ?? [])].join(" ");
    const hay = `${p.id} ${p.name} ${aliases} ${p.category}`.toLowerCase();
    if (hay.includes(query)) {
      results.push({
        id: p.id,
        label: p.name,
        subtitle: `${p.id} • Landmark${p.local_aliases?.length ? ` (${p.local_aliases[0]})` : ""}`,
        category: "landmark",
        coordinates: [feat.geometry.coordinates[0], feat.geometry.coordinates[1]],
        nodeId: p.node_id,
      });
    }
  }

  for (const feat of network.roads.features) {
    const p = feat.properties;
    const hay = `${p.id} ${p.name} ${p.road_type} ${p.surface ?? ""}`.toLowerCase();
    if (hay.includes(query)) {
      const coords = feat.geometry.coordinates;
      const mid = coords[Math.floor(coords.length / 2)];
      results.push({
        id: p.id,
        label: p.name,
        subtitle: `${p.id} • ${Math.round(p.length_m)} m ${p.road_type.replace(/_/g, " ")}`,
        category: "road",
        coordinates: [mid[0], mid[1]],
        segmentId: p.id,
      });
    }
  }

  for (const feat of network.residentialAccess.features) {
    const p = feat.properties;
    const hay = `${p.id} ${p.name} ${p.cluster}`.toLowerCase();
    if (hay.includes(query)) {
      results.push({
        id: p.id,
        label: p.name,
        subtitle: `${p.id} • ${p.cluster}`,
        category: "residential",
        coordinates: [feat.geometry.coordinates[0], feat.geometry.coordinates[1]],
        nodeId: p.node_id,
      });
    }
  }

  for (const feat of network.nodes.features) {
    const p = feat.properties;
    const hay = `${p.id} ${p.name} ${p.node_type}`.toLowerCase();
    if (hay.includes(query)) {
      results.push({
        id: p.id,
        label: p.name,
        subtitle: `${p.id} • ${p.node_type.replace(/_/g, " ")}`,
        category: "junction",
        coordinates: [feat.geometry.coordinates[0], feat.geometry.coordinates[1]],
        nodeId: p.id,
      });
    }
  }

  return results.slice(0, limit);
}
