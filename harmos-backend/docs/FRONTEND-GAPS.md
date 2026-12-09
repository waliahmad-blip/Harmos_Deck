# Frontend ↔ Backend Gaps (audit 2026-12-05)

**Status:** audit output. The frontend Merkle is SYNCED; the gaps below
are endpoint and wiring items.

## 1. Merkle sync — VERIFIED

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

(filled from the audit — env vars, base URLs, auth headers)

## 4. What the frontend does NOT implement

- OTS proof verification (the frontend shows the anchor, not the proof)
- Multi-proof verification (single inclusion only)
- Batch manifest verification

## 5. The prompt for the frontend AI

See `docs/FRONTEND-PROMPT.md` (generated alongside this file).

## Cross-reference: KUN I300 (2026-12-09)

- I300-EXP verified-claim UI labeling (experimental badge, claim-detail
  surfacing) — see FRONTEND-PROMPT.md "KUN I300 STATUS" section
- Security-figure display gating: UI must not render bit-figure claims
  until the soundness calculator certifies (STACK-STRENGTH.md wording)
- (backend-side, for awareness) K6 chain has no Rust parity yet

