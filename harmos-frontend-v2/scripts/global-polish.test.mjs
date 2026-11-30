import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const c = readFileSync(new URL("../src/app.css", import.meta.url), "utf8");
test("every control gets press feedback", () => { assert.match(c, /button:active:not\(:disabled\)/); });
test("press feedback is reduced-motion guarded", () => {
  const i = c.indexOf("GLOBAL INTERACTION POLISH");
  assert.ok(i > 0);
  assert.match(c.slice(i), /prefers-reduced-motion/);
});
test("scrollbars are palette-native", () => {
  assert.match(c, /::-webkit-scrollbar-thumb/);
  assert.match(c, /scrollbar-color/);
  assert.doesNotMatch(c.slice(c.indexOf("GLOBAL INTERACTION POLISH")), /#[0-9a-fA-F]{6}\b/);
});
test("selection carries the accent", () => { assert.match(c, /::selection/); });
