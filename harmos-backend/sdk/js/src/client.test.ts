/** SDK tests. A stub fetch — no network, no server. */

import assert from "node:assert/strict";
import { test } from "node:test";

import {
  HarmosAuthError,
  HarmosClient,
  HarmosConflictError,
  HarmosUnavailableError,
} from "./index.js";

function stub(
  handler: (url: string, init: RequestInit) => Response,
): typeof fetch {
  return (async (input: string | URL | Request, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    return handler(url, init ?? {});
  }) as typeof fetch;
}

function json(status: number, body: unknown, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}

test("register success", async () => {
  const client = new HarmosClient({
    baseUrl: "https://test.local",
    apiKey: "harmos_test_key",
    fetch: stub((url, init) => {
      assert.equal(url, "https://test.local/v1/marketplace/register");
      const headers = init.headers as Record<string, string>;
      assert.equal(headers["X-Harmos-API-Key"], "harmos_test_key");
      return json(201, {
        realm_id: "rlm_x",
        signer: {
          key_id: "k1",
          public_key_hex: "ab".repeat(2592),
          key_class: "DEV",
          realm_scope: "rlm_x",
        },
        delegation: { body: "b", signature_hex: "cd".repeat(4627) },
        seed_hex: "ef".repeat(32),
        created_at: 1.0,
      });
    }),
  });

  const r = await client.registerMarketplace({
    slug: "my-market",
    name: "My Market",
    realmType: "B2B",
  });
  assert.equal(r.realm_id, "rlm_x");
  assert.equal(r.signer.key_id, "k1");
});

test("register conflict", async () => {
  const client = new HarmosClient({
    baseUrl: "https://test.local",
    apiKey: "k",
    fetch: stub(() => json(409, { detail: "slug taken" })),
  });

  await assert.rejects(
    () => client.registerMarketplace({ slug: "dup", name: "Dup", realmType: "P2P" }),
    (err: unknown) => {
      assert.ok(err instanceof HarmosConflictError);
      assert.equal(err.status, 409);
      return true;
    },
  );
});

test("register unavailable carries retry", async () => {
  const client = new HarmosClient({
    baseUrl: "https://test.local",
    apiKey: "k",
    fetch: stub(() =>
      json(503, { detail: "signer down" }, { "Retry-After": "30" }),
    ),
  });

  await assert.rejects(
    () => client.registerMarketplace({ slug: "x", name: "X", realmType: "P2P" }),
    (err: unknown) => {
      assert.ok(err instanceof HarmosUnavailableError);
      assert.equal(err.retryAfterS, 30);
      return true;
    },
  );
});

test("register needs apiKey", async () => {
  const client = new HarmosClient({
    baseUrl: "https://test.local",
    fetch: stub(() => json(200, {})),
  });

  await assert.rejects(
    () => client.registerMarketplace({ slug: "x", name: "X", realmType: "P2P" }),
    (err: unknown) => err instanceof HarmosAuthError,
  );
});

test("verify success", async () => {
  let captured = "";
  const client = new HarmosClient({
    baseUrl: "https://test.local",
    apiKey: "k",
    fetch: stub((_url, init) => {
      captured = String(init.body);
      return json(200, {
        verified: true,
        key_id: "k1",
        public_key_hex: "ab",
        realm_id: "rlm_x",
        checked_at: 1.0,
        reason: "",
        reason_code: "",
      });
    }),
  });

  const r = await client.verify({
    keyId: "k1",
    payload: '{"order":42}',
    signatureHex: "9a4f",
  });
  assert.equal(r.verified, true);
  assert.ok(captured.includes("eyJvcmRlciI6NDJ9"));
});

test("verify false is a result, not an error", async () => {
  const client = new HarmosClient({
    baseUrl: "https://test.local",
    fetch: stub(() =>
      json(200, {
        verified: false,
        key_id: "k1",
        public_key_hex: "ab",
        realm_id: null,
        checked_at: 1.0,
        reason: "signature mismatch",
        reason_code: "signature_mismatch",
      }),
    ),
  });

  const r = await client.verify({ keyId: "k1", payload: "x", signatureHex: "00" });
  assert.equal(r.verified, false);
  assert.equal(r.reason_code, "signature_mismatch");
});

test("verify needs no apiKey", async () => {
  const client = new HarmosClient({
    baseUrl: "https://test.local",
    fetch: stub((_url, init) => {
      const headers = init.headers as Record<string, string>;
      assert.equal(headers["X-Harmos-API-Key"], undefined);
      return json(200, {
        verified: true,
        key_id: "k1",
        public_key_hex: "ab",
        realm_id: null,
        checked_at: 1.0,
        reason: "",
        reason_code: "",
      });
    }),
  });

  const r = await client.verify({ keyId: "k1", payload: "x", signatureHex: "00" });
  assert.equal(r.verified, true);
});
