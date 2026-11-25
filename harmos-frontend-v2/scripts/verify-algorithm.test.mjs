import test from "node:test";
import assert from "node:assert/strict";
import {
  algorithmAcceptable,
  algorithmForeign,
  algorithmRefusalDetail,
  ALGORITHM_UNDECLARED_DETAIL,
  buildChain,
  resolveAnchorState,
} from "../src/lib/verifyProof.ts";
import { verifyPanelCopy } from "../src/lib/verifyCopy.ts";

const COPY = verifyPanelCopy;
const BASE = {
  hasReceipt: true,
  signatureOk: true,
  fingerprint: "ab".repeat(64),
  pathChecked: true,
  root: "cd".repeat(64),
  blockHeight: 800000,
};

function step(chain, id) {
  const found = chain.find((s) => s.id === id);
  assert.ok(found, `step ${id} missing`);
  return found;
}

test("only SHA-512 is an acceptable declared digest", () => {
  assert.equal(algorithmAcceptable("sha512"), true);
  assert.equal(algorithmAcceptable("SHA512"), true);
  assert.equal(algorithmAcceptable("  sha512  "), true);
  assert.equal(algorithmAcceptable("sha-512"), false);
  assert.equal(algorithmAcceptable("sha256"), false);
  assert.equal(algorithmAcceptable("sha-256"), false);
  assert.equal(algorithmAcceptable("blake3"), false);
  assert.equal(algorithmAcceptable(""), false);
  assert.equal(algorithmAcceptable("   "), false);
  assert.equal(algorithmAcceptable(null), false);
  assert.equal(algorithmAcceptable(undefined), false);
});

test("absence is not a foreign declaration", () => {
  assert.equal(algorithmForeign(null), false);
  assert.equal(algorithmForeign(undefined), false);
  assert.equal(algorithmForeign(""), false);
  assert.equal(algorithmForeign("   "), false);
  assert.equal(algorithmForeign("sha512"), false);
  assert.equal(algorithmForeign("sha256"), true);
  assert.equal(algorithmForeign("SHA-256"), true);
  assert.equal(algorithmForeign("blake3"), true);
});

test("a foreign declared digest fails the fingerprint step and invalidates the anchor", () => {
  const input = { ...BASE, digestAlgorithm: "sha-256" };
  const chain = buildChain(input, COPY);
  const fp = step(chain, "fingerprint");
  assert.equal(fp.state, "failed");
  assert.match(fp.detail, /sha-256/);
  assert.match(fp.detail, /refuses/);
  assert.equal(step(chain, "path").state, "not-yet");
  assert.equal(step(chain, "root").state, "not-yet");
  const anchor = resolveAnchorState(input, COPY);
  assert.equal(anchor.kind, "invalid");
  assert.equal(anchor.failedStep, "fingerprint");
});

test("an undeclared digest is never reported as agreement", () => {
  const input = { ...BASE, digestAlgorithm: null };
  const chain = buildChain(input, COPY);
  const fp = step(chain, "fingerprint");
  assert.equal(fp.state, "done");
  assert.equal(fp.detail, ALGORITHM_UNDECLARED_DETAIL);
  assert.match(fp.detail, /does not declare/);
  assert.match(fp.detail, /domain tag/);
});

test("a declared SHA-512 digest does not carry the undeclared notice", () => {
  const input = { ...BASE, digestAlgorithm: "sha512" };
  const chain = buildChain(input, COPY);
  const fp = step(chain, "fingerprint");
  assert.equal(fp.state, "done");
  assert.notEqual(fp.detail, ALGORITHM_UNDECLARED_DETAIL);
  const anchor = resolveAnchorState(input, COPY);
  assert.equal(anchor.kind, "valid");
});

test("the refusal names an absent declaration rather than inventing one", () => {
  assert.match(algorithmRefusalDetail(null), /does not declare a digest algorithm/);
  assert.match(algorithmRefusalDetail(""), /does not declare a digest algorithm/);
  assert.match(algorithmRefusalDetail("blake3"), /blake3/);
});

test("a missing fingerprint still fails even when the digest is declared", () => {
  const input = { ...BASE, fingerprint: null, digestAlgorithm: "sha512" };
  const chain = buildChain(input, COPY);
  assert.equal(step(chain, "fingerprint").state, "failed");
});
