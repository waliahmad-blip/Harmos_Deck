# HANDOFF — the baton

Updated by whoever finishes a stage. A session that ends without updating this
file leaves the next session guessing. This revision: 2026-11-08, the
collab-doc session. Every value below was measured or gated this session
unless a source is named.

---

## NOW · 2026-11-08

| Field | Value |
|---|---|
| Position | Stage 4 hardening · branch `stage1-real-pqc` · HEAD `486b0be` |
| Suite | **1,682 passed, 32 warnings, exit=0** — bare shell, re-run 2026-11-08 |
| Ledger | `HARMOS_MASTER_LEDGER_v1.6.md` · 2,331 lines · D1–D121 · C1–C20 · E1–E14 |
| Contract digest | `6385dc233d6ab75a9c20343f5da2515a256f4aa9f74e1871639d6e52084779cf` |
| Receipts | `ask_receipts` 0 rows · anchors 0 — nothing is anchored, nothing is "permanent" |
| Signatures | ML-DSA-87: 4,627 B / 9,254 hex · pk 2,592 B / 5,184 hex — absolute |

The contract digest MUST equal `sha256sum docs/collab/CONTRACT.md`. Re-measured
2026-11-08: it matches. A mismatch is a boundary change without a CR.

P0 rows — C16 bars every new feature file while any is open:

| Row | File | State |
|---|---|---|
| P0-01 | `src/harmos/lib/merkle.py` | OPEN — schema DDL at :2130 duplicates migration 0007 |
| P0-02 | `src/harmos/api/v1/verify.py` | CLOSED — F39 wired by `50b6dfe` |
| P0-03 | `src/harmos/core/security.py` | OPEN — never measured, no named invariants |
| P0-04 | `src/harmos/lib/epoch.py` | DECISION — D95, before the first anchor |
| P0-05 | circuits + `provers/ezkl_engine.py` | OPEN — `check_mode: UNSAFE`, SRS 4×, pk.key unprovenanced |

## CLOSED THIS SESSION

| Item | Evidence |
|---|---|
| F39 — verify self-tests wired into pytest | suite 1,655 → 1,682 · `50b6dfe`, `f90de1c` · gate re-run: 1,682 passed, exit=0 |
| Four canonical model prompts | `486b0be` · T3-LOCAL's WebUI preset stays EMPTY — a preset replaces the Modelfile SYSTEM |
| RAG knowledge set assembled | 11 complete files at `/home/harmos/harmos-rag-knowledge/` |
| Wheel probes, `cryptography` 50.0.2 | ML-KEM present · **SLH-DSA ABSENT** — D83 §5 needs a new dependency or a wait |
| CI measured | 6 jobs: lint, typecheck, audit, migrations, test, docker — none is verify_all, none frontend (D74, D116) |
| z-index census | 133 declarations, 34 values in `.svelte` · +7 CSS (5 tokenised) — feeds THEME §6.5 |

## NEXT SINGLE ACTION

Collab-doc completion, in order: MODEL_PROMPTS → THEME §6.5 → ASK →
QUALITY_GATE → RESUME (files 2–6). Every input for 2 and 3 is measured;
4–6 are design. After file 6: the approved WebUI RAG settings, then
`P0-01 merkle.py` — C16 bars new feature files until it closes.

## THE WORK QUEUE, IN ORDER

| # | Item | State | Blocks |
|---|---|---|---|
| 1 | HANDOFF — this file | this commit | drift detection for both AIs |
| 2 | `docs/collab/MODEL_PROMPTS.md` — DOCS window + `## OPERATING RULES` | content in hand | every AI session |
| 3 | `THEME_CONTRACT.md` §6.5 — measured z-index table | census done | new screens (D110) |
| 4 | `harmos-backend/docs/ASK_CONTRACT.md` — five mechanisms | founder values marked | ASK launch |
| 5 | `docs/collab/QUALITY_GATE.md` — `ws-check` spec, "not built" stated | design only | C16 enforcement |
| 6 | `docs/collab/RESUME_FORMAT.md` — Layer 3 defer, design sketch kept | decision made | resume UX |
| 7 | `harmos-backend/README.md` — suite line 1,655 → 1,682 | one line | honest surfaces |
| 8 | WebUI RAG settings | approved, next paste | RAG quality |
| 9 | PQ verdict, four parts | ready on "go" | the investor claim |

## BLOCKED ON — founder decisions; no AI takes them

- **D79** — recompile `check_mode: SAFE` (changes the vk digest) or record UNSAFE as accepted scope
- **D80** — keep the EZKL proof, or recompute-and-attest
- **D95** — MMR or RFC 6962. Free today, impossible after the first anchored root
- **D100** — K-hat composition · q_kun once or per component · N = 7 or N = 4
- **D83** — second assumption family: SLH-DSA is absent from the wheel; new dependency (package, reason, size) or wait
- **D106** — CEO service constraint: legal, before term sheets
- Supply-chain ledger section — blocked on two founder answers: scope, and who signs

## WHAT THE NEXT SESSION MUST NOT DO

- `git add -A` — in-flight in the tree: `STATE.yaml`, `BLUEPRINT.v2.md`, `wire_audit.py`, `package.json`, `BootSequence.svelte`, `api.ts`, two `.jpg` deletions, four untracked paths
- claim "zero-knowledge" for the conservation proof (F22, C1)
- claim "post-quantum" for the conservation proof (C2) — BN254, broken by Shor
- claim "most advanced" or any superlative (C14, D109)
- create a new feature file while a P0 row is open (C16)
- build a screen from a token absent from THEME_CONTRACT.md (D110)
- put the ledger into RAG — paste it whole into the DOCS 1.05M window
- route noorix-coder ↔ noorix-challenger as corroboration — same blob, zero independence
- re-raise RETIRED findings: 33-swallows · 6-prints · one-animation-per-screen · byte-wide chi-square

## MODEL ROUTING (measured this session)

| Window | Model | Provider | Tools | RAG |
|---|---|---|---|---|
| T3-LOCAL | aegis:40b | Ollama | OFF | OFF |
| T3-FAST | noorix-social | Ollama | OFF | OFF |
| BACKEND-AI | GLM 5.3 | OpenRouter | on | on |
| FRONTEND-AI | GLM 5.3 Flash | OpenRouter | on | on |
| DOCS | GPT-6 Luna (1.05M ctx) | OpenRouter | on | on |

`aegis:40b` card: `system` present (Modelfile contract), `thinking` ABSENT on
Ollama 0.40.15. If a reasoning block appears in T3-LOCAL, that window moves to
`noorix-coder`.

## RAG STATE

Knowledge set: `/home/harmos/harmos-rag-knowledge/` — 11 complete files:
CONTRACT, COMMAND_PROTOCOL, SESSION_START, MODELS, BACKEND_TO_FRONTEND,
FRONTEND_TO_BACKEND, PROOF-SYSTEM, CBOM.json, THREAT_MODEL, AUDIT,
motionRegistry.ts. Never into RAG: the ledger, T3 source, `.env` / `pqc.env` /
`*.key`, in-flight worker files. Settings approved, not yet applied: markdown
header splitter ON · base_url TAB stripped · allowed-extensions list.

## MEASURED CONSTANTS (for the next AI)

- Ollama 0.40.15 · aegis `num_ctx` 32768 · `OLLAMA_KEEPALIVE` 12h
- `cryptography` 50.0.2 pinned and live: ML-KEM importable, SLH-DSA not
- manifest: `post_quantum: false` (correct) · engine ezkl 23.0.5 · BN254
- circuit: logrows 17 · 38 rows · ±128 units at scale 2^8 · inputs Public · `check_mode: UNSAFE`
- SRS 16,777,476 B = 2^19 G1 points, 4× the need (D81) · vk digest `6756b823…96fd1dc0`
- NIST IR 8547: quantum-vulnerable PKC deprecated after 2030, disallowed after 2035 — transport and session tokens carry a clock
- PQ numbers in force: SHA-256 collision 2^128 classical / 2^85.3 quantum (BHT) · SHA-384 = 2^128 quantum · ML-DSA-87 ~2^192 / ~2^128 · BN254 and Ed25519 broken by Shor
- Absent, never cite as existing: `PARAMETERS.md`, `SECURITY.md`, `LICENSE`, `CHANGELOG.md`, `docs/cosmos/ABJAD_CHARTER.md`, `workspace/bin/ws-check`, `tasks/`, `evidence/`
- E-series: 2 of 13 run — E1 (Ω/E_res REAL; ψ/φ LINEARISED, order 2.00) · E4 INCOMPLETE exit 4. Quality, not security (D108)
- Highest-value unbuilt item: the E13 second verifier (D101) — without it, "anyone can verify" is the verified party vouching for itself