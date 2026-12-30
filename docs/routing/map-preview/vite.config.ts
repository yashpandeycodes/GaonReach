import path from "node:path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const repoRoot = path.resolve(__dirname, "../../..");

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@maps": path.resolve(repoRoot, "frontend/src/components/maps"),
      "@gis": path.resolve(repoRoot, "frontend/src/gis"),
      "@datasets": path.resolve(repoRoot, "datasets/gis"),
      react: path.resolve(__dirname, "node_modules/react"),
      "react-dom": path.resolve(__dirname, "node_modules/react-dom"),
      "maplibre-gl": path.resolve(__dirname, "node_modules/maplibre-gl"),
    },
  },
  server: {
    fs: {
      allow: [repoRoot],
    },
  },
});
