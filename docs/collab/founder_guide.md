# FOUNDER GUIDE — the operator's manual

| | |
|---|---|
| Status | CURRENT — created 2026-11-09 by the DOCS window from measured session state |
| Reads | no prerequisites; assumes nothing |
| Rule | this guide never overrides the ledger, HANDOFF, or the prompts — where they disagree, they win |

---

## 0 · The three-line rule that governs everything

Every AI reply, in every window, ends with:

```
VERIFIED: <what was actually measured>
UNVERIFIED: <what could not be checked, and why>
ERRORS: <count of the AI's own mistakes>
```

If a reply lacks those three lines, the reply is incomplete. Demand them.

---

## 1 · The five windows and their models

| Window | Model | Provider | Tools | RAG | Context (per-model setting) | When to switch |
|---|---|---|---|---|---|---|
| T3-LOCAL | aegis:40b | Ollama | OFF | OFF (paste files) | **32768** | never — this is the security reviewer |
| T3-FAST | noorix-social | Ollama | OFF | OFF (paste files) | **262144** (or your 256K card's max) | never |
| BACKEND-AI | GLM 5.3 | OpenRouter | on | attach `harmos-corpus` | model default (read: OpenRouter model page) | if a task needs >128K reasoning depth, switch this window's model to **GPT-6 Luna** for that task, then back |
| FRONTEND-AI | GLM 5.3 Flash | OpenRouter | on | attach `harmos-corpus` | model default | if a component needs heavy reasoning (rare), switch to GLM 5.3 (non-Flash) for that task |
| DOCS | GPT-6 Luna (1.05M) | OpenRouter | on | attach `harmos-corpus` | model default (1.05M) | this window gets the **ledger pasted whole** — never RAG; if the paste exceeds the box, re-paste |

**How to set per-model context** (the global `num_ctx` is IGNORED — measured, open-webui#26209):

1. Admin Panel → **Models** → select a model (e.g. `aegis:40b`)
2. **Advanced Params** → **Context Length** → enter the value from the table
3. Save. Per-user/per-chat overrides also exist; per-model is the persistent one.

**Load order** — no pulls needed, everything is already in `ollama list`; load each into its window when you open it:

| # | Load | In window |
|---|---|---|
| 1 | aegis:40b | T3-LOCAL (its SYSTEM lives in Modelfile.aegis — leave the WebUI preset EMPTY) |
| 2 | noorix-social | T3-FAST (preset: paste from MODEL_PROMPTS.md) |
| 3 | GLM 5.3 | BACKEND-AI (preset: paste from MODEL_PROMPTS.md) |
| 4 | GLM 5.3 Flash | FRONTEND-AI (preset: paste) |
| 5 | GPT-6 Luna | DOCS (preset: paste — then the ledger whole into the chat) |

Presenter models (when the build needs them): noorix-embed (RAG), noorix-router (intent), noorix-judge (the brain), faster-whisper (ASR), fish s2.1-pro (TTS, cloud). Never load two of {aegis 22G, judge 23G, social 18G} at once — the card is 48 GB.

---

## 2 · What is already set (measured) and what is left

| Setting | State | Where |
|---|---|---|
| RAG: markdown header splitter ON | **set + read back** | Admin → Settings → Documents |
| RAG: allowed extensions md/txt/json/ts | **set + read back** | same |
| RAG: `rag.ollama.base_url` → `http://172.17.0.1:11435` | **set + read back** — Ollama path IS already set | Admin → Settings → Documents (embedding section) |
| Embedding model: noorix-embed (BGE-M3) | already active — RAG is alive | same |
| Per-model context lengths | **NOT YET SET** — see §1 | Admin → Models → Advanced Params |
| Memories | **OFF recommended — decide** | Admin → Settings (toggle) |
| Task title generation | **OFF recommended — decide** | Admin → Settings |
| Code interpreter / web search in local windows | **OFF, per local chat, every time** | per-chat toggle icons |
| T3-LOCAL preset prompt | **EMPTY — never set** | Workspace → Models → aegis:40b |
| OpenRouter data opt-ins (logging, training) | OFF — keep off | openrouter.ai → Settings → Privacy |
| Context Compaction | OFF — keep off | per-model/chat advanced |
| Voice clip consent slot (`VOICE_CLONE_CONSENT`) | pending — presenter build | harmos-presenter/config/settings.py |

---

## 3 · Every model, every parameter — the full table

**Local (Ollama) — all measured:**

| Model | Size | Params (Modelfile) | Role |
|---|---|---|---|
| aegis:40b | 22 GB | num_ctx 32768 · temperature 0.3 · top_p 0.9 · repeat_penalty 1.1 (from Modelfile.aegis, committed) | T3-LOCAL — the Watcher |
| noorix-social:latest | 18 GB | num_ctx 262144 (set per-model; verify) | T3-FAST |
| noorix-judge | 23 GB | num_ctx per Advanced Params | presenter brain |
| noorix-router | 2.7 GB | default | presenter intent classifier |
| noorix-embed | 1.2 GB | VECTOR_DIM 1024 (BGE-M3) | RAG embedding |
| noorix-guard / guard-8b | 6.6 GB | default | tier-1 scoring (ORACLE) |
| noorix-coder = challenger = challenger-27b | 20 GB | — | **NEVER a corroboration pair** (C13) |
| harmos | **not built** | — | build: `ollama create harmos -f Modelfile.harmos` after choosing the base — **founder slot** |

**Cloud (OpenRouter) — prices per 1M tokens:**

| Model | In/Out | Use in |
|---|---|---|
| GLM 5.3 | $1.40 / $4.40 | BACKEND-AI default |
| GLM 5.3 Flash | $0.15 / $0.50 | FRONTEND-AI default |
| GPT-6 Luna | $0.10 / $0.50 | DOCS default; the 1.05M window for the whole ledger |
| Kimi K3 | $6.00 / $15.00 class | escalation/corroboration — **different lineage than GLM** (C13) |
| Claude Opus 4.5 | premium | large writes only if the cheap tier fails |
| fish-audio/s2.1-pro (TTS) | $15 / 1M UTF-8 bytes ≈ 180k words | presenter voice — OpenRouter audio endpoint |

**Set these ONCE per model, NOT per chat** (per-model settings persist; per-chat only for experiments):

- Context Length (per §1)
- System prompt / preset (per MODEL_PROMPTS.md)
- The two data opt-ins (per OpenRouter account, not WebUI): stay OFF

---

## 4 · Completion protocol — how you know work is done

A task is **COMPLETE** only when ALL of these exist (C17, the standard both AIs enforce):

1. **Battery output pasted** — the 8-check output (wc -l · headings · placeholders · UNVERIFIED-with-reasons · cross-refs resolve · table integrity · no secrets · fences balanced)
2. **Commit by explicit path** — `git add <file> && git commit -m "type(scope): what and why" -- <file>` — never `-A`
3. **HANDOFF.md updated** — the closed item added to CLOSED, NEXT SINGLE ACTION re-aimed
4. **CR block appended** to BACKEND_TO_FRONTEND.md — only when a rendered surface changed
5. **PGR row updated** — the file's grade row in the ledger §31
6. **Knowledge copy refreshed** — `cp <file> /home/harmos/harmos-rag-knowledge/` + manifest regenerated

If an AI claims done without #1–#3, it is not done. If it says "likely" or "probably" instead of UNVERIFIED-with-reason, reject the reply.

**Cross-check is the founder's step (you)**: read the battery output. The grep numbers are the truth; the AI's prose is commentary. Numbers you paste yourself are the only ones fully trustworthy — make the AI show, never tell.

**Relay (backend ↔ frontend sync)**: BACKEND-AI appends a CR block to BACKEND_TO_FRONTEND.md → you carry that file's text into the FRONTEND-AI chat → frontend implements → confirms in FRONTEND_TO_BACKEND.md → you carry back. **You are the relay. No AI calls another.**

---

## 5 · When to resume, when to start fresh

| Situation | Action |
|---|---|
| Chat feels slow, AI forgets early context | **Paste a RESUME block** (format: RESUME_FORMAT.md) — the AI emits it; you carry it to the next chat |
| A chat hits "prompt too long" (cloud) | start fresh + paste RESUME block + re-attach knowledge |
| A local chat degrades (256K window) | same — local models silently keep ~last-half when over, so resume BEFORE you think you need to |
| Task completed and accepted | **update HANDOFF** (or demand the AI do it) before closing — a closed chat without a HANDOFF update loses the session |
| New session starts | open window → paste HANDOFF.md → attach knowledge → (DOCS: paste ledger whole) → work |

Rule of thumb: **one task per chat**. Long multi-task chats drift; short chats + RESUME blocks never do.

---

## 6 · Backend work — divided into stages (yes, divide: 4)

**Stage B1 — circuit decisions (founder)**: D79 (SAFE recompile or record UNSAFE) · D80 (keep proof or recompute-and-attest) · D81 (SRS regenerate) · D95 (MMR or 6962) · D83-form (SLH-DSA dependency or wait). *You decide; the AIs prepare the material.*

**Stage B2 — P0 closes**: P0-01 merkle.py (schema DDL fix, regression test) → P0-03 security.py (measure + invariants) → P0-05 circuit (after B1). Each closes with a failing-then-passing test. **C16 lifts after this stage.**

**Stage B3 — the free window (before first anchor)**: SHA-384 checkpoint root (D85) · E6 clock skew · genesis epoch 0 · first-anchor drill (28.2) · SLH-DSA/ML-KEM wiring. *One-way door — everything after is permanent.*

**Stage B4 — product completion**: ASK §23.1 ingestion + S4 tables + thresholds · Bazar C12 shared rate store → BAZAR-API · WS-stable routes · verify_all in CI · frontend CI job.

Then: first anchor → PQ-VERIFICATION programme runs → the 7/7 ladder claim activates (or honestly doesn't).

**Frontend — 3 stages**: F1 theme/motion debt (D115 ghost screens: build or remove · D114 copy consolidation · D117 claim-render gate) → F2 CI (D116: `npm run check` + copy scan + claim gate in CI) → F3 the H button + presenter client module (after the presenter build's API exists).

---

## 7 · THE FOUR FILE STRUCTURES

### 7.1 **What WE built (the corpus — 29 files, all complete)**

```
/home/harmos/harmos-rag-knowledge/          ← UPLOAD THIS (WebUI Knowledge)
├── CONTRACT.md              ├── SESSION_START.md
├── COMMAND_PROTOCOL.md     ├── BACKEND_TO_FRONTEND.md
├── FRONTEND_TO_BACKEND.md  ├── MODELS.md
├── HANDOFF.md              ├── MODEL_PROMPTS.md
├── QUALITY_GATE.md         ├── RESUME_FORMAT.md
├── ROADMAP.md              ├── QDECK-CONCLAVE.md
├── VOICE_PRESENTER.md      ├── README_COLLAB.md
├── PROOF-SYSTEM.md         ├── KUN-CONSTRAINT-SYSTEM.md
├── PQ-VERIFICATION.md     ├── VALIDATOR-ECONOMICS.md
├── BAZAR-AFFILIATE.md      ├── ZK_AND_PQC_ARCHITECTURE.md
├── PARAMETERS.md           ├── THEME_CONTRACT.md
├── ASK_CONTRACT.md         ├── AUDIT.md
├── WIRE_FORMAT.md         ├── BACKEND_README.md
├── THREAT_MODEL.md         ├── CBOM.json
└── motionRegistry.ts
```
(29 — the sha256 manifest `/home/harmos/harmos-upload-manifest.sha256` verifies each.)

**Plus, NOT in WebUI — pasted or server-side:**
- `HARMOS_MASTER_LEDGER_v1.6.md` — **paste whole into DOCS**
- `docs/DOSSIERS/` — 2 dossiers + 2 QA banks (343 Q&A) — presenter corpus, git-committed
- `Modelfile.aegis` + `harmos-system-prompt.md` — T3 contracts, git-committed

### 7.2 **What HARMOS is (the system as it stands)**

```
/data/Omen/AI_Projects/Harmos AI/
├── HARMOS_MASTER_LEDGER_v1.6.md      ← the single source of record (2,361 lines)
├── README.md · PARAMETERS.md · THEME_CONTRACT.md
├── harmos-backend/                   ← BACKEND OF RECORD
│   ├── src/harmos/
│   │   ├── api/v1/       26 route files (verify.py T3 · ask.py · bazar)
│   │   ├── core/         security.py (T3) · llm.py
│   │   ├── lib/          merkle.py (T3) · epoch.py · planes.py · anchors_ots.py
│   │   ├── services/     27 services (ask 6,176 L · bazar 11 files · conclave)
│   │   ├── models/       73+ tables
│   │   └── provers/      ezkl_engine.py
│   ├── circuits/ · artifacts/        (quarantined proof; pk.key KEPT)
│   ├── migrations/ · scripts/ · tests/ (1,682 passing)
│   └── docs/ (WIRE_FORMAT.md · ASK_CONTRACT.md · AUDIT.md)
├── harmos-frontend-v2/               ← Svelte 5 · Vite 6 · TS 5.7
│   ├── src/components/ · src/routes/ (ask · bazar · Landing)
│   ├── src/lib/ (api.ts · motionRegistry.ts · copy.ts)
│   ├── CODE_STANDARD.md
│   └── App.svelte (boot → 4 gates: deck · bazar · ask · verify)
├── docs/ (collab/ · DECISIONS/ · DOSSIERS/ · ZK_AND_PQC_ARCHITECTURE.md)
├── Modelfile.aegis · Modelfile.harmos · harmos-system-prompt.md
└── harmos-pitch/ (deck · financial model · demo script)
```

### 7.3 **What BACKEND-AI builds** (its scope — and nothing else)

```
harmos-backend/src/harmos/
├── services/ask_*.py      ← Stage B4: ingestion (§23.1) · S4 tables · verdict thresholds
├── services/bazar_*.py    ← Stage B4: C12 shared rate store (redis) → BAZAR-API
├── api/v1/ask.py · bazar.py · agent.py  ← 70/20/10 remediation (6b task)
├── models/ · schemas/     ← new tables ONLY (never edit shipped migrations)
├── migrations/versions/    ← NEW migrations only (0002 disarm via new migration)
├── lib/epoch.py           ← Stage B3: SHA-384 root (D85) — after founder decision
└── tests/                 ← every close needs a regression test
NEVER: merkle.py · verify.py · security.py (T3) · circuits/ · artifacts/ · harmos-presenter/
```

### 7.4 **What FRONTEND-AI builds**

```
harmos-frontend-v2/src/
├── routes/ask/AskHome.svelte · ReceiptPublic.svelte   ← Lane 2 polish (theme-conformant)
├── routes/bazar/            ← marketplace floor (C12-gated for real tenants)
├── components/              ← THEME_CONTRACT tokens ONLY · motionRegistry entries
├── lib/api.ts               ← typed wrappers for new backend routes
├── lib/ (NEW) presenter-client.ts  ← THE ONLY presenter touch: the H button's bridge
└── components/HButton.svelte ← the H orb (opens presenter; links harmos.ai)
ALSO: D115 eight ghost screens (build or remove) · D114 copy consolidation ·
      D117 claim-render gate · D116 the frontend CI job
NEVER: anything else in harmos-presenter/
```

### 7.5 **What the PRESENTER build creates** (new, ours, next)

```
harmos-presenter/           ← NEW top-level (see VOICE_PRESENTER.md §3 for the full tree)
├── config/settings.py      ← file 1: named slots, no defaults, fail-closed
├── corpus/ (ingest/ · store · retrieve)  · answer/ · router/ · voice/ · api/ · eval/
└── voice/owner.wav         ← gitignored biometric — record 60–120 s clean
```

---

## 8 · Stages at a glance

| Stage | What | Who | Gate |
|---|---|---|---|
| Now | upload 29 → resume in WebUI | founder | collection shows 29 |
| P-1 | presenter build (files 1→end) | DOCS + you (config) + local windows | eval passes |
| B1 | circuit decisions | **founder** | D79/D80/D81/D95/D83 recorded |
| B2 | P0 closes | BACKEND-AI | C16 lifts |
| B3 | free window → first anchor | BACKEND-AI + founder | the one-way door closes |
| B4 | ASK + Bazar completion | BACKEND-AI | receipts issue |
| F1–F3 | frontend debt → CI → H button | FRONTEND-AI | `npm run check` green + gate exists |

---

## 9 · The founder's standing decisions (open — none block the build)

CODE_STANDARD.md as corpus file 31 (y/n) · Modelfile.aegis + system prompt into RAG (y/n) · harmos base model (y/n + which) · F38 contract-or-defect · the line-floor D-entry — FOUR floors to reconcile: D23's retired 1000, Part 2's >=2000, the closing law's 2000, CODE_STANDARD 1.2's >=500 · the execution-log's F40/F41 (findings beyond the ledger's F1-F39 register; F41 recorded CLOSED there — reconcile or register) · WIRE_FORMAT 570/571 · pool share/weights/cadence · affiliate percentages · settings trio (memories/title/interpreter) · Q1/Q3/Q4/Q5 · supply-chain two · D106 · investor Q&As · voice clip.

---

## 10 · Quick reference — commands you will use weekly

```bash
# open any file
code -w "/data/Omen/AI_Projects/Harmos AI/docs/collab/HANDOFF.md"
# suite gate (bare shell)
cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend" && env -u HARMOS_PQC_PRIVATE_KEY .venv/bin/python -m pytest -q >/tmp/s.txt 2>&1; echo "exit=$?"; tail -2 /tmp/s.txt
# verify the 29 before/after any upload
(cd /home/harmos/harmos-rag-knowledge && sha256sum -c /home/harmos/harmos-upload-manifest.sha256 | grep -v ': OK$' || echo "all OK")
# manifest regenerate
(cd /home/harmos/harmos-rag-knowledge && sha256sum * > /home/harmos/harmos-upload-manifest.sha256)
```