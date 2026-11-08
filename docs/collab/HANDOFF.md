# HANDOFF — the baton

Updated by whoever finishes a stage. A session that ends without updating this
file leaves the next session guessing. This revision: 2026-11-08, end of the
collab-corpus programme. Every value below was measured this session or names
its commit.

---

## NOW · 2026-11-08

| Field | Value |
|---|---|
| Position | Stage 4 hardening · branch `stage1-real-pqc` · HEAD `cf1a208` at this writing |
| Suite | **1,682 passed, 32 warnings, exit=0** — bare shell, re-gated this session |
| Ledger | `HARMOS_MASTER_LEDGER_v1.6.md` · **2,331 lines** · D1–D121 · C1–C20 · F1–F39 · E1–E14 |
| Contract digest | `6385dc233d6ab75a9c20343f5da2515a256f4aa9f74e1871639d6e52084779cf` — CONTRACT.md untouched all session; re-verify with `sha256sum` before trusting |
| PQ-100 ladder | **0 of 7** (D120) — published as measured |
| Receipts / anchors | **zero and zero** — nothing is "permanent" yet |
| Titles, canon | Wali Ahmad — Co-Founder & CEO · Noorish Sabah — Co-Founder & President (founder's addendum, 2026-11-08). Ledger §0 corrected to match this date |

The contract digest MUST equal `sha256sum docs/collab/CONTRACT.md`. A mismatch
is a boundary change without a CR.

P0 rows — C16 bars every new feature file while any is open:

| Row | File | State |
|---|---|---|
| P0-01 | `src/harmos/lib/merkle.py` | OPEN — schema DDL at :2130 duplicates migration 0007 |
| P0-02 | `src/harmos/api/v1/verify.py` | CLOSED — F39 wired by `50b6dfe` |
| P0-03 | `src/harmos/core/security.py` | OPEN — never measured, no named invariants |
| P0-04 | `src/harmos/lib/epoch.py` | DECISION — D95, before the first anchor |
| P0-05 | circuits + `provers/ezkl_engine.py` | OPEN — D79/D80/D81 decide whether it stays |

## CLOSED THIS SESSION — the collab-corpus programme

| Item | Evidence |
|---|---|
| The six collab docs complete | HANDOFF `3c59b2a` · MODEL_PROMPTS `602a089` · THEME `2b801ad` · ASK `93e1577`+`8f24223` · QUALITY_GATE `7dee1fc` · RESUME `d020f42` — all batteries green |
| Truth boundary in canon | D118 + C18 (`ac57d3f`); ASK §16 claim classes, `truth-v1` receipt |
| Founder stage decrees | D120/D121 + C19/C20 + E14 (`f2eecdd`, heading fix `c0210b1`) — PQ-100 ladder, the two Records, the counting |
| KUN-CONSTRAINT-SYSTEM v2 | `8faf54a` + `7681647` — KUN-PQ to FRI/SHA-384; D100 resolved by the brief |
| PQ-VERIFICATION programme | `f2d520e` + `6177065` — the after-completion test plan |
| VOICE_PRESENTER design | `f962a0d` — split routing, FishSpeech owner-clone strictly gated, languages probe-gated |
| ROADMAP | `e2dbfbb` + `f0e1a9e` — four gates, fifth surface, build order |
| PARAMETERS.md created | `b3939ca` + `a467a4a` — the register's own missing file, provenance per row |
| Corrections | README suite line `9bec43c` · MODELS T3 row `cf1a208` · manifest quarantine note `052e4b6` |
| RAG knowledge set | **23 files** at `/home/harmos/harmos-rag-knowledge/` — WebUI settings applied and read back |

## NEXT SINGLE ACTION

The **24-file batch upload** into the WebUI Knowledge collection (23 on disk +
`WIRE_FORMAT.md`), then resume in WebUI and begin `harmos-presenter/` per
VOICE_PRESENTER.md — build order: config → corpus → store → retrieve → answer
→ guards → router → voice → api → eval, one file per message with pasted proof.
Then `P0-01 lib/merkle.py`.

## BLOCKED ON — founder decisions; no AI takes them

- **D79** — recompile SAFE or record UNSAFE; everything downstream pins to the vk digest
- **D80** — keep the EZKL proof or recompute-and-attest (Option A is the PQ-clean path)
- **D95** — MMR or RFC 6962. Free until the first anchored root
- **D100 residual** — the 16 KUN parameters (composition, q_kun, N resolved by the brief)
- **D83 form** — SLH-DSA: wait for the wheel, new dependency, or LMS (D84)
- **D106** — co-founder's public-service status; legal, before term sheets
- **Supply-chain section** — blocked on founder scope + signer answers
- **Presenter slots** — reranker model · clone path (per-request vs persistent reference_id) · drama-3 · eval thresholds · the 15–20 investor Q&As (dossiers received 2026-11-08)
- **Q-DECK triad** — four answers: is 2-of-3 with unconditional Aegis veto confirmed? who are the conclave's other two agents? do the three names render on the deck? is the conclave wired to real tool calls (CURRENT) or designed (IN BUILD)?

## THE WORK QUEUE, IN ORDER

| # | Item | State |
|---|---|---|
| 1 | 24-file batch upload | now |
| 2 | `harmos-presenter/` build | design complete (`f962a0d`); builds in resumed sessions |
| 2b | `docs/collab/QDECK-CONCLAVE.md` — the triad's design: roles, 2-of-3 quorum, Aegis veto, deck rendering | pending the founder's four answers |
| 3 | P0-01 merkle.py → P0-03 security.py → P0-05 circuit | C16 lifts when closed |
| 4 | Bazar API: shared rate store (redis ≥5.1.0) | C12 blocker |
| 5 | ASK completion: §23.1 ingestion, S4 tables, `ask-v1` | Lane 2 issues receipts |
| 6 | Frontend debt: D115 ghost screens, D114 copy, D117 claim gate, D116 CI | claim errors prevented |
| 7 | Stage 5 free window: SHA-384 root, E6, D95, genesis, first anchor | the one-way door |

## WHAT THE NEXT SESSION MUST NOT DO

- **Skip the final cross-check.** Every file: gate → battery → gated commit →
  **cross-check after the commit**. A file is not done until the cross-check
  passes. This is the founder's standing order, 2026-11-08 — permanent.
- `git add -A` — in-flight in the tree: `STATE.yaml`, `BLUEPRINT.v2.md`,
  `wire_audit.py`, `package.json`, `BootSequence.svelte`, `api.ts`
- claim "zero-knowledge" or "post-quantum" for the conservation proof (F22, C2)
- claim any superlative without its measure, comparator and date (C19)
- put the ledger into RAG — paste it whole into the DOCS 1.05M window
- route noorix-coder ↔ challenger as corroboration — same blob (C13)
- clone any voice but the owner's (VOICE_PRESENTER §5A)
- break the presenter pipeline — BACKEND-AI never touches `harmos-presenter/`; the frontend touches only its client module and the H button (VOICE_PRESENTER §14)
- re-raise RETIRED findings; consume a name value as a parameter (C20)

## MODEL ROUTING

| Window | Model | Provider | Tools | RAG |
|---|---|---|---|---|
| T3-LOCAL | aegis:40b — WebUI preset stays EMPTY | Ollama | OFF | OFF |
| T3-FAST | noorix-social | Ollama | OFF | OFF |
| BACKEND-AI | GLM 5.3 | OpenRouter | on | on |
| FRONTEND-AI | GLM 5.3 Flash | OpenRouter | on | on |
| DOCS | GPT-6 Luna (1.05M ctx) | OpenRouter | on | on |

Presenter routing (VOICE_PRESENTER §5): embed, rerank, chat, intent LOCAL via
the gateway; ASR local faster-whisper; TTS `fish-audio/s2.1-pro` via
OpenRouter, owner's cloned voice, consent-gated.

## RAG STATE

23 files at `/home/harmos/harmos-rag-knowledge/`: the collab set (CONTRACT,
COMMAND_PROTOCOL, SESSION_START, MODELS, both relays, HANDOFF, MODEL_PROMPTS,
QUALITY_GATE, RESUME_FORMAT, ROADMAP), THREAT_MODEL, AUDIT, BACKEND_README,
PROOF-SYSTEM, KUN-CONSTRAINT-SYSTEM, PQ-VERIFICATION, VOICE_PRESENTER,
CBOM.json, motionRegistry.ts, THEME_CONTRACT, ASK_CONTRACT, PARAMETERS.
Settings applied and read back: header splitter ON · extensions md/txt/json/ts ·
base_url clean. Never into RAG: the ledger (whole-paste only), T3 source,
`.env`/`pqc.env`/`*.key`, the owner's voice clip (biometric — `voice/owner.wav`
stays on the presenter server, gitignored).

## MEASURED CONSTANTS (for the next AI)

- Suite 1,682 bare-shell; KAT 348,766 B; signatures 4,627 B / pk 2,592 B — absolute
- `cryptography` 50.0.2: **ML-KEM present · SLH-DSA absent** (import-probed)
- manifest: `post_quantum: false` + quarantine note (`052e4b6`); `check_mode: UNSAFE` (D79 open)
- PQ numbers: SHA-256 collision 2^128 / 2^85.3 (BHT) · SHA-384 2^192 / 2^128 · ML-DSA-87 ~2^192 / ~2^128 · BN254, Ed25519 broken by Shor
- KUN-PQ target: FRI + Fiat-Shamir — unconditional in the QROM; SHA-384 inner; twelve tests are the bar
- E-series: 2 of 13 run (E1, E4 exit-4); E14 defined, NOT RUN; quality, not security (D108)
- Highest-value unbuilt: E13 second verifier (D101) — without it, "anyone can verify" is the verified party vouching for itself
- Absent, never cite as existing: `workspace/bin/ws-check`, `tasks/`, `evidence/`, `ABJAD_CHARTER.md`, `SECURITY.md`, `LICENSE`, `CHANGELOG.md`, `emit_vectors.py`