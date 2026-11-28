# Backend seal contract — frontend obligations

Source: backend lead, 5 commits (3339b72, 6082af3, ec0984f, 41d04a7, 63b8f5a).

## Rules that bind the UI

| Plane / object | Seal state | Frontend must |
|---|---|---|
| ask | 10/10 sealed (6082af3) | MAY show sealed; every query/claim/verdict/receipt/evidence/appeal/watch/feedback has a signed leaf |
| bazar | 13/22 sealed (ec0984f) | realm members, shipments, vouches, listing photos, digital deliveries now have verifiable chains |
| oracle, citadel, stamp | **NO seal** (§64) | **NEVER show a sealed badge.** Pure computation, 0 model imports, 0 DB writes. State is sealed at the consumer (agora, custodian, identity, bazar, verdict) |
| EpochAnchor, AnchorProof | **OTS / Bitcoin** (63b8f5a) | Show **"Bitcoin-anchored"**, never "sealed". Verify via scripts/check_anchors.py, not SealVerifier |

## Behavioural changes

- **Rate limit is per-tenant** (3339b72). `tenant:<id>` when authenticated, `ip:<addr>` otherwise. One tenant hitting 429 never affects another. Retry-After still present.
- **Deal state is not static** (41d04a7). `harmos-sweep-engines.timer` runs every 5 min and auto-completes DELIVERED deals past the inspection window with `actor_kind='engine'`. The UI must poll or subscribe; never assume a deal state is final.
- **Revocation rotation** daily at midnight (41d04a7). `GET /v1/verify/revocation-list` returns a fresh bundle. No frontend action.

## Pending — do not build yet

Webhook delivery (real HTTP POST + HMAC-SHA256) is **not committed**. When it lands, the UI shows `response_code`, `last_error`, `dead_lettered` (true after 5 failures), `attempts`. Receivers verify `X-Harmos-Signature: sha256=<hex>`. **Wait for the backend's next message before building webhook UI.**
