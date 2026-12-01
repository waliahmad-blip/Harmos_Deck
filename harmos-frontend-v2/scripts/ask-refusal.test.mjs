import test from "node:test";
import assert from "node:assert/strict";
import { askRefusalText, askReasonCode } from "../src/lib/askRefusal.ts";
const internal = { ok: false, error: "ask_internal_error", message: "something failed inside the verification engine", context: {} };
const dead = { ok: false, error: "invalid_token", message: "the session token is invalid or expired — sign in again", context: {} };
const gated = { ok: false, error: "passport_required", message: "this surface needs a passport or a machine key", context: {} };
test("RATCHET: no ask refusal ever renders [object Object]", () => {
  for (const p of [internal, dead, gated]) {
    const t = askRefusalText(p, "HTTP 500");
    assert.ok(!t.includes("[object Object]"));
    assert.ok(t.length > 10);
  }
});
test("the three real paths yield their own sentence", () => {
  assert.match(askRefusalText(internal, "x"), /verification engine/);
  assert.match(askRefusalText(dead, "x"), /sign in again/);
  assert.match(askRefusalText(gated, "x"), /passport or a machine key/);
});
test("each path carries its machine code", () => {
  assert.equal(askReasonCode(internal), "ask_internal_error");
  assert.equal(askReasonCode(dead), "invalid_token");
  assert.equal(askReasonCode(gated), "passport_required");
});
test("string detail passes through; absent detail falls back", () => {
  assert.equal(askRefusalText("plain words", "fb"), "plain words");
  assert.equal(askRefusalText(null, "fb"), "fb");
  assert.equal(askRefusalText({}, "fb"), "fb");
  assert.equal(askReasonCode("plain"), "");
});
test("nested detail string is honoured", () => {
  assert.equal(askRefusalText({ detail: "inner sentence" }, "fb"), "inner sentence");
});
