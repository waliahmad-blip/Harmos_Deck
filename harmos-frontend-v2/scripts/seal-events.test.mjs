import test from "node:test";
import assert from "node:assert/strict";
import { eventTone, eventMeaning, shortId, sealAge } from "../src/lib/sealEvents.ts";

test("event tone follows what the event says, not optimism", () => {
  assert.equal(eventTone("CREDENTIAL_USED"), "good");
  assert.equal(eventTone("CREDENTIAL_REGISTERED"), "info");
  assert.equal(eventTone("CREDENTIAL_REVOKED"), "bad");
  assert.equal(eventTone("SOMETHING_ELSE"), "warn");
});

test("CREDENTIAL_USED is explained as a counter advance, not a new credential", () => {
  assert.match(eventMeaning("CREDENTIAL_USED"), /counter advanced/);
  assert.match(eventMeaning("CREDENTIAL_REGISTERED"), /bound to this principal/);
  assert.match(eventMeaning("CREDENTIAL_REVOKED"), /no longer authenticate/);
  assert.match(eventMeaning("UNKNOWN"), /sealed by the issuing service/);
});

test("identifiers truncate visibly and never render undefined", () => {
  assert.equal(shortId("x".repeat(40), 20), "x".repeat(20) + "…");
  assert.equal(shortId("short"), "short");
  assert.equal(shortId(undefined), "");
});

test("seal age handles epoch and ISO, and refuses junk", () => {
  const NOW = Date.parse("2026-11-29T12:00:00Z");
  assert.equal(sealAge((NOW - 30000) / 1000, NOW), "30s ago");
  assert.equal(sealAge("2026-11-29T11:58:00Z", NOW), "2m ago");
  assert.equal(sealAge("nonsense", NOW), "");
  assert.equal(sealAge(undefined, NOW), "");
});
