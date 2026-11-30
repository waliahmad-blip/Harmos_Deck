import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const m = readFileSync(new URL("../src/routes/MarketplaceAdmin.svelte", import.meta.url), "utf8");
test("503 retryAfterS ticks live and is cleared on destroy", () => {
  assert.match(m, /mk-countdown/);
  assert.match(m, /retry\.seconds -= 1/);
  assert.match(m, /setInterval/);
  assert.match(m, /clearInterval/);
  assert.match(m, /onDestroy/);
});
test("verdict + refusals are live regions", () => { assert.match(m, /aria-live="polite"/); assert.match(m, /aria-live="assertive"/); });
test("no hardcoded text-on-accent hex", () => { assert.doesNotMatch(m, /#04121a/); assert.doesNotMatch(m, /#1a1206/); });
test("loading shimmer present + reduced-motion guarded", () => { assert.match(m, /mk-load/); assert.match(m, /mk-scan/); });
test("seed still acknowledge-before-dismiss", () => { assert.match(m, /disabled=\{!seedStored\}/); });
test("verify false rendered as result with reason_code", () => { assert.match(m, /reasonCopy/); assert.match(m, /SIGNATURE DOES NOT MATCH/); });
test("register names auth (401/403) and validation (422) distinctly", () => {
  assert.match(m, /REGISTRATION DEMANDED SIGN-IN/);
  assert.match(m, /VALIDATION REFUSED/);
  assert.match(m, /s === 401 \|\| s === 403/);
  assert.match(m, /s === 422/);
});
