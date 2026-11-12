- Carried-class citations: D28, D36, D43, D51, F17 cite ledger v1.4, never committed — carried, not wrong; do not re-investigate
- Corpus rules, binding: nothing enters the knowledge set without its battery · no escaped pipes in table cells (check 6b, table rows only — math-mode norms are legitimate) · patch anchors read from disk, never memory · a changed fact gets a dependency sweep · refresh the knowledge copy after every corpus change
# HANDOFF — the baton

Updated by whoever finishes a stage. A session that ends without updating this
file leaves the next session guessing. This revision: 2026-11-11, the
deep-audit fix. Every value below is current as of this date or names
its commit.

---

## NOW · 2026-11-11

| Field | Value |
|---|---|
| Position | Stage 4 hardening · branch `stage1-real-pqc` · HEAD `02b0941` at this writing (moves with every commit - trust git log, not this row) |
| Suite | **1,686 passed, 32 warnings, exit=0** — bare shell, re-gated 2026-11-12 (1,682 baseline + 4 new B-4 tests, zero deletions; dated ruling) |
| Ledger | `HARMOS_MASTER_LEDGER_v1.6.md` · 2,433 lines · D1–D124 · C1–C20 · E1–E14 |
| Contract digest | `6385dc233d6ab75a9c20343f5da2515a256f4aa9f74e1871639d6e52084779cf` — CONTRACT.md untouched all session; re-verify with `sha256sum` before trusting |
| PQ-100 ladder | **0 of 7** (D120) — published as measured |
| Receipts / anchors | 16 receipts in the log (14 pre-genesis non-canon, 2 canon) - zero ASK receipts, zero anchors; nothing is permanent yet |
| Titles, canon | Wali Ahmad — Co-Founder & CEO · Noorish Sabah — Co-Founder & President (founder's addendum, 2026-11-08). Ledger §0 corrected to match this date |

The contract digest MUST equal `sha256sum docs/collab/CONTRACT.md`. A mismatch
is a boundary change without a CR.

P0 rows — C16 bars every new feature file while any is open:

| Row | File | State |
|---|---|---|
| P0-01 | `src/harmos/lib/merkle.py` | CLOSED — e8af43b (duplicate DDL deleted; check_schema_matches_migrations() at :3135-3166); the 226-line function nonexistent per the 2026-11-10 AST sweep. verify_multi_inclusion cut 82→49 lines in 1e8a49c (zero behavior change; cross-check pending). C16 STILL BARS: P0-03 and P0-05 remain open. |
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
| RAG knowledge set | **31 files**, uploaded + verified 2026-11-11 (three-True check) — manifest at /home/harmos/harmos-upload-manifest.sha256 |
| Audit close-out | AUDIT tables, CBOM C5, ZK-doc F22, QDECK canon amendment, patent wording, README suite lines, Modelfile.aegis tracked (0c42b25) |
| Corpus de-staled | MODEL_PROMPTS DOCS block, ASK §12, PQ-VERIFICATION §7.1 (PARAMETERS exists, b3939ca); WIRE_FORMAT battery: rows 570/572 + escaped pipes RECORDED, founder-gated; repo_audit declared in QUALITY_GATE |

## NEXT SINGLE ACTION

**B-4**: the 6b remediation, BACKEND half — new migration
`0015_retire_revenue_split` (versions/ tops at `0014_anchors_proofs`,
revision string read from disk), drop the three `split_*_pct` columns,
`import sqlalchemy as sa` in the header, aegis CORRECTIONS folded
(import + down_revision from disk), fee_engine.py and billing.py OUT by
founder decision, retire the sentinel/treasury route. Pre-apply anchor
reads done; UNREAD windows (schemas :1021, bazar_realm.py :636–674,
api/v1/bazar.py :1484–1494) finalize from them. Suite (1,682 or a named
deleted-test delta) → commit by explicit path → HANDOFF flip →
cross-check. B-1r CLOSED: `e8af43b` + `1e8a49c` (82→49), cross-check
PASSED. The presenter build (33 files, `35c0c83`) continues in the
advisor window per the ADDON orders.

## BLOCKED ON — founder decisions; no AI takes them

- **D79** — recompile SAFE or record UNSAFE; everything downstream pins to the vk digest
- **D80** — keep the EZKL proof or recompute-and-attest (Option A is the PQ-clean path)
- **D95** — MMR or RFC 6962. Free until the first anchored root
- **D100 residual** — the 16 KUN parameters (composition, q_kun, N resolved by the brief)
- **D83 form** — SLH-DSA: wait for the wheel, new dependency, or LMS (D84)
- **D106** — co-founder's public-service status; legal, before term sheets
- **Supply-chain section** — blocked on founder scope + signer answers
- **Presenter slots** — reranker model · clone path (per-request vs persistent reference_id) · drama-3 · eval thresholds · the 15–20 investor Q&As (dossiers received 2026-11-08)
- **Harmos_Deck repo** — github.com/waliahmad-blip/Harmos_Deck.git, per SESSION-RESUME §1; harmos.ai is this repo's deployed frontend — closes VOICE_PRESENTER §12
- **Corpus decisions** — Modelfile.aegis into RAG (y/n) · CODE_STANDARD.md as a corpus file (y/n, after its audit)
- **Q-DECK triad** — five answers: Q1 veto built or designed · Q3 names on the deck · Q4 conclave wired or designed (one bare-shell pytest run of test_conclave_live.py closes it) · Q5 fail-closed policy when Aegis is unavailable (Q2 largely answered by the canon: sovereigns govern, validators settle — confirm)

## THE WORK QUEUE, IN ORDER

| # | Item | State |
|---|---|---|
| 1 | ~~batch upload~~ | **DONE 2026-11-10 — 31 files, verified** |
| 2 | `harmos-presenter/` build | design complete (`f962a0d`); builds in resumed sessions |
| 2b | QDECK-CONCLAVE triad design | authored — canon: harmos-system-prompt.md (45/32/23, AFFIRM/DISSENT/VETO, unconditional veto); five answers open (Q1–Q5) |
| 3 | P0-03 security.py → P0-05 circuit | C16 lifts when both close (P0-01 closed 2026-11-10) |
| 3b | Operational hygiene: F30 heartbeat · F31 UUID rotation + file-read · F34 TPM group · F26 halo2 version probe · F29 DID real-or-aspirational | recorded findings, unowned |
| 4 | Bazar API: shared rate store (redis ≥5.1.0) | C12 blocker |
| 5 | ASK completion: §23.1 ingestion, S4 tables, `ask-v1` | Lane 2 issues receipts |
| 6 | Frontend debt: D115 ghost screens, D114 copy, D117 claim gate, D116 CI | claim errors prevented |
| 6b | 70/20/10 REMEDIATION (founder order 2026-11-08 — the split is RETIRED): BACKEND-AI — the armed-but-disabled engine: migrations/0002 (:29, :728 — replay-dangerous: disarm via a NEW migration, never edit a shipped one), models/bazar.py (:15, :281), schemas/bazar.py:850, api/v1/agent.py SYSTEM_PROMPT strings (:62, :71). FRONTEND-AI — revenue.ts:9, RevenueSplitRing (137 L — retire the split display; remove or repurpose in session), EconomyFlow.svelte:121 echo, the PHASE-12 chip (both copies), the harmos-system-prompt.txt copy, PROJECT-BLUEPRINT rows, the blueprint README-SETUP twin. Docs — PHASE-0-DECISIONS (+ frontend twin), DROP-1-README:25. Record: PHASE-0 defined the split as realm-owner-70/treasury-20/network-10; the Modelfile as validator-70/Cardinal-20/treasury-10 — never self-consistent. backups/ trees never touched | assigned: BACKEND-AI + FRONTEND-AI, resumed sessions |
| 3c | Disposition consequences (2026-11-09): studio.py:764 image template does COPY requirements.txt - root file deleted; GENESIS template update owed when Stage 8 resumes · fix_backups DELETED 2026-11-09 - founder confirmed no live EZKL pairing or PQC code inside (63 files, 3 secret-shaped gate_check.sh copies; sha/names on record in git history) · pk.key confirmed at harmos-backend/artifacts/pk.key, untouched, live code reads it (ezkl_engine.py:71) - D102 move is P0-05 territory | recorded |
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
| BACKEND-AI | Claude Haiku 5.5 | OpenRouter | on | on |
| FRONTEND-AI | GPT Luna | OpenRouter | on | on |
| DOCS/Advisor | Tencent Hy4 | OpenRouter | on | on |

Presenter routing (VOICE_PRESENTER §5): embed, rerank, chat, intent LOCAL via
the gateway; ASR local faster-whisper; TTS `fish-audio/s2.1-pro` via
OpenRouter, owner's cloned voice, consent-gated.

## RAG STATE

31 files at `/home/harmos/harmos-rag-knowledge/` (verified 2026-11-11): the collab set (CONTRACT,
COMMAND_PROTOCOL, SESSION_START, MODELS, both relays, HANDOFF, MODEL_PROMPTS,
QUALITY_GATE, RESUME_FORMAT, ROADMAP, QDECK-CONCLAVE), THREAT_MODEL, AUDIT,
BACKEND_README, PROOF-SYSTEM, KUN-CONSTRAINT-SYSTEM, PQ-VERIFICATION,
VOICE_PRESENTER, ZK_AND_PQC_ARCHITECTURE, WIRE_FORMAT, CBOM.json,
motionRegistry.ts, THEME_CONTRACT, ASK_CONTRACT, PARAMETERS. Settings applied
and read back: header splitter ON, extensions md/txt/json/ts, base_url clean.
Upload manifest: /home/harmos/harmos-upload-manifest.sha256 - verify against
it after upload. Never into RAG: the ledger (whole-paste only into the DOCS
window), T3 source, `.env`/`pqc.env`/`*.key`, the owner's voice clip
(biometric), the dossiers and QA banks (presenter corpus, `docs/DOSSIERS/`),
the in-flight worker files.
## MEASURED CONSTANTS (for the next AI)

- Suite 1,682 bare-shell; KAT 348,766 B; signatures 4,627 B / pk 2,592 B — absolute
- `cryptography` 50.0.2: **ML-KEM present · SLH-DSA absent** (import-probed)
- manifest: `post_quantum: false` + quarantine note (`052e4b6`); `check_mode: UNSAFE` (D79 open)
- PQ numbers: SHA-256 collision 2^128 / 2^85.3 (BHT) · SHA-384 2^192 / 2^128 · ML-DSA-87 ~2^192 / ~2^128 · BN254, Ed25519 broken by Shor
- KUN-PQ target: FRI + Fiat-Shamir — unconditional in the QROM; SHA-384 inner; twelve tests are the bar
- E-series: 2 of 13 run (E1, E4 exit-4); E14 defined, NOT RUN; quality, not security (D108)
- Highest-value unbuilt: E13 second verifier (D101) — without it, "anyone can verify" is the verified party vouching for itself
- Absent, never cite as existing: `workspace/bin/ws-check`, `tasks/`, `evidence/`, `ABJAD_CHARTER.md`, `SECURITY.md`, `LICENSE`, `CHANGELOG.md`, `emit_vectors.py`