"use client";

import { useMemo, useState } from "react";
import type { SearchResultItem, VillageNetworkData } from "../../gis/types";
import { searchVillageFeatures } from "../../gis/utils/featureFilters";
import styles from "./VillageMap.module.css";

export interface MapSearchProps {
  network: VillageNetworkData;
  onSelectResult: (item: SearchResultItem) => void;
}

export function MapSearch({ network, onSelectResult }: MapSearchProps) {
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);

  const results = useMemo(
    () => searchVillageFeatures(network, query),
    [network, query],
  );

  const handleChoose = (item: SearchResultItem) => {
    setQuery(item.label);
    setOpen(false);
    onSelectResult(item);
  };

  return (
    <div className={styles.panel} style={{ padding: 8 }}>
      <div className={styles.searchInputWrap}>
        <span aria-hidden="true" style={{ fontSize: 13, opacity: 0.65 }}>
          ⌕
        </span>
        <input
          type="search"
          className={styles.searchInput}
          placeholder="Search road, ID, facility, alias…"
          aria-label="Search village features"
          value={query}
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
          }}
        />
        {query ? (
          <button
            type="button"
            className={styles.btn}
            style={{ padding: "2px 6px", minHeight: 24, border: "none" }}
            onClick={() => {
              setQuery("");
              setOpen(false);
            }}
            aria-label="Clear search"
          >
            ×
          </button>
        ) : null}
      </div>

      {open && query.trim().length > 0 ? (
        <div className={styles.searchResults} role="listbox" aria-label="Search results">
          {results.length === 0 ? (
            <div style={{ fontSize: 12, padding: 8, color: "#64748b" }}>
              No matching road, facility, landmark, or node found.
            </div>
          ) : (
            results.map((item) => (
              <button
                key={`${item.category}-${item.id}`}
                type="button"
                role="option"
                className={styles.searchItem}
                onClick={() => handleChoose(item)}
              >
                <span className={styles.searchTitle}>{item.label}</span>
                <span className={styles.searchSub}>{item.subtitle}</span>
              </button>
            ))
          )}
        </div>
      ) : null}
    </div>
  );
}
