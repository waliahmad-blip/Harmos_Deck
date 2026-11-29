import test from "node:test";
import assert from "node:assert/strict";
import { missingLegFields, verdictFor } from "../src/lib/proofVerdict.ts";

const ok = { present: true, ok: true, reason: "", size: 8, hops: 3 };
const missing = { present: false, ok: false, reason: "path, root", size: 0, hops: 0 };

test("a leg reports exactly which fields are absent", () => {
  assert.deepEqual(missingLegFields({ index: 0, size: 4, path: [], root: "ab" }), []);
  assert.deepEqual(missingLegFields({}), ["index", "size", "path", "root"]);
  assert.deepEqual(missingLegFields({ index: 1, size: 0, path: "x", root: "" }), ["size", "path", "root"]);
  assert.deepEqual(missingLegFields(undefined), ["index", "size", "path", "root"]);
});

test("an absent proof is UNAVAILABLE, never verified", () => {
  const v = verdictFor({ live: false, day: ok, checkpoint: ok, leafOk: true, why: "no receipts yet" });
  assert.equal(v.label, "UNAVAILABLE");
  assert.match(v.detail, /no receipts yet/);
});

test("a missing audit path is INCOMPLETE and says what is missing", () => {
  const v = verdictFor({ live: true, day: ok, checkpoint: missing, leafOk: true });
  assert.equal(v.kind, "warn");
  assert.equal(v.label, "INCOMPLETE");
  assert.match(v.detail, /checkpoint leg missing path, root/);
  assert.match(v.detail, /cannot be recomputed/);
});

test("a leaf mismatch outranks everything else", () => {
  const v = verdictFor({ live: true, day: ok, checkpoint: ok, leafOk: false });
  assert.equal(v.kind, "bad");
  assert.equal(v.label, "LEAF MISMATCH");
});

test("both legs matching is the only path to VERIFIED HERE", () => {
  const v = verdictFor({ live: true, day: ok, checkpoint: { ...ok, size: 3 }, leafOk: true });
  assert.equal(v.label, "VERIFIED HERE");
  assert.match(v.detail, /8 leaves/);
  assert.match(v.detail, /3 days/);
});

test("a recomputed root that disagrees is TAMPERED", () => {
  const v = verdictFor({ live: true, day: { ...ok, ok: false, reason: "root differs" }, checkpoint: ok, leafOk: true });
  assert.equal(v.kind, "bad");
  assert.equal(v.label, "TAMPERED");
  assert.match(v.detail, /root differs/);
});

test("anchor status is never upgraded from pending to committed", async () => {
  const { anchorNote, leafCheckNote } = await import("../src/lib/proofVerdict.ts");
  assert.match(anchorNote("pending"), /nothing has been committed/);
  assert.match(anchorNote("confirmed", 812345), /block 812,345/);
  assert.match(anchorNote("confirmed", null), /no block height/);
  assert.match(anchorNote(undefined), /No anchor information/);
  assert.match(anchorNote("weird"), /Anchor status: weird/);
});

test("a leaf difference is a difference, not an accusation", async () => {
  const { leafCheckNote } = await import("../src/lib/proofVerdict.ts");
  assert.match(leafCheckNote("match", "d"), /matches/);
  const diff = leafCheckNote("differs", "d");
  assert.match(diff, /different preimage/);
  assert.match(diff, /not proof of tampering/);
  assert.match(leafCheckNote("uncomputable", "d"), /cannot be recomputed/);
});
