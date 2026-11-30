import test from "node:test";
import assert from "node:assert/strict";
import { skipBoot } from "../src/lib/deepLink.ts";
test("root and empty hash keep the boot narrative", () => {
  assert.equal(skipBoot("/", false), false);
  assert.equal(skipBoot("", false), false);
});
test("every declared route deep-links past boot", () => {
  for (const p of ["/bazar/join","/cockpit","/auth","/trees","/ask","/verify/r1","/sentinel"])
    assert.equal(skipBoot(p, false), true, p);
});
test("trusted sovereign always skips boot", () => {
  assert.equal(skipBoot("/", true), true);
});
import { publicFunnel } from "../src/lib/deepLink.ts";
test("enrolment is a public funnel (anonymous can submit)", () => {
  assert.equal(publicFunnel("/bazar/join"), true);
});
test("ask and verify stay public", () => {
  assert.equal(publicFunnel("/ask"), true);
  assert.equal(publicFunnel("/verify/r1"), true);
});
test("funds/action routes stay observer-locked", () => {
  for (const p of ["/cockpit","/custodian","/sentinel","/bazar/realm/x/console","/"])
    assert.equal(publicFunnel(p), false, p);
});
