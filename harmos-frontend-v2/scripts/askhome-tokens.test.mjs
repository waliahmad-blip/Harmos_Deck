import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const s = readFileSync(new URL("../src/routes/ask/AskHome.svelte", import.meta.url), "utf8");
const css = readFileSync(new URL("../src/app.css", import.meta.url), "utf8");
const a = s.indexOf("<style>"), b = s.indexOf("</style>", a);
const style = s.slice(a, b);
test("RATCHET: AskHome carries no bare hex", () => {
  const bare = [...style.matchAll(/#([0-9a-fA-F]{6})\b/g)]
    .filter(m => !/var\(\s*--[a-zA-Z0-9-]+\s*,\s*$/.test(style.slice(Math.max(0, m.index - 40), m.index)));
  assert.deepEqual(bare.map(m => m[0]), []);
});
test("every scale token used is defined exactly once", () => {
  for (const m of style.matchAll(/var\((--sc-[a-z0-9-]+)\)/g)) {
    const defs = [...css.matchAll(new RegExp(m[1] + ":", "g"))].length;
    assert.equal(defs, 1, m[1] + " defined " + defs + " times");
  }
});
