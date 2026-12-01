import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
const appPath = fileURLToPath(new URL("../src/App.svelte", import.meta.url));
const app = readFileSync(appPath, "utf8");
const srcDir = dirname(appPath);
const loaders = [...app.matchAll(/(\w+):\s*\(\)\s*=>\s*import\("([^"]+)"\)/g)].map(m => ({ key: m[1], path: m[2] }));
const returns = [...new Set([...app.matchAll(/return "([a-z-]+)";/g)].map(m => m[1]))];
const loaderKeys = new Set(loaders.map(l => l.key));
// A page is reachable if it is lazy-loaded OR statically imported and rendered.
function staticallyRendered(key) {
  const comp = key.charAt(0).toUpperCase() + key.slice(1).replace(/-([a-z])/g, (_, c) => c.toUpperCase());
  return app.includes('page === "' + key + '"') && new RegExp("<" + comp + "\\b").test(app);
}
test("every lazy-loaded screen component exists on disk", () => {
  const missing = loaders.filter(l => !existsSync(join(srcDir, l.path)));
  assert.deepEqual(missing.map(l => l.key + " -> " + l.path), [], "a route resolves to a missing file");
});
test("RATCHET: every page the router returns actually renders", () => {
  const unreachable = returns.filter(r => !loaderKeys.has(r) && !staticallyRendered(r));
  assert.deepEqual(unreachable, [], "these pages render nothing");
});
test("landing is statically imported and rendered, not orphaned", () => {
  assert.match(app, /import Landing from/);
  assert.ok(staticallyRendered("landing"));
});
test("the router declares a substantial surface", () => {
  assert.ok(loaders.length >= 20, "screen map collapsed: " + loaders.length);
  assert.ok(returns.length >= 15, "route cases collapsed");
});
test("the bazar floor catches every sub-path", () => {
  assert.match(app, /route\.path\.startsWith\("\/bazar\/"\)/);
});
test("no duplicate loader keys", () => {
  const keys = loaders.map(l => l.key);
  assert.equal(new Set(keys).size, keys.length);
});
