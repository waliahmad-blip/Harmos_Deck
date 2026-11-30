import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { bootCard } from "../src/lib/bootState.ts";

const up = { hasStat: false, tripped: false, authRequired: false, gatewayUp: true };
test("healthy gateway + landed stat reads LIVE", () => {
  assert.equal(bootCard("oracle", { ...up, hasStat: true }).label, "LIVE");
});
test("RATCHET: a 401 on a healthy gateway is SIGN IN, never OFFLINE/DOWN", () => {
  const c = bootCard("sentinel", { ...up, authRequired: true });
  assert.equal(c.label, "SIGN IN FOR LIVE");
  assert.notEqual(c.label, "OFFLINE");
  assert.notEqual(c.label, "DOWN");
  assert.equal(c.kind, "wait");
});
test("RATCHET: a healthy gateway never renders OFFLINE for a fed card", () => {
  for (const d of [up, { ...up, authRequired: true }, { ...up, hasStat: true }]) {
    assert.notEqual(bootCard("oracle", d).label, "OFFLINE");
  }
});
test("a genuinely down gateway still reads OFFLINE (control)", () => {
  assert.equal(bootCard("oracle", { ...up, gatewayUp: false }).label, "OFFLINE");
});
test("a tripped breaker reads DOWN, not OFFLINE", () => {
  assert.equal(bootCard("oracle", { ...up, tripped: true }).label, "DOWN");
});
test("a feed-less card is a STATIC SURFACE, not AWAITING FEED", () => {
  const c = bootCard(null, up);
  assert.equal(c.label, "STATIC SURFACE");
  assert.doesNotMatch(c.label, /AWAITING/);
});
test("pending first read on a healthy gateway is READING", () => {
  assert.equal(bootCard("oracle", up).label, "READING");
});
const src = readFileSync(fileURLToPath(new URL("../src/lib/bootState.ts", import.meta.url)), "utf8");
test("RATCHET: classifier stays dependency-free", () => {
  assert.ok(!/^\s*import\s/m.test(src));
  assert.ok(!/#[0-9a-fA-F]{3,8}\b/.test(src));
});
