import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
const api = fs.readFileSync("src/lib/api.ts", "utf8");
test("conclave escrow wrappers are conclave-scoped", () => {
  assert.match(api, /\/v1\/conclave\/escrow\/\$\{escrow_id\}\/cosign/);
  assert.match(api, /\/v1\/conclave\/escrow\/\$\{escrow_id\}\/delegate/);
  assert.match(api, /\/v1\/conclave\/escrow\/\$\{id\}\/resolve/);
  assert.match(api, /escrowPending: \(\) => api\.request<Any>\("\/v1\/conclave\/escrow\/pending"\)/);
  assert.doesNotMatch(api, /`\/v1\/escrow\//);
});
