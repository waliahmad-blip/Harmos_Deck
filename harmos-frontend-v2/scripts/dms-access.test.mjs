import test from "node:test";
import assert from "node:assert/strict";
import { accessFrom, reasonOf, detailText, refusalCopy } from "../src/lib/dmsAccess.ts";
test("controls need BOTH facts", () => {
  assert.equal(accessFrom({ effective_permissions: ["containment_override"], is_owner: true }).showControls, true);
  assert.equal(accessFrom({ effective_permissions: ["containment_override"], is_owner: false }).showControls, false);
  assert.equal(accessFrom({ effective_permissions: [], is_owner: true }).showControls, false);
});
test("is_owner must be a real boolean true, never truthy", () => {
  assert.equal(accessFrom({ effective_permissions: ["containment_override"], is_owner: "true" }).showControls, false);
  assert.equal(accessFrom({ effective_permissions: ["containment_override"] }).showControls, false);
});
test("missing payload grants nothing", () => {
  assert.equal(accessFrom(null).showControls, false);
  assert.equal(accessFrom(undefined).showControls, false);
});
test("the two 403s are told apart by reason_code, not prose", () => {
  assert.equal(reasonOf({ detail: { reason_code: "realm_ownership_required", detail: "x" } }), "realm_ownership_required");
  assert.equal(reasonOf({ detail: { reason_code: "containment_override_required" } }), "containment_override_required");
  assert.equal(reasonOf({ body: { detail: { reason_code: "realm_ownership_required" } } }), "realm_ownership_required");
});
test("RATCHET: a prose-only detail is never guessed into a reason", () => {
  assert.equal(reasonOf({ detail: "this route requires a tenant that owns a realm" }), "");
});
test("object detail never renders as [object Object]", () => {
  assert.equal(detailText({ reason_code: "realm_ownership_required", detail: "human words" }), "human words");
  assert.equal(detailText({ reason_code: "realm_ownership_required" }), "realm_ownership_required");
  assert.equal(detailText("plain"), "plain");
  assert.equal(detailText(null), "");
});
test("each refusal names its own cause and states nothing was sent", () => {
  for (const r of ["realm_ownership_required", "containment_override_required"]) {
    const c = refusalCopy(r);
    assert.match(c.detail, /Nothing was sent/);
  }
  assert.notEqual(refusalCopy("realm_ownership_required").headline, refusalCopy("containment_override_required").headline);
});
