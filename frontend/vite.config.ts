import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The dashboard is a separate service. In development it proxies /api to the
// FastAPI backend so the frontend can be deployed independently in production.
const proxy = {
  "/api": {
    target: "http://127.0.0.1:8000",
    changeOrigin: true,
  },
};

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy,
  },
  preview: {
    port: 4173,
    proxy,
  },
});
