import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import { existsSync, readFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";

// HTTPS for the LAN preview: the microphone needs a secure origin. Certificate is local, never in the repo.
const tlsDir = join(homedir(), ".config", "harmos", "tls");
const tls = existsSync(join(tlsDir, "harmos-frontend.key"))
  ? { key: readFileSync(join(tlsDir, "harmos-frontend.key")), cert: readFileSync(join(tlsDir, "harmos-frontend.crt")) }
  : undefined;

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
    https: tls,
  },
  build: {
    target: "es2022",
    sourcemap: false,
    chunkSizeWarningLimit: 600,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("node_modules/three/")) return "vendor-three";
          if (id.includes("node_modules/svelte/")) return "vendor-svelte";
        },
      },
    },
  },
});
