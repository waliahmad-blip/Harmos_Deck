import test from "node:test";
import assert from "node:assert/strict";
import { API_ROUTES, API_PLANES } from "../src/lib/api-contract.ts";

const REQUIRED_PATHS = [
  "/v1/kun/claim-status",
  "/v1/ask/stats/public",
  "/v1/ask/verify/{receipt_id}",
  "/v1/ask/meta/verdict-legend",
  "/v1/ask/meta/health",
  "/v1/ask/meta/policy",
  "/v1/ask/meta/schema-report",
  "/v1/ask/history",
  "/v1/ask/watchlist",
  "/v1/ask/appeals",
  "/v1/ask/query",
  "/v1/ask/check-answer",
];

const FORBIDDEN_PATHS = [
  "/api/proof/summary",
  "/api/proof/verify",
  "/v1/receipts/verify",
  "/v1/receipts/latest",
  "/v1/pipeline/metrics",
  "/v1/vigil/refusals",
  "/v1/assurance/gate",
  "/v1/system/health",
  "/v1/authority/state",
];

test("API_PLANES is exported and includes kun and ask", () => {
  assert.ok(Array.isArray(API_PLANES) && API_PLANES.length > 0);
  assert.ok(API_PLANES.includes("kun"));
  assert.ok(API_PLANES.includes("ask"));
});

test("every verified live endpoint is present in API_ROUTES", () => {
  const paths = new Set(API_ROUTES.map((r) => r.path));
  for (const req of REQUIRED_PATHS) {
    assert.ok(paths.has(req), `missing live route ${req}`);
  }
});

test("zero marketplace or unbuilt GAP endpoints remain in API_ROUTES", () => {
  for (const r of API_ROUTES) {
    assert.doesNotMatch(r.plane, /bazar|agora|marketplace/i, `dead plane ${r.plane}`);
    assert.doesNotMatch(r.path, /bazar|agora|marketplace/i, `dead path ${r.path}`);
    assert.ok(!FORBIDDEN_PATHS.includes(r.path), `GAP endpoint ${r.path} must not be declared`);
  }
});
