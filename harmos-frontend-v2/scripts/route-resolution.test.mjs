import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const appPath = fileURLToPath(new URL("../src/App.svelte", import.meta.url));
const app = readFileSync(appPath, "utf8");
const srcDir = dirname(appPath);
const loaders = [...app.matchAll(/(\w+):\s*\(\)\s*=>\s*import\("([^"]+)"\)/g)].map((m) => ({ key: m[1], path: m[2] }));
const returns = [...new Set([...app.matchAll(/return "([a-z-]+)";/g)].map((m) => m[1]))];
const loaderKeys = new Set(loaders.map((l) => l.key));

function staticallyRendered(key) {
  const comp = key.charAt(0).toUpperCase() + key.slice(1).replace(/-([a-z])/g, (_, c) => c.toUpperCase());
  return app.includes('page === "' + key + '"') && new RegExp("<" + comp + "\\b").test(app);
}

test("no-duplicate-loader-keys in App.svelte SCREENS", () => {
  const seen = new Set();
  const dups = [];
  for (const l of loaders) {
    if (seen.has(l.key)) dups.push(l.key);
    seen.add(l.key);
  }
  assert.deepEqual(dups, [], "duplicate loader keys found");
});

test("every lazy-loaded screen component exists on disk", () => {
  const missing = loaders.filter((l) => !existsSync(join(srcDir, l.path)));
  assert.deepEqual(missing.map((l) => `${l.key} -> ${l.path}`), [], "a route resolves to a missing file");
});

test("RATCHET: every page the router returns actually renders", () => {
  const unreachable = returns.filter((r) => !loaderKeys.has(r) && !staticallyRendered(r));
  assert.deepEqual(unreachable, [], "these pages render nothing");
});

test("Bastion is statically imported and rendered as default landing", () => {
  assert.match(app, /import Bastion from "\.\/routes\/Bastion\.svelte"/);
  assert.ok(staticallyRendered("bastion"));
});

test("router implements exactly the 5 adopted routes and isolates Notary", () => {
  assert.deepEqual([...loaderKeys].sort(), ["audit", "intercept", "mandate", "notary", "witness"]);
  assert.match(app, /if \(isNotaryRoute\(route\.path\)\) return "notary";/);
  assert.doesNotMatch(app, /bazar|agora|marketplace/i);
});
