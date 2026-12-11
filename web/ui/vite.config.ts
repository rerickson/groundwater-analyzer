import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The UI calls /api/...; in development Vite forwards those requests to the
// local GroundFlow Pro server (python -m groundflow_server, port 8000).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": { target: "http://127.0.0.1:8000", changeOrigin: true } },
  },
  build: { chunkSizeWarningLimit: 6000 },
});
