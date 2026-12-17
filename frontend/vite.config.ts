import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// The browser only ever calls the MIS BFF. In development Vite proxies /api to
// the BFF (uv run uvicorn mis.bff.main:app, port 8000); DeerFlow is never exposed.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: process.env.MIS_BFF_URL ?? "http://127.0.0.1:8000", changeOrigin: false },
    },
  },
  test: { environment: "node" },
});
