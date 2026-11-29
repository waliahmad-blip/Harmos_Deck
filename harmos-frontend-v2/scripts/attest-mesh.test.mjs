import test from "node:test";
import assert from "node:assert/strict";
import { statusTone, hammingBias, stabilityTone, digestGlyph, epochLabel, shortHex } from "../src/lib/attestFormat.ts";
import { bftTolerance, replicasFor, quorumFraction, consensusClaim } from "../src/lib/meshFormat.ts";

test("a single validator is never sold as fault tolerant", () => {
  assert.equal(bftTolerance(1), 0);
  assert.equal(bftTolerance(3), 0);
  assert.equal(bftTolerance(4), 1);
  assert.equal(bftTolerance(7), 2);
  assert.equal(bftTolerance(0), 0);
  assert.equal(bftTolerance(undefined), 0);
  assert.match(consensusClaim(1), /tolerates no Byzantine faults/);
  assert.match(consensusClaim(1), /4 are needed for f=1/);
  assert.match(consensusClaim(4), /tolerates 1 Byzantine fault\b/);
});

test("replica count follows 3f+1", () => {
  assert.equal(replicasFor(0), 1);
  assert.equal(replicasFor(1), 4);
  assert.equal(replicasFor(2), 7);
});

test("quorum fraction is bounded and null without a population", () => {
  assert.equal(quorumFraction(3, 4), 0.75);
  assert.equal(quorumFraction(9, 4), 1);
  assert.equal(quorumFraction(1, 0), null);
  assert.equal(quorumFraction(undefined, 4), null);
});

test("status tone reads what the service declares, not what we hope", () => {
  assert.equal(statusTone("NOMINAL_HEALTHY"), "good");
  assert.equal(statusTone("CALIBRATED_NOMINAL"), "good");
  assert.equal(statusTone("SELF_TEST_FAILED"), "bad");
  assert.equal(statusTone("DEGRADED"), "bad");
  assert.equal(statusTone("SOMETHING_NEW"), "warn");
  assert.equal(statusTone(undefined), "warn");
});

test("hamming bias measures distance from an unbiased half", () => {
  assert.equal(hammingBias(0.5), 0);
  assert.ok(Math.abs(hammingBias(0.6) - 10) < 1e-9);
  assert.equal(hammingBias(undefined), null);
  assert.equal(hammingBias(NaN), null);
});

test("intra-chip bitflip grades stability", () => {
  assert.equal(stabilityTone(1.2), "good");
  assert.equal(stabilityTone(9), "warn");
  assert.equal(stabilityTone(40), "bad");
  assert.equal(stabilityTone(undefined), "warn");
});

test("a digest glyph is deterministic and differs between digests", () => {
  const a = digestGlyph("abcdef0123456789");
  const b = digestGlyph("1234567890abcdef");
  assert.equal(a.length, 25);
  assert.deepEqual(a, digestGlyph("abcdef0123456789"));
  assert.notDeepEqual(a, b);
  assert.deepEqual(digestGlyph("zz"), []);
});

test("epoch labels are ISO or empty, never Invalid Date", () => {
  assert.match(epochLabel(1795955568.6), /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}Z$/);
  assert.equal(epochLabel(undefined), "");
  assert.equal(epochLabel(NaN), "");
});

test("hex truncation marks that it truncated", () => {
  assert.equal(shortHex("a".repeat(128), 16), "a".repeat(16) + "…");
  assert.equal(shortHex("abc", 16), "abc");
  assert.equal(shortHex(undefined), "");
});
