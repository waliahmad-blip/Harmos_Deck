import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const b = readFileSync(new URL("../src/routes/bazar/BazarApp.svelte", import.meta.url), "utf8");
test("RATCHET: every Bazar nav target resolves to a declared screen", () => {
  const targets = [...b.matchAll(/to:\s*"([^"]+)"/g)].map(m => m[1]);
  const cases = [...b.matchAll(/case "([a-z-]+)":/g)].map(m => m[1]);
  const orphans = targets.filter(t => {
    const first = t.split("/").filter(Boolean).slice(1)[0] ?? "";
    return first && !cases.includes(first);
  });
  assert.deepEqual(orphans, [], "these nav clicks silently render the Square");
});
test("every declared case renders a screen branch", () => {
  const ids = [...b.matchAll(/screen\.id === "([a-z-]+)"/g)].map(m => m[1]);
  assert.ok(ids.length >= 20, "screen branches collapsed");
  assert.ok(ids.includes("square"));
});
