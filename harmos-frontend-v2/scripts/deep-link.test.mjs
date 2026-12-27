import test from "node:test";
import assert from "node:assert/strict";
import { isNotaryRoute, publicFunnel, skipBoot } from "../src/lib/deepLink.ts";

test("Notary routes are isolated public verifier surfaces", () => {
  assert.equal(isNotaryRoute("/notary"), true);
  assert.equal(isNotaryRoute("/notary/rec_123"), true);
  assert.equal(publicFunnel("/notary"), true);
  assert.equal(publicFunnel("/notary/rec_123"), true);
});

test("internal console routes are not treated as Notary", () => {
  for (const p of ["/", "/witness", "/intercept", "/mandate"]) {
    assert.equal(isNotaryRoute(p), false);
    assert.equal(publicFunnel(p), false);
    assert.equal(skipBoot(p, false), true);
  }
});
