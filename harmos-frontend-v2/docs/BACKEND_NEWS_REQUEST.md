# Backend request — `/v1/oracle/news` (quantum-grade)

From: frontend. Status: **not built**. Nothing in the 846 published paths serves
news, so the deck cannot show a headline without inventing one. This is the
contract the frontend will wire against the moment it exists.

## Why it must be sealed like every other plane

A headline is a claim about the world. If the deck shows one, a reader must be
able to check where it came from, when it was published, when Harmos retrieved
it, and that it has not been edited since. That is the same guarantee a verdict
carries. An unsealed news feed would be the only surface on the deck where a
reader has to take our word for it.

## Endpoints

### `GET /v1/oracle/news` — public, no auth
Query params (document the exact names in OpenAPI; do not make the client guess):
- `limit` (int, default 20, max 100)
- `since` (unix seconds, optional)
- `topic` (token, optional; e.g. `crypto`, `macro`, `security`)
- `cursor` (opaque string, optional)

Response:
```json
{
  "as_of": "2026-11-29T00:00:00+00:00",
  "base_topic": "all",
  "next_cursor": null,
  "items": [
    {
      "item_id": "string",
      "receipt_id": "string",
      "headline": "string",
      "summary": "string",
      "url": "https://…",
      "publisher": "string",
      "source_tier": "t1|t2|t3|t4|t5",
      "author": "string|null",
      "published_at": 1795853261,
      "retrieved_at": 1795853290,
      "topic": "crypto",
      "assets": ["ETH", "SOL"],
      "stance": "neutral|bullish|bearish",
      "content_hash": "64-hex",
      "leaf_hash": "128-hex",
      "cluster_id": "string|null",
      "duplicate_of": "string|null"
    }
  ]
}
GET /v1/oracle/news/{item_id} — public
One item, same shape, plus body_excerpt (≤ 2000 chars, never full text — we do
not republish other people's articles) and corrections: [].
GET /v1/oracle/news/{item_id}/proof — public
RFC 6962 inclusion proof, identical in shape to /v1/trees/proof/{receipt_id}
so the existing rfc6962.ts verifier works unchanged: leaf, day, checkpoint,
anchor. Do not invent a second proof format.
Non-negotiable requirements
Publish the schema in OpenAPI. The day-leaf shape was never published, and
that alone blocked click-through proofs on the tree. Name every field.
receipt_id on every list item. Without it the frontend cannot link a row
to its proof. This is exactly the gap that blocks the Merkle leaf click today.
published_at and retrieved_at are both required and distinct. Freshness
is computed from published_at; staleness of our copy from retrieved_at.
Never serve a seeded or static table without saying so. The currency
quotes endpoint returns six round values sharing one identical last_updated
to the millisecond. That is a seed table, and the UI cannot honestly call it
live. Add feed_mode: "live" | "seed" | "cached" to every response.
No fabrication on failure. If the upstream feed is down, return
200 with items: [] and feed_mode plus reason, or 503 with a detail.
Never return stale items with fresh timestamps.
Deduplicate and cluster. Same story from six outlets is one cluster with
six sources, not six headlines. cluster_id + duplicate_of make that visible.
Per-tenant rate limits, consistent with 3339b72. Document the bucket.
ETag / If-None-Match on the list endpoint so a 30s poll is cheap.
Seal every item into the day tree so it appears as a leaf and is
Bitcoin-anchored with everything else.
Corrections are append-only. A corrected headline keeps its original
content_hash in corrections[] with the new one; it is never silently rewritten.
What the frontend will do with it
A news rail on the deck: headline, publisher, source tier, age from
published_at, cluster count, and a verify action that walks the inclusion proof
locally and renders VERIFIED / TAMPERED. No headline without a receipt. No
invented summary. No full-text republishing.
Also requested while you are in there
/v1/stamp/fx/quotes/{pair} returns 500 for EURUSD. It is a published route.
/v1/billing/currencies/quotes is a seed table. If a live price feed is
intended, it needs an upstream connector and feed_mode. The frontend will not
call a third-party price API directly: a key in browser code is a leaked secret
and it bypasses the provenance and seal layer.
/v1/identity/login/begin and /finish are served and never called. The
deck describes passkeys in prose (bazar/Join.svelte) and never performs the
ceremony. Confirm the request/response shapes and the frontend will wire it.
/v2/verdict/disputes/batch-rule still answers 401 after fbc1a49 deleted
the v2 router, while /v2/trees correctly 404s.
