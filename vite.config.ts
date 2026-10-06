import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";

export default defineConfig({
  plugins: [svelte()],
  server: {
    port: 3001,
    proxy: {
      "/v1": { target: "http://127.0.0.1:8002", changeOrigin: true },
      "/healthz": { target: "http://127.0.0.1:8002", changeOrigin: true },
      "/api": { target: "http://127.0.0.1:8002", changeOrigin: true },
    },
  },
  build: {
    target: "es2022",
    sourcemap: false,
    chunkSizeWarningLimit: 600,
    rollupOptions: {
      output: {
        manualChunks(id: string) {
          if (id.includes("node_modules/three")) return "three-engine";
          if (id.includes("node_modules/gsap")) return "gsap";
        },
      },
    },
  },
});
