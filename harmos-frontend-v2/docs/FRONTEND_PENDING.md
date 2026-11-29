# Frontend pending work

## Verified against the live API and OpenAPI (not assumed)

| Claim in the instruction | Reality | Evidence |
|---|---|---|
| `/v1/trees` returns `{day_tree, checkpoints[], registry:{status, anchor_count}}` | **No.** Actual keys: `as_of, checkpoint, day, days_with_receipts, epoch_day, registry, wire` | live `GET /v1/trees` |
| consistency takes `?from=&to=` | **No.** Requires `from_size`/`to_size` | API returned 422 naming both fields |
| `/v1/conclave/receipts/{id}/merkle-proof` exists | **Not published.** Served route is `/v1/receipts/{id}/merkle-proof` | `openapi.json` path list |
| each leaf carries `receipt_id` | **Unconfirmed.** `DayLeaf` is `{index, digest, leaf_hash}`; log empty, no leaf schema published | live payload + OpenAPI |
| `/v2` fully removed | **Dispute route survives.** `/v2/trees` → 404 but `/v2/verdict/disputes/batch-rule` → 401 | live probes |

## Done
- Tree polls `/v1/trees` every 30s, pauses when hidden, cleans up on destroy.
- Deal room polls; the engine sweep can complete a DELIVERED deal unattended.
- `anchorLabel` — Bitcoin-anchored, confirmation claimed only with a block height.
- `loadConsistency` with the API-required params; never sample-substituted.
- VERIFIED / TAMPERED / COULD NOT CHECK verdict from the browser's own recomputation.
- Clicking a day leaf recomputes its leaf hash locally (not an inclusion proof).
- Tutorial overlay: 7 steps, inline SVG, keyboard nav, first-visit, `?` re-open.
- `/v2` proxy removed; no hardcoded `/v2` in `src`.
- Coverage hole closed: `ask/AnswerCard` and `ask/RepairBlock` are mounted with a
  real card in the interaction suite, including the case where nothing is offered
  and no correction may appear. No module is left unexercised.

## Not buildable from the public contract — needs backend fields first

**"Ask plane 10/10 sealed — results may now carry a sealed badge"** and
**"newly-sealed bazar objects (realm members, shipments, vouches, listing photos,
digital deliveries)"**: OpenAPI publishes no schema with a `leaf_hash`, `sealed`,
or `seal_id` field on any of these objects. Only `MerkleProofResponse` and
`SynodMerkleProofResponse` carry such a key, and both are the response of a
merkle-proof endpoint, not a field on a business object. A badge without a
field behind it is fabrication; the frontend will not render one.

**Fix needed on the backend:** add a seal evidence field (e.g. `seal: { leaf_hash, day_root }`)
to the relevant response schemas, or document the exact public field that
carries the signed leaf. Once the schema carries it, the frontend can display it
without inventing evidence.

## Backend loose ends the frontend noticed

1. **`/v2/verdict/disputes/batch-rule` still answers 401** while `/v2/trees` and
   any unknown `/v2/*` return 404. The running process retains a route deleted
   in commit `fbc1a49` — either the process predates the deployment, or a route
   survived the deletion.
2. **An unreviewed edit to `src/lib/api.ts` landed in commit `fe7f76c`** under a
   message about consistency params. The edit flipped `DISPUTE_API_PREFIX`
   default from `/v2` to `/v1`. The change is consistent with v2 removal but
   was committed without review or a matching message.

## Blocked on the backend
1. ~~`receipt_id` on day leaves~~ — RESOLVED. Served as an opt-in:
   `GET /v1/trees?include_receipt_ids=true`. Wired in TreesView as an explicit
   REVEAL RECEIPT IDS action, off by default and never persisted, so the public
   artifact stays privacy-preserving. A revealed leaf walks its inclusion proof
   through the same verifier the manual field uses.
2. **Conclave-prefixed merkle-proof route** — confirm whether it is intended;
   the plain route is already wired.

## Deferred by the user
- `harmos-pitch/`, `harmos-seal-rs/` — untouched until project end.
- Webhook management UI — wait for the backend's commit confirmation.
