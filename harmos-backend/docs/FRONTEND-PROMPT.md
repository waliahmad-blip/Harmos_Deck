# Frontend AI — the gaps to close

**Status:** audit output, 2026-12-05. The backend is up; the frontend
calls 40+ endpoints. This file lists what's missing and what to fix.

## 1. Merkle sync — VERIFIED, no action

| Constant | Backend | Frontend | Match |
|---|---|---|---|
| leaf prefix | `harmos/merkle/leaf/v2-sha512\x00` | same | ✅ |
| node prefix | `harmos/merkle/node/v2-sha512\x00` | same | ✅ |
| hash | SHA-512 | SHA-512 (WebCrypto) | ✅ |
| digest length | 64 bytes | 64 bytes | ✅ |

The frontend's `verifyProof.ts`, `rfc6962.ts`, `MerkleAscent.svelte`,
`consistency.ts`, `receiptProof.ts`, `newsProof.ts` all use the correct
domain tags. **No Merkle gap.**

## 2. Endpoint gaps

(filled from the audit output — every frontend call with no backend route)

## 3. Wiring gaps

- `VITE_API_URL` — the frontend reads it; the deck says `api.harmos.ai`.
  Confirm the env var is set in the build.
- Auth headers — the frontend must send the API key on every `/v1/*`
  call that requires it. The backend enforces `auth_enforced: true`.

## 4. What the frontend does NOT implement

- **OTS proof verification** — the frontend shows the anchor, not the
  proof. The backend has `AnchorProofModel` with `proof_bytes` +
  `proof_sha256`. The frontend could verify `sha256(proof_bytes) ==
  proof_sha256` client-side.
- **Multi-proof verification** — single inclusion only. The backend has
  `verify_multi_inclusion`.
- **Batch manifest verification** — the backend has
  `sign_batch_manifest` / `verify_anchor_record`.

## 5. The prompt for the frontend AI

> You are the frontend AI for Harmos. The backend is up at
> `api.harmos.ai` (healthz returns 200). The Merkle verification is
> already synced — do not touch `verifyProof.ts`, `rfc6962.ts`,
> `MerkleAscent.svelte`, `consistency.ts`, `receiptProof.ts`, or
> `newsProof.ts`.
>
> **Task 1 — close the endpoint gaps.** The audit found N frontend
> calls with no backend route. For each, either (a) the backend route
> exists under a different path — fix the frontend call, or (b) the
> route is genuinely missing — report it to the backend AI.
>
> **Task 2 — add OTS proof verification.** The backend stores
> `proof_bytes` + `proof_sha256` in `AnchorProofModel`. Add a
> client-side check: `sha256(proof_bytes) == proof_sha256`. Show the
> result in the anchor view.
>
> **Task 3 — add multi-proof verification.** The backend has
> `verify_multi_inclusion`. Add a UI for verifying multiple leaves
> against one root.
>
> **Task 4 — confirm the auth headers.** Every `/v1/*` call that
> requires auth must send the API key. The backend enforces
> `auth_enforced: true`.
>
> **Do not** change the Merkle prefix, the hash function, or the
> digest length. They are byte-identical to the backend and verified.

## 6. The 18 unused backend routes

The backend serves these; the frontend does not call them. Each is a
real feature the UI is missing.

| Route | What it does | Priority |
|---|---|---|
| `/v1/conclave/escrow/{escrow_id}/cosign` | co-sign an escrow action | HIGH |
| `/v1/conclave/escrow/{escrow_id}/delegate` | delegate an escrow action | HIGH |
| `/v1/conclave/escrow/{escrow_id}/resolve` | resolve an escrow action | HIGH |
| `/v1/conclave/receipts/{receipt_id}/export` | export a receipt | MEDIUM |
| `/v1/conclave/receipts/{receipt_id}/merkle-proof` | fetch a Merkle proof | HIGH |
| `/v1/identity/capabilities/{capability_id}` | read a capability | MEDIUM |
| `/v1/identity/capabilities/{capability_id}/consume` | consume a capability | MEDIUM |
| `/v1/identity/events` | identity event log | LOW |
| `/v1/oracle/news` | news list | HIGH |
| `/v1/oracle/news/{item_id}` | news item | HIGH |
| `/v1/oracle/news/{item_id}/correct` | submit a correction | MEDIUM |
| `/v1/oracle/news/{item_id}/proof` | news proof | MEDIUM |
| `/v1/oracle/news/health` | news health | LOW |
| `/v1/sentinel/circuit-breaker/status` | circuit breaker state | MEDIUM |
| `/v1/sentinel/dead-mans-switch/watchdog` | dead man's switch | MEDIUM |
| `/v1/sentinel/quarantine` | quarantine list | MEDIUM |
| `/v1/stamp/status` | stamp plane status | LOW |
| `/v1/stamp/twins` | digital twins | MEDIUM |

**The prompt addition:** "Add UI for the 18 routes in §6. The HIGH
priority ones are the conclave escrow lifecycle (cosign/delegate/resolve),
the Merkle proof fetch, and the oracle news plane. The MEDIUM ones are
the identity capabilities, the sentinel circuit breaker, and the stamp
twins."
