# HARMOS INTERFACE CONTRACT

Status: FROZEN from 2026-11-08. Supersedes nothing; this is the first version.
Owner: both AIs, jointly. Neither may edit this file alone.
Change process: a CR file in docs/collab/CHANGE_REQUESTS/, signed by the human.

A change to this file without a CR is a contract breach on either side. If the
backend changes a response and does not append a CR, the frontend is entitled to
keep rendering the old shape and the bug is the backend's.

---

## 0. What this file is, and what it is not

IS: the exact surface two independent workers share. Methods, paths, field
names, error codes, vocabularies, and the banned-word list.

IS NOT: the canonical wire encoding (that is harmos-backend/docs/WIRE_FORMAT.md,
723 lines, normative), the module list (that is lib/planes.py, computed),
the threat model (THREAT_MODEL.md), or the ledger (HARMOS_MASTER_LEDGER_v1.6.md).

Where this file and WIRE_FORMAT.md disagree, WIRE_FORMAT.md wins and this file
is defective.

---

## 1. Status vocabulary — three values, no others

| Tag | Means | May a screen render it? |
|---|---|---|
| CURRENT | a passing test establishes it exists | yes |
| IN BUILD | decided, assigned, no passing test | only with the tag visible |
| RETIRED | never on any artifact | no |

Source: D59, D62 §3. Enforced by the claim render gate (§23 M3), which is
declared and NOT built.

---

## 2. The three verify states — never two

A receipt is in exactly one of these. A boolean is a contract violation.

| State | Meaning | Required rendering |
|---|---|---|
| `unsigned` | no signature present, or signature does not verify | "not signed" |
| `signed-not-anchored` | signature verifies, no Bitcoin attestation | "signed, not anchored" |
| `anchored` | signature verifies AND checkpoint is anchored at a confirmed block | "anchored at block N" |

HARD RULE: `block_height: null` renders **"not anchored"**. Never `0`, never a
dash, never blank, never "pending". Source: D58 §7, WIRE_FORMAT §9.4.

Today every receipt is `null`, because `ask_receipts` holds 0 rows.

---

## 3. Verifier surface — Router #22

Mounted at `fbe36a0`, rate-limited at `064683f`. Prefix `/verify`; public paths
carry `/v1/verify/...`.

| Method | Path | Request | Response |
|---|---|---|---|
| POST | `/v1/verify/proof/{batch_id}` | proof bytes (capped) | see §4 |
| GET | `/v1/verify/artifacts/{digest}` | none | artifact bytes, content-addressed, idempotent |

Both are `shared_limit`-scoped: `verify-proof` and `verify-artifact`.

CONFIGURED LIMITS, test values in `conftest.py`, production values in `.env`:
- `HARMOS_VERIFY_MAX_PROOF_BYTES` — hard ceiling **4 MiB** (validator rejects above)
- `HARMOS_VERIFY_MAX_ARTIFACT_BYTES` — 8 MiB default
- `kzg.srs` is 16,777,476 B and **exceeds the artifact cap by exactly 2.0×** (D67 §5)
  so the artifact route currently cannot serve the file the verifier needs.

---

## 4. Response envelope

Success and failure never share a shape.

Success:
{ "ok": true, "data": { ... } }


Failure:
{ "ok": false, "error": { "code": "", "text": "" } }



`code` and `text` come from WIRE_FORMAT.md §12.1 verbatim. 47 codes. Two
implementations must agree byte for byte on `text` — that is the second
verifier's acceptance test (D93, E13).

NEVER a 200 for a failure. The `/v1/agent/chat` silent-200 class is the failure
D28 forbids; if you find one, it is a bug on the backend, not a frontend matter.

---

## 5. Receipt surface — currently IN BUILD

Routes exist; data does not (`ask_receipts` = 0 rows; a 404 on
`/v1/ask/verify/rcpt_deadbeef` is a **handled not-found**, not a missing route).

| Method | Path | State |
|---|---|---|
| GET | `/v1/receipts/{receipt_id}/merkle-proof` | IN BUILD |
| GET | `/v1/receipts/{receipt_id}/verify` | IN BUILD |
| GET | `/v1/ask/verify/{receipt_id}` | IN BUILD |
| GET | `/v1/chronicle/epochs` | CURRENT |
| GET | `/v1/chronicle/anchors` | CURRENT |
| GET | `/v1/chronicle/anchors/status` | CURRENT |
| POST | `/v1/chronicle/anchors/generate` | **BROKEN — 402 at every commit** |

Contract gap, measured in D58 §5: `has_receipt`, `signature_ok`,
`receipt_digest_hex`, `path_hex`, `root`, `block_height`, `fingerprint` exist
**nowhere** in `src/harmos`. The frontend panel renders a contract the backend
has never produced.

RESOLUTION, binding: one projection endpoint maps real columns onto the panel's
existing spelling. **The panel is not renamed.** The backend adapts to the panel,
not the reverse.

---

## 6. Receipt id is a string

Real ids are `rcpt_<hex>`. The frontend must not coerce, truncate, or number
them. Leaf index is a separate value forever (D51 §5).

Leaf 1 is receipt #15 (D51 §4). Receipts 1–14 are pre-genesis and can never be
inserted behind genesis.

KNOWN DEFECT: `WIRE_FORMAT.md` declares `first_receipt_id` as `u64` while real
ids are strings (D67 §4). A freeze blocker, unfixed.

---

## 7. ASK — four verdicts, five signals

Full specification: `docs/ASK_CONTRACT.md` (declared, not yet written).

| Verdict | Means | Colour class |
|---|---|---|
| `USE` | well supported for ordinary reliance | pass |
| `CHECK` | dependence possible, a stated condition must be met | caution |
| `DO NOT USE` | contradicted or unsupported in a way that matters | fail |
| `UNKNOWN` | not enough checkable evidence either way | neutral |

`UNKNOWN` is **expected to be the largest bucket**. A system with a near-zero
UNKNOWN rate is lying about its coverage.

Ingestion mode must render with the verdict (App. B §23.1). `M1` renders as
"graded user-supplied text" — never as HARMOS endorsement.

---

## 8. Banned strings — hard, enforced by scan where a scan exists

| Banned | Reason |
|---|---|
| "zero-knowledge" / "ZK" for the conservation proof | inputs and outputs are Public (F22, D75) |
| "post-quantum" / "quantum-proof" for the conservation proof | BN254 (C2) |
| "permanent" for an unanchored receipt | WIRE_FORMAT §9.4 |
| "receipt is on Bitcoin" | the ROOT is anchored; the receipt is included in it |
| "accurate" / "correctness %" for an ASK verdict | ASK grades support, not truth (C11) |
| "most advanced" / "most secure" / "first" / "best" | C14, D109 |
| "witness" for anything HARMOS operates | C9 — that is a replica |
| any numeral in prose | read it from `plane_count()` |

---

## 9. Copy modules — debt that blocks the scan

Three exist: `copy.ts` (274 L), `glossary.ts` (171 L, **zero importers**),
`verifyCopy.ts` (111 L, the only one the verify surface imports).

The plain-language scan gate expects ONE dictionary pair. It cannot be written
over three. Consolidation is owed (D114) and it blocks the claim render gate.

Until consolidated, no new copy module may be added (C16, D114).

---

## 10. Design authority

Theme: `THEME_CONTRACT.md` — **does not exist**. No token has been extracted
(§29). No new screen may be built until it does.

Motion: `motionRegistry.ts` — **does not exist**. Every new screen needs a
registry entry with a new `id` and a new `keyframes` name (C15, D111).

Known and binding from existing files: Svelte 5, Vite 6, TypeScript 5.7,
`npm run check` = svelte-check + tsc, must report 0 errors 0 warnings.

---

## 11. What neither side may do alone

| Action | Requires |
|---|---|
| edit this file | a CR, signed by the human |
| change a response field name | a CR + frontend acknowledgement |
| add a route | registry entry in `planes.py` (gate: every mounted prefix registered exactly once) |
| add a verdict value | threshold set version bump (C10) |
| rename a codename | forbidden — D12, §12 of the ledger |
| `git add -A` | forbidden — this tree carries other workers' edits |

---

## 12. Drift detection

`docs/collab/SESSION_START.md` computes `sha256sum CONTRACT.md` and compares it
to the digest recorded in `HANDOFF.md`. A mismatch means one side changed the
boundary without a CR. Stop and report.

---

END OF CONTRACT v1 — 2026-11-08