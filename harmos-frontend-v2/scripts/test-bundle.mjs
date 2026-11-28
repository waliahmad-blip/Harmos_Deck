// Bundle a Svelte component graph for Node so tests exercise the REAL module
// resolution: sibling .svelte files, ../lib/*.ts, and $lib aliases all resolve
// exactly as the app resolves them. esbuild ships with vite.
import { build } from "esbuild";
import { compile } from "svelte/compiler";
import { readFile } from "node:fs/promises";
import { dirname, join } from "node:path";

export async function bundleComponent(file, outfile, srcRoot, generate = "client") {
  await build({
    entryPoints: [file],
    bundle: true,
    format: "esm",
    outfile,
    platform: "browser",
    conditions: ["svelte", "browser", "import"],
    external: ["svelte", "svelte/*"],
    alias: { $lib: join(srcRoot, "lib") },
    logLevel: "silent",
    define: {
      "import.meta.env": JSON.stringify({
        DEV: false, PROD: true, MODE: "test",
        VITE_API_URL: "", VITE_DISPUTE_API_PREFIX: "/v2",
      }),
    },
    plugins: [{
      name: "harmos-svelte",
      setup(b) {
        b.onLoad({ filter: /\.svelte$/ }, async (a) => {
          const source = await readFile(a.path, "utf8");
          const { js } = compile(source, { generate, filename: a.path, dev: false, css: "injected" });
          return { contents: js.code, loader: "js", resolveDir: dirname(a.path) };
        });
      },
    }],
  });
  return outfile;
}
