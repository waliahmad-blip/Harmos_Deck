import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const j = readFileSync(new URL("../src/routes/bazar/Join.svelte", import.meta.url), "utf8");
test("enrolment has an editable display name wired to register/begin", () => {
  assert.match(j, /jn-pass-name/);
  assert.match(j, /bind:value=\{passName\}/);
  assert.match(j, /display_name: passName\.trim\(\)/);
});
test("display-name field explains itself", () => {
  assert.match(j, /dn-hint/);
  assert.match(j, /passport and receipts/);
  assert.match(j, /not an email, not verified/);
});
test("field has focus ring + reduced-motion guard", () => {
  assert.match(j, /\.jn-input:focus-visible/);
  assert.match(j, /prefers-reduced-motion/);
});
