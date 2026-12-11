import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5188,
    strictPort: true,
    proxy: { "/api": "http://127.0.0.1:8018" },
  },
  preview: {
    port: 4188,
    strictPort: true,
    proxy: { "/api": "http://127.0.0.1:8018" },
  },
  build: {
    // MapLibre's WebGL engine is deliberately isolated in its own vendor chunk.
    chunkSizeWarningLimit: 1100,
    rollupOptions: {
      output: {
        manualChunks: { map: ["maplibre-gl"], react: ["react", "react-dom"] },
      },
    },
  },
});
