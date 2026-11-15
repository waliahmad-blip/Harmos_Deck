> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.
> RETIRED 2026-11-13 (D125). Workflow authority: docs/collab/HANDOFF.md + ledger Appendix G/H. Retained for provenance and the stage audit. Do not execute.

# ROADMAP — the four gates, the fifth surface, and the order of building

| | |
|---|---|
| Status | IN BUILD — the map is current as of 2026-11-08 and is re-dated at every stage close |
| Authority | the ledger's stage plan (Section 5), the founder's product orders, D120 (PQ-100), D121 |
| Audience | every session that asks "what is HARMOS and where is it going" — the presenter's roadmap corpus source |

---

## 1 · Where the project is, measured 2026-11-08

| Fact | Value |
|---|---|
| Position | Stage 4 hardening · branch `stage1-real-pqc` |
| Suite | 1,682 passed from a bare shell, exit=0 (re-gated this date) |
| Receipts / anchors | 16 receipts in the log (14 pre-genesis non-canon, 2 canon) - zero ASK receipts, zero anchors; nothing is permanent yet |
| PQ-100 ladder | **0 of 7** (D120) — published as measured |
| Register | D1–D121 · C1–C20 · F1–F39 · E1–E14 · ledger 2,331 lines |
| P0 rows open | merkle.py (P0-01), security.py (P0-03), circuit (P0-05); epoch.py is a decision row (P0-04); verify.py closed (P0-02, F39) |
| Open finding on the manifest path | F38 — KeyFingerprint accepts 16 hex while ML-DSA-87 keys hash to 64; two self-tests fail (pre-existing, proven) |

## 2 · The four gates and the fifth surface

The frontend is built boot → gates → doors. All measured on disk:

| Gate | Route | What it is | State |
|---|---|---|---|
| 1 · DECK | boot → observer deck → unlocked deck | the control room, the live system | built (App.svelte, BootSequence 314 L) |
| 2 · BAZAR | `/bazar` — a floor, not a page | the verified marketplace: B2B, B2C, C2C — any marketplace calls HARMOS to verify what it transacts | backend built (11 services, mounted), 0 rows; C12 rate-store blocker before the first tenant |
| 3 · ASK — Lane 2 | `/ask` | trust decisions for everyone: bring any model's answer (deepseek, gemini, claude, qwen), receive a verdict with evidence and a public receipt | engine exists (6,176 lines, mounted); §23.1 ingestion, S4 calibration, threshold set pending |
| 4 · VERIFY — Lane 1 | `/verify/:id` | the world verifies receipts anchored on Bitcoin — no account, no trust in the operator | built and fail-closed; the room is empty until the first anchor |
| The H button | above all four | the presenter — the voice of the whole: presents on the founder's behalf, answers by voice and text, crowd to one voice at a time, weights never leaving the machine | designed (VOICE_PRESENTER.md), build next |

## 3 · The build order

| Phase | Work | Gate that opens |
|---|---|---|
| Now — docs | the RAG batch uploads; sessions resume in WebUI | the corpus complete |
| Presenter build | `harmos-presenter/` per VOICE_PRESENTER.md, on the founder's server | the H button goes live |
| Frontend debt | resolve the eight ghost screens (D115 — build or remove), consolidate the copy modules (D114), the claim render gate (D117), the frontend CI job (D116) | the 122 claim errors stay prevented; `npm run check` becomes a gate, not an observation |
| Stage 4 close | P0-01 merkle.py, P0-03 security.py, then P0-05 (D79/D80/D81 first — circuit work before those decisions may be wasted) | C16 lifts; new feature files allowed |
| Bazar API | shared rate store (redis ≥5.1.0, already a dependency), per-tenant sub-tree roots | C12 lifts; the first tenant can sign |
| ASK completion | §23.1 ingestion contract, S4 calibration tables, threshold set `ask-v1`, provider registrations (founder's) | Lane 2 issues real receipts |
| Stage 5 — the free window | SHA-384 root (D85), E6 clock skew, D95 MMR decision, genesis epoch 0 (§28.3), first-anchor drill | **the first anchor** — the one-way door closes |
| Stage 6+ | PUF (STAMP), HSM (CITADEL), witnesses (§26 — independent OPERATORS, ML-DSA-44 cosigns), the second verifier (E13) | the 7/7 ladder rungs |

## 4 · The PQ-100 ladder (D120) — the claim instrument

| Rung | Test | State |
|---|---|---|
| R1 | ML-DSA-87 receipts, KAT + size asserts | CURRENT (primitive); rung passes at platform completion |
| R2 | SLH-DSA second family on the daily root | decided (D83); wheel absent — dependency decision pending |
| R3 | SHA-384 checkpoint root | decided (D85); unbuilt; free until the first anchor |
| R4 | hash-only permanence via OTS → Bitcoin | the design is CURRENT; rung passes at the first anchor |
| R5 | ML-KEM transport hybrid | wheel present; wiring pending |
| R6 | session tokens HS256-or-better | unprobed — one grep decides |
| R7 | KUN-PQ — this project's own hash-based constraint system (KUN-CONSTRAINT-SYSTEM.md v2) | design complete; the twelve are the bar |

The permitted claim at 7/7 (D120 §4): "The only receipt system whose full loop
is post-quantum — Cat-5 signatures, 128-bit PQ collision at the root, hash-only
permanence, PQ transport — independently verified (E13) and a profile of an
IETF Proposed Standard (D87)." Until then the ladder table IS the claim,
published at 0/7.

## 5 · The founder's decisions still open

| Decision | What it gates |
|---|---|
| D79 | recompile SAFE or record UNSAFE — everything downstream pins to the vk digest |
| D80 | keep the EZKL proof or recompute-and-attest (Option A is the PQ-clean path) |
| D95 | MMR or RFC 6962 — free until the first anchor |
| D100 residual | the 16 parameters' calibration (composition, q_kun and N are resolved by the KUN brief) |
| D83 form | SLH-DSA: wait for the wheel, add a dependency, or LMS (D84) |
| Reranker model, clone path, drama-3, eval thresholds | the presenter build |
| Supply-chain scope and signer | the supply-chain ledger section |
| The two dossiers | the presenter's approved-answers corpus |
| **D106** | the co-founder's public-service status — legal, resolves before term sheets |

## 6 · Files declared, not yet built

| File | Declared by | State |
|---|---|---|
| `PARAMETERS.md` | D93 M4, tawātur | committed `b3939ca` |
| `docs/cosmos/ABJAD_CHARTER.md` | ledger §6 | absent; founder's framing |
| `SECURITY.md` · `LICENSE` · `CHANGELOG.md` | good practice | absent; LICENSE is a legal decision |
| `workspace/bin/ws-check` | QUALITY_GATE.md | specified as `scripts/ws_check.py`, not built |
| `scripts/emit_vectors.py` | WIRE_FORMAT's 25 VECTOR-PENDING | absent; freezing waits on it |
| `docs/collab/QDECK-CONCLAVE.md` | the triad's design | authored — canon: harmos-system-prompt.md (45/32/23, AFFIRM/DISSENT/VETO, unconditional Aegis veto); five governance answers open (Q1–Q5) |

## 7 · What this roadmap forbids

- No superlative without its measure, comparator and date (C19).
- No "zero-knowledge" for the conservation proof; no PQ claim for BN254 (C1, C2).
- No "permanent" before the first anchor; no "receipt is on Bitcoin" — the root
  is anchored, the receipt is included in it.
- No new feature file while a P0 row is open (C16). No new screen outside
  THEME_CONTRACT (D110). No claim ahead of its gate — ever.

## 8 · The one-line story, at each date

- Today: "A post-quantum receipt engine with 1,682 passing tests, zero
  receipts, an honest 0/7 ladder, and the plan that reaches 7/7."
- At the first anchor: "Receipts are now permanent — hash-anchored into Bitcoin,
  verifiable by any stranger at /verify."
- At 7/7: the D120 §4 sentence — the only permitted superlative, because every
  clause of it is independently checkable that day.