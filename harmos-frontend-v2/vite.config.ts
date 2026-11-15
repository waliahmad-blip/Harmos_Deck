import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";

const gateway = {
  "/v1": { target: "http://127.0.0.1:8002", changeOrigin: true, ws: true },
  "/healthz": { target: "http://127.0.0.1:8002", changeOrigin: true },
  "/api": { target: "http://127.0.0.1:8002", changeOrigin: true },
};

export default defineConfig({
  plugins: [svelte()],
  server: {
    port: 3001,
    proxy: gateway,
  },
  preview: {
    proxy: gateway,
  },
  build: {
    target: "es2022",
    sourcemap: false,
    chunkSizeWarningLimit: 600,
  },
});
