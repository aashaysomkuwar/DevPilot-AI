import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";
const proxy = {
  "/api": {
    target: process.env.API_PROXY || "http://127.0.0.1:8000",
    changeOrigin: true,
  },
};
export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@": path.resolve(__dirname, "src") } },
  server: { proxy },
  preview: { proxy },
  build: { chunkSizeWarningLimit: 3500 },
});
