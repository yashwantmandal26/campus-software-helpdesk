import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// React ONLY calls our FastAPI backend (/api -> http://127.0.0.1:8001).
// Frappe Helpdesk runs on port 8000 and is never accessed by the browser.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8001",
        changeOrigin: true,
      },
    },
  },
  preview: {
    port: 4173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8001",
        changeOrigin: true,
      },
    },
  },
});
