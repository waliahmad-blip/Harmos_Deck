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
