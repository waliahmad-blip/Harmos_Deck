import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const j = readFileSync(new URL("../src/routes/bazar/Join.svelte", import.meta.url), "utf8");
const b = readFileSync(new URL("../src/routes/bazar/BazarApp.svelte", import.meta.url), "utf8");
test("#/bazar/join opens admission instead of a shut panel", () => {
  assert.match(j, /route\.path === "\/bazar\/join"/);
  assert.match(j, /openPanel\(\)/);
});
test("the parser still falls back to the square for unknown paths", () => {
  assert.match(b, /default: return \{ id: "square" \};/);
});
test("admission remains closable by escape, backdrop and button", () => {
  assert.match(j, /e\.key === "Escape" && open/);
  assert.match(j, /e\.target === node/);
  assert.match(j, /class="jn-x" onclick=\{closePanel\}/);
});
