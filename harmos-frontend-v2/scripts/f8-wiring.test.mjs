import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const m = readFileSync(new URL("../src/routes/SentinelModule.svelte", import.meta.url), "utf8");
test("controls require both facts", () => {
  assert.match(m, /isOwner = p\.is_owner === true;/);
  assert.match(m, /\{#if permsChecked && canContain && isOwner\}/);
  assert.ok(!m.includes("{#if permsChecked && canContain}"), "a gate still ignores ownership");
});
test("ownership failure resets, never latches true", () => { assert.match(m, /catch \{ canContain = false; isOwner = false; \}/); });
test("RATCHET: no handler blames containment when it may be ownership", () => {
  assert.ok(!m.includes("Requires containment officer permission"));
  assert.match(m, /reasonOf\(e\)/);
});
test("an officer without a realm is told why", () => { assert.match(m, /REQUIRE A TENANT THAT OWNS A REALM/); });
test("the shared ping/re-arm refusal names the real cause first", () => {
  const body = m.slice(m.indexOf("function dmsRefusal"), m.indexOf("function dmsRefusal") + 700);
  assert.match(body, /const rc = reasonOf\(e\);/);
  assert.match(body, /if \(rc\)/);
  assert.match(body, /status === 403/);
});
