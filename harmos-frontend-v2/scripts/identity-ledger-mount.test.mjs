import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { eventsQuery } from "../src/lib/identityEvents.ts";
const a = readFileSync(new URL("../src/routes/Auth.svelte", import.meta.url), "utf8");
test("ledger is imported and mounted immediately after PasskeySignIn", () => {
  assert.match(a, /import IdentityEventLedger from "\.\.\/components\/IdentityEventLedger\.svelte";/);
  assert.match(a, /<PasskeySignIn \/>\s*\n\s*<IdentityEventLedger \/>/);
});
test("ledger targets the measured endpoint", () => {
  const l = readFileSync(new URL("../src/lib/identityEvents.ts", import.meta.url), "utf8");
  assert.match(l, /\/v1\/identity\/events/);
});
test("query emits a keyset cursor and never an offset parameter", () => {
  const q = eventsQuery({ eventType: "CREDENTIAL_USED", limit: 5, beforeSeq: 12345 });
  assert.match(q, /before_seq=12345/);
  assert.ok(!/[?&]offset=/.test(q), "offset pagination must never be emitted");
});
