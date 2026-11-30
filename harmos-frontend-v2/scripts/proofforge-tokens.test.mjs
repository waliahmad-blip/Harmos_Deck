import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const s = readFileSync(new URL("../src/routes/ProofForge.svelte", import.meta.url), "utf8");
const css = readFileSync(new URL("../src/app.css", import.meta.url), "utf8");
const a = s.indexOf("<style>"), b = s.indexOf("</style>", a);
const style = s.slice(a, b);
test("RATCHET: ProofForge carries no bare hex — every colour is a token", () => {
  const bare = [...style.matchAll(/#([0-9a-fA-F]{6})\b/g)]
    .filter(m => !/var\(\s*--[a-zA-Z0-9-]+\s*,\s*$/.test(style.slice(Math.max(0, m.index - 40), m.index)));
  assert.deepEqual(bare.map(m => m[0]), []);
});
test("every scale token used is defined in app.css", () => {
  for (const m of style.matchAll(/var\((--sc-[a-z0-9-]+)\)/g))
    assert.ok(css.includes(m[1] + ":"), m[1] + " undefined");
});
test("scale values are unchanged from the original colours", () => {
  for (const [hex, name] of [["f3e8ff","--sc-violet-95"],["e9d5ff","--sc-violet-92"],["d8b4fe","--sc-violet-85"],["86efac","--sc-mint-73"]])
    assert.ok(css.includes(name + ": #" + hex), name + " value drifted");
});
