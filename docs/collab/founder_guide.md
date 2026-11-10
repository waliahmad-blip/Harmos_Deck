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
---

## 12 · THE FLEET — live-verified 2026-11-10

THE ONE RULE: you never pick a model. You pick a TASK. The task's TYPE
names the model automatically.

| Seat | Primary | Alternates (same preset, dropdown) | Price in/out per 1M |
|---|---|---|---|
| T3-LOCAL | aegis:40b (local) | none — containment law | $0 |
| T3-FAST | noorix-social (local) | none — containment law | $0 |
| BACKEND-AI | GLM 5.3 | Gemini 4 Carbon (P0 closes) · GPT-6.1 Terra (agentic) | $1.40/$4.40 |
| FRONTEND-AI | Gemini 4 Carbon | GPT-6.1 Terra (routine) · GPT-6 Luna (budget) | $2/$10 intro |
| DOCS | Muse Ember | Tencent Hy4 (fallback) · Claude Fable 5.2 batch (decisive docs) | $0.10/$0.50 |
| KUN bench | Claude Fable 5.2 (proofs) | Gemini 4 Carbon (context) · GPT-6 Astra (theory) · GPT-5.5 (quantum) · Kimi K3.1 (verifier) | $8/$40, rare |
| TTS | fish s2.1-pro | drama-3 · Piper | $15/1M bytes |
| Presenter runtime | noorix-embed · router · judge · faster-whisper | none | $0 |

C13 FORBIDDEN PAIRS (same lineage, never corroborate):
Terra+Astra+Luna (OpenAI) · GLM+FlashX (Z.ai) · Carbon+Gemini (Google).
Cross-family checks: Gemini<->GLM · Claude<->Kimi.

FALLBACKS: Muse Ember drifts -> Qwen3.7-Plus ($0.32/$1.28). Carbon
absent from your OpenRouter list -> Terra takes frontend primary.
Luna ($0.10/$0.50) is the routine-phase budget keeper.

NOTE ON CLAUDE FABLE (live-checked 2026-11-10): its documented
restrictions (message caps, agentic refusals, windows) live in Claude
Code / the consumer subscription — NOT in the raw API OpenRouter
resells. Via OpenRouter: no caps, pay per token. One persistent risk:
long-output truncation — mitigate by ONE test at a time (the 12-test
structure already does this). Kimi K3.1 remains the second-lineage
verifier (C13).

## 13 · WHEN TO SWITCH — the three triggers

| Trigger | Example | What you do |
|---|---|---|
| Task type changes mid-session | backend becomes frontend | NEW chat, paste a RESUME/GO-TO block |
| Hardness wall | GLM stuck on P0-01 after two attempts | SAME chat, dropdown to Carbon (preset travels) |
| KUN milestone | the 12-test design | NEW chat, bench model, paste the KUN doc + problem |

## 14 · WHAT DOCUMENTS PER SEAT

| Seat | Always | On demand | NEVER |
|---|---|---|---|
| T3-LOCAL | paste HANDOFF | code under audit in the message | the collection; the whole ledger |
| T3-FAST | paste HANDOFF | code under audit | same |
| BACKEND-AI | HANDOFF + attach collection | WIRE_FORMAT if receipt format; the D-entries needed | T3 source |
| FRONTEND-AI | HANDOFF + attach collection | the CR block when relayed | harmos-presenter/ except the client |
| DOCS | HANDOFF + collection + LEDGER WHOLE | any file being edited | T3 source; secrets; dossiers |
| KUN bench | the KUN doc + the problem | code/proof under review | the whole collection |

THE THREE ATTACHMENT RULES:
1. LOCAL: paste, never attach.
2. CLOUD: attach the collection once per chat; paste the task.
3. THE LEDGER: whole, ONLY in DOCS. Sections elsewhere, pasted.

## 15 · THE FLOWCHART

```text
START: I have a task
  |
  +-- Touches signing, keys, circuits?
  |     YES -> aegis:40b. Paste the code. No collection.
  |     NO  |
  +-- Backend code (Python, services, migrations)?
  |     YES -> GLM 5.3 (fast) or Carbon (hard).
  |     NO  |
  +-- Frontend code (Svelte, routes)?
  |     YES -> Carbon (hard) or Terra (routine).
  |     NO  |
  +-- A document, contract, audit?
  |     YES -> Muse Ember. Collection + ledger whole.
  |     NO  |
  +-- KUN equation, proof, constraint?
  |     YES -> the bench: Fable / Carbon / Astra / 5.5.
  |     NO  |
  +-- A quick non-security check?
        YES -> noorix-social.
        NO  -> re-read HANDOFF NEXT SINGLE ACTION.
16 · THE SWITCHING TABLE
From	To	How	Carry
Backend -> Frontend	new chat	dropdown	RESUME block
Frontend -> Backend	new chat	dropdown	RESUME block
Any -> KUN	new chat	dropdown	KUN doc + problem
GLM -> Carbon (same task)	SAME chat	dropdown	nothing
Any -> T3-LOCAL	new chat	dropdown	the code under audit
Any window fills	RESUME to a new chat	any model	the RESUME as opener
17 · THE KUN BENCH — invocation rules
KUN milestone	Model	What it gets
Daily KUN drafting	GPT-6.1 Terra (dual-purpose)	the KUN doc + the task
The 12-test design + the tau-bound	Claude Fable 5.2 (ProofBench 100%)	the KUN-CONSTRAINT-SYSTEM doc + the proof draft
Full-context review (brief + ledger + code)	Gemini 4 Carbon (1M, GraphWalks 96.2%)	everything
The soundness argument	GPT-6 Astra (TCSExam 71.9)	constraints + edge cases
The quantum-mechanics layer	GPT-5.5 (QuantumAlg 60.4%)	terms + physics
Second-lineage verification	Kimi K3.1 Pro (ProofBench 91%)	the proof + the test list
BENCH COST: ~$50-100 across the build — milestones only. ONE test at a
time (the Fable truncation mitigation).

18 · WHAT THE FLEET NEVER DOES
Never puts T3 source in a cloud window
Never corroborates within a family (C13)
Never runs the KUN bench daily
Never attaches the collection in a local window
Never pastes the ledger anywhere but DOCS
Never reveals model identity, economics figures, or founder-only numbers
Never opens a chat without HANDOFF (or a GO-TO) as the opener
19 · THE PRESET MAP
WebUI model entry	Paste	Status
aegis:40b	NOTHING — empty forever	live, 0
noorix-social	the T3-FAST block	live
or.Z.ai: GLM 5.3	the BACKEND-AI block	live
GPT Luna Latest	the FRONTEND-AI block	live
or.DeepSeek	dormant	dormant
Muse Ember	the DOCS block	TO PASTE
Gemini 4 Carbon (when listed)	BACKEND + FRONTEND blocks (two entries)	TO ADD
GPT-6.1 Terra	BACKEND + FRONTEND blocks	TO ADD
KUN bench entries	no presets — invoked with the KUN doc	TO ADD
AFTER ANY CHANGE to MODEL_PROMPTS.md, RE-PASTE the four blocks into
their WebUI presets — the preset, not the file, binds the chat.

20 · THE SESSION RITUAL
Open window -> pick the model per the flowchart -> paste HANDOFF (or a
GO-TO) -> attach the collection (cloud only) -> paste the ledger whole
(DOCS only) -> give the work order -> demand the three-line ending ->
accept no "done" without the battery, the commit sha, and the HANDOFF
update. One task per chat. RESUME when a window fills.

---

## 16 · THE SWITCHING TABLE

| From | To | How | Carry |
|---|---|---|---|
| Backend -> Frontend | new chat | dropdown | RESUME block |
| Frontend -> Backend | new chat | dropdown | RESUME block |
| Any -> KUN | new chat | dropdown | KUN doc + problem |
| GLM -> Carbon (same task) | SAME chat | dropdown (preset travels) | nothing |
| Any -> T3-LOCAL | new chat | dropdown | the code under audit |
| Any window fills | RESUME to a new chat | any model | the RESUME as opener |

## 17 · THE KUN BENCH — invocation rules

| KUN milestone | Model | What it gets |
|---|---|---|
| Daily KUN drafting (LaTeX, terms, dossier) | GPT-6.1 Terra (dual-purpose) | the KUN doc + the task |
| The 12-test design + the tau-bound derivation | Claude Fable 5.2 (ProofBench 100%) | the KUN-CONSTRAINT-SYSTEM doc + the proof draft |
| Full-context review (brief + ledger + code in one window) | Gemini 4 Carbon (1M, GraphWalks 96.2%) | everything |
| The soundness argument (is the constraint system airtight?) | GPT-6 Astra (TCSExam 71.9) | constraints + edge cases |
| The quantum-mechanics layer | GPT-5.5 (QuantumAlg 60.4%) | terms + physics |
| Second-lineage verification | Kimi K3.1 Pro (ProofBench 91%) | the proof + the test list |

BENCH COST: ~$50-100 across the build — milestones only. ONE test at a
time (the Fable truncation mitigation).

## 18 · WHAT THE FLEET NEVER DOES

- Never puts T3 source in a cloud window
- Never corroborates within a family (C13)
- Never runs the KUN bench daily
- Never attaches the collection in a local window
- Never pastes the ledger anywhere but DOCS
- Never reveals model identity, economics figures, or founder-only numbers
- Never opens a chat without HANDOFF (or a GO-TO) as the opener

## 19 · THE PRESET MAP

| WebUI model entry | Paste | Status |
|---|---|---|
| aegis:40b | NOTHING — empty forever (Modelfile.aegis is the prompt) | live, 0 |
| noorix-social | the T3-FAST block | live |
| or.Z.ai: GLM 5.3 | the BACKEND-AI block | live |
| GPT Luna Latest | the FRONTEND-AI block | live |
| or.DeepSeek | dormant (Muse Ember takes DOCS) | dormant |
| Muse Ember entry | the DOCS block | TO PASTE |
| Gemini 4 Carbon (when listed) | BACKEND + FRONTEND blocks (two entries) | TO ADD |
| GPT-6.1 Terra | BACKEND + FRONTEND blocks (per-task alternate) | TO ADD |
| KUN bench entries (Fable, Astra, 5.5, Kimi) | no presets — invoked with the KUN doc | TO ADD |

AFTER ANY CHANGE to MODEL_PROMPTS.md, RE-PASTE the four blocks into
their WebUI presets — the preset, not the file, binds the chat.

## 20 · THE SESSION RITUAL

Open window -> pick the model per the flowchart -> paste HANDOFF (or a
GO-TO) -> attach the collection (cloud only) -> paste the ledger whole
(DOCS only) -> give the work order -> demand the three-line ending ->
accept no "done" without the battery, the commit sha, and the HANDOFF
update. One task per chat. RESUME when a window fills.

---

## 21 · THE WORK MAP — every remaining task, its seat, its model

HANDOFF's queue governs ORDER; this map adds the seat, model and files
per task. When a task closes: HANDOFF updates (the ritual) and the row
flips. "What's next?" = take the top OPEN row in YOUR seat; if it is
not yours, emit a GO-TO.

### P · PRESENTER TRACK — the dedicated build session (ADDON orders govern)

| # | Task | Files | Seat → Model | State |
|---|---|---|---|---|
| P-1 | Blueprint re-ingest proof (§4.0 four gates) | `docs/BLUEPRINT.v2.md` | build session | OPEN |
| P-2 | Loaders 5-9: deck, audit, competitors, tech_notes, approved_answers | `harmos-presenter/corpus/ingest/` | build session | in flight |
| P-3 | Domain layer: 26 dossiers + 5 loaders (ADDON Pt 2, live-data dated) | `docs/DOSSIERS/market/`, `canon/` | build session | queued |
| P-4 | Core: store 10 → embed 11 → rerank 12 → refresh 13 → search 14 (speed governors bind 10-12) | `harmos-presenter/corpus/` | build session | queued |
| P-5 | Answer: prompt 15 → cite 16 → generate 17 → guards 18 (economics ban, weight-identity ban, banned claims) | `answer/` | build session | queued |
| P-6 | Voice: intent 19 → asr 20 → vad 21 → tts 22 → session 23 — the CLIP REQUEST fires here | `voice/` | build session → founder | queued |
| P-7 | API 24-25 · eval 26-29 (+ Part-2 eval additions) · scripts 30-32 · README 33 | `api/`, `eval/` | build session | queued |
| P-8 | harmos model build | `Modelfile.harmos` | FOUNDER (the FROM word) → build session | blocked |
| P-9 | Voice clip 10-30 s → `voice/owner.wav` | consent-gated, gitignored | FOUNDER | fires at P-6 |

### B · BACKEND TRACK

| # | Task | Files | Seat → Model | State |
|---|---|---|---|---|
| B-1 | P0-01 merkle.py — schema DDL :2130 | `src/harmos/lib/merkle.py` | T3-LOCAL review → BACKEND-AI (GLM; Carbon if stuck) | **OPEN — the C16 unlocker, first** |
| B-2 | P0-03 security.py — measure + name invariants | `src/harmos/core/security.py` | same | OPEN |
| B-3 | P0-05 circuit disposition | `circuits/`, `provers/` | FOUNDER (D79/D80/D81) → BACKEND-AI | gated |
| B-4 | 6b remediation: disarm migration 0002 via a NEW migration; bazar models/schemas; agent.py strings | `migrations/`, `models/bazar.py`, `schemas/bazar.py:850`, `api/v1/agent.py:62,71` | BACKEND-AI (GLM) | assigned |
| B-5 | Bazar C12 shared rate store | `services/` (redis ≥5.1.0) | BACKEND-AI | queued |
| B-6 | ASK §23.1 ingestion + S4 tables + `ask-v1` thresholds | `services/ask_*.py`, ASK_CONTRACT §11-16 | BACKEND-AI | queued |
| B-7 | Hygiene: F30 heartbeat · F31 UUID rotation+file-read · F34 TPM · F26 halo2 probe · F29 DID | `scripts/`, crons | BACKEND-AI | queued |
| B-8 | Stage 5 free window: SHA-384 root (D85) · E6 · genesis · first anchor | `lib/epoch.py` | FOUNDER decisions → BACKEND-AI | gated |

### F · FRONTEND TRACK

| # | Task | Files | Seat → Model | State |
|---|---|---|---|---|
| F-1 | Phases 11-18 (Auth → Studio → Explorer → WS → A+ → sweep → verify → deliver) | `src/routes/`, `src/components/` | FRONTEND-AI (Carbon hard; Terra routine; Luna budget) | queued — D122 unblocked |
| F-2 | D115: the 8 ghost screens — build or remove | build package, `routes/` | FRONTEND-AI | queued |
| F-3 | D114: consolidate to copy.ts | `src/lib/copy.ts`, `glossary.ts`, `verifyCopy.ts` | FRONTEND-AI | queued |
| F-4 | D117: the claim render gate | frontend `scripts/` | FRONTEND-AI | queued |
| F-5 | D116: the frontend CI job | `.github/workflows/ci.yml` | FRONTEND-AI | queued |
| F-6 | 6b remediation: revenue.ts, RevenueSplitRing, EconomyFlow echo, PHASE-12 chips, prompt copies, blueprint rows | `src/lib/`, `src/components/` | FRONTEND-AI | assigned |
| F-7 | H button + presenter client — LAST, after P-7 | `src/lib/presenter-client.ts`, `components/HButton.svelte` | FRONTEND-AI | gated on P-7 |

### FDR · FOUNDER TRACK — decisions, never GO-TOs

D79 · D80 · D95 · D100 residual · D83 form · D106 · the supply-chain two ·
WIRE_FORMAT 570/571 · F38 contract-or-defect · F40/F41 registration ·
economics slots · Q1/Q3/Q4/Q5 · P-8 the FROM word · P-9 the clip ·
the investor Q&As · the Container-2 deck changelist (manual, no AI).

---

## 22 · THE AUTOMATION — your daily loop, end to end

```text
YOU: Open any chat. Paste HANDOFF (or a GO-TO you were handed).
     Say: "What's next?"
      |
MODEL: reads the WORK MAP via the collection
      |
  +--- the task is in my seat → execute → battery → commit →
  |    update HANDOFF → done
  |
  +--- the task is NOT mine → emits the GO-TO block
       (TO: seat + model, ATTACH, PASTE: the RESUME block)
       → hands it to you
      |
YOU: open the named chat → paste the GO-TO block → the work continues
     → repeat. That is the whole job.

---

## 23 · QUICK REFERENCE — every command you will use

# open any file
code -w "<path>"
# suite gate (bare shell)
cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend" && env -u HARMOS_PQC_PRIVATE_KEY .venv/bin/python -m pytest -q >/tmp/s.txt 2>&1; echo "exit=$?"; tail -2 /tmp/s.txt
# verify the collection before/after any upload
(cd /home/harmos/harmos-rag-knowledge && sha256sum -c /home/harmos/harmos-upload-manifest.sha256 | grep -v ': OK$' || echo "all OK")
# regenerate the manifest
(cd /home/harmos/harmos-rag-knowledge && sha256sum * > /home/harmos/harmos-upload-manifest.sha256)
# the WebUI model state (presets, ctx, caps)
docker exec open-webui python3 -c "
import sqlite3, json
c = sqlite3.connect('/app/backend/data/webui.db')
for name, params in c.execute('select name, params from model order by name').fetchall():
    p = json.loads(params) if params else {}
    print(name, ': system=', len(p.get('system') or ''), ', num_ctx=', p.get('num_ctx', 'unset'))
"