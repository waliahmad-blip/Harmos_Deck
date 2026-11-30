import test from "node:test";
import assert from "node:assert/strict";
import { eventsQuery, hasMore, sourceBadge, eventsRefusal, shortHash } from "../src/lib/identityEvents.ts";
test("keyset cursor is omitted on the first page", () => {
  assert.ok(!eventsQuery({ eventType: "CREDENTIAL_USED" }).includes("before_seq"));
});
test("keyset cursor is carried for the next page", () => {
  assert.match(eventsQuery({ eventType: "CREDENTIAL_USED", beforeSeq: 12345 }), /before_seq=12345/);
});
test("no offset parameter is ever emitted", () => {
  assert.ok(!eventsQuery({ eventType: "X", beforeSeq: 1 }).includes("offset"));
});
test("hasMore is false when the cursor is null", () => {
  assert.equal(hasMore({ count: 0, source: "ledger", next_before_seq: null, events: [] }), false);
  assert.equal(hasMore({ count: 1, source: "ledger", next_before_seq: 9, events: [] }), true);
});
test("ledger and ceremony are labelled distinctly", () => {
  assert.equal(sourceBadge("ledger").label, "LEDGER");
  assert.equal(sourceBadge("ceremony").label, "CEREMONY");
  assert.notEqual(sourceBadge("ledger").tone, sourceBadge("ceremony").tone);
});
test("undeclared source is never upgraded to ledger", () => {
  assert.equal(sourceBadge(undefined).label, "UNDECLARED");
});
test("RATCHET: 422 is an error, never an empty ledger", () => {
  const r = eventsRefusal(422);
  assert.equal(r.code, "bad_type");
  assert.match(r.detail, /not an empty ledger/);
});
test("401 is sign-in, not an outage", () => {
  assert.equal(eventsRefusal(401).code, "sign_in");
});
test("hashes render truncated, never fabricated", () => {
  assert.equal(shortHash(""), "—");
  assert.equal(shortHash("a".repeat(128)), "a".repeat(16) + "…");
});
