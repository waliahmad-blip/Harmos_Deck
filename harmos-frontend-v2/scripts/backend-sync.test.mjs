import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { findRetryAfterS, hasContentCorrupt, HarmosApiError } from "../src/lib/apiError.js";

test("findRetryAfterS reads nested retry_after_s context", () => {
  assert.equal(findRetryAfterS({ detail: { context: { retry_after_s: 12.2 } } }, null), 13);
  assert.equal(findRetryAfterS({ error: "rate_limited", retry_after_s: 5 }, null), 5);
});

test("findRetryAfterS reads Retry-After header", () => {
  const headers = new Headers({ "Retry-After": "7" });
  assert.equal(findRetryAfterS({}, headers), 7);
});

test("hasContentCorrupt detects full_receipt and params flags", () => {
  assert.equal(hasContentCorrupt({ full_receipt: { content_corrupt: true } }), true);
  assert.equal(hasContentCorrupt({ params: { content_corrupt: true } }), true);
  assert.equal(hasContentCorrupt({ full_receipt: { ok: true } }), false);
});

test("HarmosApiError carries status and retry metadata", () => {
  const e = new HarmosApiError("limited", { status: 429, retryAfterS: 9, path: "/v1/x" });
  assert.equal(e.status, 429);
  assert.equal(e.retryAfterS, 9);
  assert.equal(e.path, "/v1/x");
});

test("api client wires rate-limit, corrupt, and config events", () => {
  const t = fs.readFileSync("src/lib/api.ts", "utf8");
  assert.match(t, /findRetryAfterS/);
  assert.match(t, /hasContentCorrupt/);
  assert.match(t, /harmos-rate-limit/);
  assert.match(t, /harmos-content-corrupt/);
  assert.match(t, /harmos-config-error/);
});

test("Custodian audit no longer fabricates CLEAN on failure and uses backend audit_valid", () => {
  const t = fs.readFileSync("src/routes/CustodianModule.svelte", "utf8");
  assert.doesNotMatch(t, /balance_match: true, chain_valid: true/);
  assert.match(t, /auditResult\.audit_valid === true/);
  assert.match(t, /legacy_float_transcript_entries/);
  assert.match(t, /auditError/);
});

test("Verdict evidence verify uses backend hash_format_valid/content_digest, not anchored badge", () => {
  const t = fs.readFileSync("src/routes/VerdictModule.svelte", "utf8");
  assert.match(t, /hash_format_valid/);
  assert.match(t, /content_digest/);
  assert.doesNotMatch(t, /ANCHORED ✓/);
});

test("App mounts BackendSyncBanner", () => {
  const t = fs.readFileSync("src/App.svelte", "utf8");
  assert.match(t, /BackendSyncBanner/);
});
