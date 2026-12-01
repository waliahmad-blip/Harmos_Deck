import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
const root = fileURLToPath(new URL("../src", import.meta.url));
function walk(d){return readdirSync(d,{withFileTypes:true}).flatMap(e=>e.isDirectory()?walk(join(d,e.name)):(/\.(svelte|ts)$/.test(e.name)?[join(d,e.name)]:[]));}
test("RATCHET: router.svelte.ts is the only writer of location.hash", () => {
  const bad = [];
  for (const f of walk(root)) {
    if (f.endsWith(join("lib", "router.svelte.ts"))) continue;
    const s = readFileSync(f, "utf8");
    if (/location\.hash\s*=/.test(s)) bad.push(f.slice(root.length + 1));
  }
  assert.deepEqual(bad, [], "navigation must go through router.go");
});
test("exactly one route->component map exists", () => {
  const maps = walk(root).filter(f => /=> import\("/.test(readFileSync(f, "utf8")));
  assert.equal(maps.length, 1, "route map duplicated");
  assert.ok(maps[0].endsWith("App.svelte"));
});
test("no duplicate component basenames", () => {
  const names = walk(root).filter(f => f.endsWith(".svelte")).map(f => f.split("/").pop());
  assert.equal(new Set(names).size, names.length, "duplicate component copies");
});
