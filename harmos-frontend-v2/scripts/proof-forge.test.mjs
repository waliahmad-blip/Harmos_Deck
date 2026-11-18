import test from "node:test";
import assert from "node:assert/strict";
import { webcrypto } from "node:crypto";
import {
  sha512, toHex, fromHex, leafDigest, nodeDigest, buildTree, proofFor, verifyProof,
} from "../src/lib/proofForge.js";

if (!globalThis.crypto) globalThis.crypto = webcrypto;

const EMPTY_SHA512 = "cf83e1357eefb8bdf1542850d66d8007d620e4050b5715dc83f4a921d36ce9ce47d0d13c5d85f2b0ff8318d2877eec2f63b931bd47417a81a538327af927da3e";

test("SHA-512 empty known-answer", async () => {
  assert.equal(toHex(await sha512(new Uint8Array())), EMPTY_SHA512);
});

test("hex round-trip refuses invalid input", () => {
  const bytes = new Uint8Array([0, 15, 16, 255]);
  assert.deepEqual(fromHex(toHex(bytes)), bytes);
  assert.throws(() => fromHex("xyz"));
  assert.throws(() => fromHex("abc"));
});

test("single leaf root is the leaf digest, not a duplicated pair", async () => {
  const tree = await buildTree(["alpha"]);
  assert.equal(tree.levels.length, 1);
  assert.equal(toHex(tree.root), toHex(await leafDigest("alpha")));
});

test("two-leaf inclusion proof verifies", async () => {
  const tree = await buildTree(["alpha", "beta"]);
  const root = toHex(tree.root);
  assert.equal(root, toHex(await nodeDigest(await leafDigest("alpha"), await leafDigest("beta"))));
  assert.equal(await verifyProof("alpha", proofFor(tree.levels, 0), root), true);
  assert.equal(await verifyProof("beta", proofFor(tree.levels, 1), root), true);
});

test("odd leaf promotes unchanged and proof verifies", async () => {
  const tree = await buildTree(["alpha", "beta", "gamma"]);
  const proof = proofFor(tree.levels, 2);
  assert.ok(proof.some((step) => step.promote));
  assert.equal(await verifyProof("gamma", proof, toHex(tree.root)), true);
});

test("tampered leaf refuses", async () => {
  const tree = await buildTree(["alpha", "beta", "gamma"]);
  assert.equal(await verifyProof("tampered", proofFor(tree.levels, 0), toHex(tree.root)), false);
});
