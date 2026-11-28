# Frontend pending work

## P0 — Merkle tree: make it alive (backend instruction, high priority)
Visual must NOT change. Wire data only.
- `GET /v1/trees` — day tree + checkpoint log + registry status. **Poll every 30s.**
- `GET /v1/trees/proof/{receipt_id}` — inclusion proof on leaf click.
- `GET /v1/trees/consistency?from=N&to=M` — consistency between checkpoint sizes.
- `GET /v1/conclave/receipts/{id}/merkle-proof` — RFC 6962 proof.
- Verify locally with `rfc6962.ts`; render **VERIFIED** / **TAMPERED**.
- Odd nodes are **promoted, never duplicated** (RFC 6962).
- Anchors read **"Bitcoin-anchored"**, never "sealed".
- Schema: `docs/WIRE_FORMAT.md`.

## P0 — Tutorial overlay (7 steps, first visit, dismissible, re-openable from "?")
Dark overlay, progress dots, Next / Skip / Done, one inline SVG diagram per step,
no external assets, matches current theme. Steps: what a Merkle tree is; why Harmos
uses one; what a leaf is; what the root is; what the checkpoint log shows; what the
anchor shows; how to verify a leaf by clicking it.

## P1 — Backend contract gaps (proven by audit)
- `bazar/DealRoom.svelte` has **no polling**. The engine sweep completes DELIVERED
  deals every 5 min with `actor_kind='engine'`; the room shows stale state as current.
- Newly-sealed bazar objects have no evidence surface yet: realm members, shipments,
  vouches, listing photos, digital deliveries (ec0984f, 13/22).
- Ask plane is 10/10 sealed (6082af3) — results may now carry a sealed badge.

## P2 — Deferred by the user
- `harmos-pitch/` and `harmos-seal-rs/` — leave untouched until project end.
- Webhook management UI — **blocked**, wait for the backend's commit confirmation.

## Not work (investigated and closed)
- Em-dash lines — correct typography, not a defect.
- vite proxy `/` catch-all — never existed; the real gap was `/v2`, fixed.
- `review vote` plane — contract defect, fix at source in `docs/API_CONTRACT.md` (backend).
