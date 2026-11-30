import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { ceremonyRefusal } from "../src/lib/ceremonyErrors.ts";
test("401 is stale state, retryable, and never blames the display name", () => {
  const r = ceremonyRefusal(401);
  assert.equal(r.code, "stale_state");
  assert.equal(r.retryable, true);
  assert.match(r.detail, /Reload/);
  assert.match(r.detail, /display name was not the problem/);
});
test("409 is not retryable and points at sign in", () => {
  const r = ceremonyRefusal(409);
  assert.equal(r.retryable, false);
  assert.equal(r.action, "SIGN IN");
});
test("422 names the required field", () => {
  assert.match(ceremonyRefusal(422).detail, /display name is required/);
});
test("503 is retryable and states nothing was recorded", () => {
  const r = ceremonyRefusal(503);
  assert.equal(r.retryable, true);
  assert.match(r.detail, /Nothing was recorded/);
});
test("network failure is unreachable, never success", () => {
  assert.equal(ceremonyRefusal(0).code, "unreachable");
  assert.equal(ceremonyRefusal(undefined).code, "unreachable");
});
test("served detail is surfaced verbatim and capped", () => {
  assert.equal(ceremonyRefusal(409, "credential exists").detail, "credential exists");
  assert.ok(ceremonyRefusal(422, "x".repeat(900)).detail.length <= 240);
});
test("RATCHET: no refusal is ever framed as success", () => {
  for (const s of [0, 401, 403, 409, 422, 500, 503, undefined, "401"]) {
    const r = ceremonyRefusal(s);
    assert.ok(r.announce.length > 0);
    assert.doesNotMatch(r.headline, /success|created|verified/i);
  }
});
const src = readFileSync(fileURLToPath(new URL("../src/lib/ceremonyErrors.ts", import.meta.url)), "utf8");
test("RATCHET: classifier stays dependency-free and hex-free", () => {
  assert.ok(!/^\s*import\s/m.test(src));
  assert.ok(!/#[0-9a-fA-F]{3,8}\b/.test(src));
});
const api = readFileSync(fileURLToPath(new URL("../src/lib/api.ts", import.meta.url)), "utf8");
test("RATCHET: api client never serves a cached ceremony response", () => {
  assert.match(api, /cache:\s*"no-store"/, "api.request must force no-store so a stale 401 cannot replay");
});
