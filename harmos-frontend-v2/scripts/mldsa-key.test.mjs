import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { isMldsaPublicKeyHex, isMldsaSignatureHex, akpJwk, hexToBytes, bytesToBase64Url } from "../src/lib/mldsaKey.js";

const VALID = "ab".repeat(2592);

test("accepts exactly 5184 lowercase hex", () => {
  assert.equal(isMldsaPublicKeyHex(VALID), true);
  assert.equal(isMldsaPublicKeyHex(VALID.toUpperCase()), false);
  assert.equal(isMldsaPublicKeyHex("ab".repeat(2591)), false);
  assert.equal(isMldsaPublicKeyHex("zz".repeat(2592)), false);
  assert.equal(isMldsaPublicKeyHex(null), false);
});

test("signature hex is exactly 9254 lowercase", () => {
  assert.equal(isMldsaSignatureHex("cd".repeat(4627)), true);
  assert.equal(isMldsaSignatureHex("cd".repeat(4626)), false);
});

test("akpJwk produces RFC 9964 shape and 2592-byte pub", () => {
  const jwk = akpJwk(VALID);
  assert.equal(jwk.kty, "AKP");
  assert.equal(jwk.alg, "ML-DSA-87");
  const pad = jwk.pub.length % 4 === 0 ? "" : "=".repeat(4 - (jwk.pub.length % 4));
  const b64 = jwk.pub.replace(/-/g, "+").replace(/_/g, "/") + pad;
  const bytes = Uint8Array.from(Buffer.from(b64, "base64"));
  assert.equal(bytes.length, 2592);
  assert.deepEqual(bytes, hexToBytes(VALID));
  assert.throws(() => akpJwk("short"));
});

test("registerPassport validates key before submit", () => {
  const t = fs.readFileSync("src/lib/api.ts", "utf8");
  assert.match(t, /isMldsaPublicKeyHex/);
});

test("Machina passport detail renders DidKey, not fakeHash pubkey", () => {
  const t = fs.readFileSync("src/routes/MachinaModule.svelte", "utf8");
  assert.match(t, /DidKey/);
  assert.doesNotMatch(t, /fakeHash\(p\.did\)/);
});
