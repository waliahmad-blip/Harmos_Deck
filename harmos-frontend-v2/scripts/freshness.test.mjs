import test from "node:test";
import assert from "node:assert/strict";
import { rateAge, unitTier } from "../src/lib/freshness.ts";

const T = 1_800_000_000_000; // fixed now, in ms

test("freshness is measured from the served timestamp", () => {
  assert.deepEqual(rateAge(T / 1000, T), { label: "just now", tier: "fresh" });
  assert.deepEqual(rateAge(T / 1000 - 120, T), { label: "2m ago", tier: "fresh" });
  assert.deepEqual(rateAge(T / 1000 - 600, T), { label: "10m ago", tier: "aging" });
  assert.deepEqual(rateAge(T / 1000 - 7200, T), { label: "2h ago", tier: "stale" });
  assert.deepEqual(rateAge(T / 1000 - 172800, T), { label: "2d ago", tier: "stale" });
});

test("a future timestamp never reads as negative age", () => {
  assert.deepEqual(rateAge(T / 1000 + 500, T), { label: "just now", tier: "fresh" });
});

test("a stale quote served just now still reads stale", () => {
  // The fetch is fresh; the data is a day old. Age must follow the data.
  assert.equal(rateAge(T / 1000 - 86400, T).tier, "stale");
});

test("healthy states are recognised case-insensitively", () => {
  for (const s of ["ok", "OK", "ONLINE", "Operational", "ACTIVE", "ready", "healthy", "up"]) {
    assert.equal(unitTier(s), "good", s);
  }
});

test("failure states are red, degradation is amber", () => {
  for (const s of ["down", "ERROR", "offline", "failed", "fault"]) assert.equal(unitTier(s), "bad", s);
  for (const s of ["DEGRADED", "warn", "partial", "starting"]) assert.equal(unitTier(s), "warn", s);
});

test("an unrecognised state is never green", () => {
  for (const s of ["", "unknown", "???", "pending", null, undefined]) {
    assert.notEqual(unitTier(s), "good", String(s));
    assert.equal(unitTier(s), "unknown", String(s));
  }
});
