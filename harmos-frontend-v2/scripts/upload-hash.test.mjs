import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { webcrypto } from "node:crypto";

if (!globalThis.crypto) globalThis.crypto = webcrypto;

const EMPTY_SHA512 = "cf83e1357eefb8bdf1542850d66d8007d620e4050b5715dc83f4a921d36ce9ce47d0d13c5d85f2b0ff8318d2877eec2f63b931bd47417a81a538327af927da3e";

test("upload hash primitive is SHA-512 128-hex", async () => {
  const digest = await crypto.subtle.digest("SHA-512", new Uint8Array());
  const hex = Array.from(new Uint8Array(digest)).map((b) => b.toString(16).padStart(2, "0")).join("");
  assert.equal(hex.length, 128);
  assert.equal(hex, EMPTY_SHA512);
});

test("DropZone computes SHA-512, never SHA-256", () => {
  const t = fs.readFileSync("src/routes/bazar/w/DropZone.svelte", "utf8");
  assert.match(t, /digest\("SHA-512"/);
  assert.doesNotMatch(t, /digest\("SHA-256"/);
  assert.match(t, /sha256: sha512/);
});

test("SellListing labels the upload hash SHA-512", () => {
  const t = fs.readFileSync("src/routes/bazar/SellListing.svelte", "utf8");
  assert.match(t, /File Fingerprint \(SHA-512\): <span class="bz-hash"/);
});
