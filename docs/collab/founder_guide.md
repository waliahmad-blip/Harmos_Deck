# FOUNDER GUIDE — the operator's manual (v2, 2026-11-10)

| | |
|---|---|
| Status | CURRENT — replaces v1 wholesale; v1 preserved in git history |
| Rule | this guide never overrides the ledger, HANDOFF, or the prompts — where they disagree, they win |

---

## 0 · The three-line rule that governs everything

Every AI reply, in every window, ends with:
VERIFIED / UNVERIFIED / ERRORS. A reply lacking those three lines is
incomplete — demand them.

---

## 1 · THE FLEET — live-verified 2026-11-10

THE ONE RULE: you never pick a model. You pick a TASK. The task's TYPE
names the model automatically.

| Seat | Primary | Alternates (same preset, dropdown) | Price in/out per 1M |
|---|---|---|---|
| T3-LOCAL | aegis:40b (local) | none — containment law | $0 |
| T3-FAST | noorix-social (local) | none — containment law | $0 |
| BACKEND-AI | Claude Haiku 5.5 | GLM 5.3 + Gemini 4 Carbon (escalations) | $0.10/$0.50 |
| FRONTEND-AI | Gemini 4 Carbon | GPT-6.1 Terra (routine) · GPT-6 Luna (budget) | $2/$10 intro |
| DOCS | Tencent Hy4 | Hy4 is 1M, $0.42/$1.25 · Fable 5.2 (decisive docs) | $0.42/$1.25 |
| KUN bench | Claude Fable 5.2 (proofs) | Gemini 4 Carbon (context) · GPT-6 Astra (theory) · GPT-5.5 (quantum) · Kimi K3.1 (verifier) | $8/$40, rare |
| TTS | fish s2.1-pro | drama-3 · Piper | $15/1M bytes |
| Presenter runtime | noorix-embed · router · judge · faster-whisper | none — committed settings.py | $0 |

C13 FORBIDDEN PAIRS (same lineage, never corroborate): Terra+Astra+Luna
(OpenAI) · GLM+FlashX (Z.ai) · Carbon+Gemini variants (Google).
Cross-family checks: Gemini<->GLM · Claude<->Kimi.

FALLBACKS: Hy4 drifts -> Qwen3.7-Plus ($0.32/$1.28). Carbon
absent from OpenRouter -> Terra takes frontend. Luna = budget keeper.

CLAUDE FABLE NOTE (live-checked): its caps/refusals live in Claude
Code (the consumer product), NOT the API OpenRouter resells. Via
OpenRouter: no caps, pay per token. ONE test at a time (truncation).

## 1a · THE HIERARCHY — seats, the frozen base, the session laws

THE FROZEN BASE (founder order, 2026-11-09) — THE ROOT CONSTRAINT,
ABOVE EVERY SEAT: the 31-file corpus, the ledger, every contract in
docs/collab and docs/DECISIONS, WIRE_FORMAT, THEME_CONTRACT,
PARAMETERS, CODE_STANDARD — LOCKED. No AI edits any of them. A task
that would touch them STOPS and says so. Base changes arrive ONLY
by the founder's dated D-entry or a founder-ordered amendment (the
freeze's own exception path). This binds EVERY seat.

THE SEATS (each owns its lane; the founder is the only executor):

| Seat | Model | Owns | NEVER |
|---|---|---|---|
| PRESENTER | this build's seat model | harmos-presenter/, docs/DOSSIERS/, eval | the frozen base |
| BACKEND-AI | Claude Haiku 5.5 | harmos-backend/* | merkle.py, security.py, verify.py, provers/, circuits/, artifacts/ — the NEVER list (e4a6d2f); it PLANS against the founder's measurements, it never opens T3 source — not even inside a review packet; aegis reviews the actual code, the founder pastes both directions |
| T3-LOCAL | aegis:40b | verdicts only | tasks from packet tails, edits, the collection attached |
| T3-FAST | noorix-social | fast non-crypto local work | crypto paths, the collection |
| FRONTEND-AI | GPT Luna | harmos-frontend-v2/* | the frozen base, T3 source |
| DOCS | Tencent Hy4 | documents, contracts, the ledger paste | the frozen base |
| KUN BENCH | Fable/Carbon/Astra/GPT-5.5/Kimi | KUN milestones only | daily use, same-family pairs (C13) |

No cloud window ever sees T3 source text — not even inside a
review packet. The relay is the only door: GLM plans, aegis
reviews, the founder pastes both directions and runs every
terminal command.

THE SESSION LAWS (every seat, every chat):
- Every reply ends: VERIFIED / UNVERIFIED / ERRORS
- One task per chat; a RESUME block (per RESUME_FORMAT.md) when a
  window fills
- Nothing is "done" without: battery pasted + commit sha + HANDOFF
  updated (C17)
- The founder is the ONLY executor — AIs never touch the machine

---

## 2 · WEBUI — the complete state (all set, nothing left)

| Setting | State |
|---|---|
| RAG: splitter ON · extensions md/txt/json/ts · base_url · embed noorix-embed | set + verified |
| aegis:40b — preset EMPTY (law) · ctx 32768 · caps OFF | live |
| noorix-social — T3-FAST preset + GO-TO · ctx 262144 · caps OFF | live |
| Claude Haiku 5.5 — BACKEND-AI preset + GO-TO | live |
| GPT Luna — FRONTEND-AI preset + GO-TO | live |
| Tencent Hy4 — DOCS preset + GO-TO | live (created + published) |
| memories OFF · task.title OFF · web.search OFF · compaction OFF | live |
| The 31-file collection (harmos-contracts) | uploaded, current, no duplicates |

Parameters rule: WebUI Advanced Params = ctx on the two LOCAL models,
nothing else anywhere. Cloud models: zero params, provider-managed.

---

## 3 · THE SESSION SOP — the complete daily procedure

START (every chat, every time):
1. Open WebUI (http://localhost:3000) -> + new chat
2. Pick the model per the flowchart (§7)
3. Attach the collection: type # -> harmos-contracts
   [cloud models only — skip for aegis and noorix-social]
4. Paste HANDOFF as the first message:
   cat "/data/Omen/AI_Projects/Harmos AI/docs/collab/HANDOFF.md"
5. Say: "What's next?"

DURING:
6. The model reads the work map, takes its task — or hands you a
   GO-TO block if the task belongs to another seat
7. If GO-TO: copy it -> new chat -> pick the named model -> attach ->
   paste the block -> the work continues
8. When the model claims done: demand the three lines, the battery
   output, and the commit sha
9. Accept the HANDOFF update (or demand it)

END:
10. Confirm HANDOFF updated (NEXT SINGLE ACTION moved)
11. Verify commits if a stage closed: git log --oneline -5
12. Close the chat. One task per chat — never carry tasks over.

FOUNDER DECISIONS come to you, never routed — the open list is §12.

---

## 4 · THE GO-TO PROTOCOL — the automation

A task outside a seat's scope is never attempted and never merely
refused: the model emits a GO-TO block and stops. The block carries:
TO (seat + model) · ATTACH · PASTE (a RESUME block: WHERE / WHAT WAS
BEING DONE / STATE ON DISK / NEXT SINGLE ACTION / DO NOT). You copy it,
open the named chat, paste it. That is the loop.

Founder decisions are never GO-TOs. "What's next?" = the model reads
the work map (§10), takes the top OPEN row in its seat, executes it
or GO-TOs it.

---

## 5 · WHEN TO SWITCH — triggers + the table

| Trigger | Example | What you do |
|---|---|---|
| Task type changes mid-session | backend becomes frontend | NEW chat, paste a RESUME/GO-TO |
| Hardness wall | GLM stuck on P0-01 after two honest attempts | SAME chat, dropdown to Carbon (preset travels) |
| KUN milestone | the 12-test design | NEW chat, bench model, paste the KUN doc |

| From | To | How | Carry |
|---|---|---|---|
| Backend -> Frontend | new chat | dropdown | RESUME block |
| Frontend -> Backend | new chat | dropdown | RESUME block |
| Any -> KUN | new chat | dropdown | KUN doc + problem |
| GLM -> Carbon (same task) | SAME chat | dropdown | nothing |
| Any -> T3-LOCAL | new chat | dropdown | the code under audit |
| Window fills | RESUME to a new chat | any | the RESUME as opener |

---

## 6 · DOCUMENTS PER SEAT

| Seat | Always | On demand | NEVER |
|---|---|---|---|
| T3-LOCAL | paste HANDOFF | code under audit in the message | the collection; the whole ledger |
| T3-FAST | paste HANDOFF | code under audit | same |
| BACKEND-AI | HANDOFF + attach collection | WIRE_FORMAT if receipt format; the D-entries needed | T3 source |
| FRONTEND-AI | HANDOFF + attach collection | the CR block when relayed | harmos-presenter/ except the client |
| DOCS | HANDOFF + collection + LEDGER WHOLE | any file being edited, in full | T3 source; secrets; dossiers |
| KUN bench | the KUN doc + the problem | code/proof under review | the whole collection |

THE THREE ATTACHMENT RULES:
1. LOCAL: paste, never attach.
2. CLOUD: attach the collection once per chat; paste the task.
3. THE LEDGER: whole, ONLY in DOCS. Sections elsewhere, pasted.

---

## 7 · THE FLOWCHART

```text
START: I have a task
  |
  +-- Touches signing, keys, circuits?
  |     YES -> aegis:40b. Paste the code. No collection.
  |     NO  |
  +-- Backend code (Python, services, migrations)?
  |     YES -> Claude Haiku 5.5 (fast) or Carbon (hard).
  |     NO  |
  +-- Frontend code (Svelte, routes)?
  |     YES -> Carbon (hard) or Terra (routine).
  |     NO  |
  +-- A document, contract, audit?
  |     YES -> Tencent Hy4. Collection + ledger whole.
  |     NO  |
  +-- KUN equation, proof, constraint?
  |     YES -> the bench: Fable / Carbon / Astra / 5.5.
  |     NO  |
  +-- A quick non-security check?
        YES -> noorix-social.
        NO  -> re-read HANDOFF NEXT SINGLE ACTION.
```
---

## 8 · THE KUN BENCH — invocation rules

| KUN milestone | Model | What it gets |
|---|---|---|
| Daily KUN drafting | GPT-6.1 Terra (dual-purpose) | the KUN doc + the task |
| The 12-test design + the tau-bound | Claude Fable 5.2 (ProofBench 100%) | the KUN doc + the proof draft |
| Full-context review | Gemini 4 Carbon (1M, GraphWalks 96.2%) | everything |
| The soundness argument | GPT-6 Astra (TCSExam 71.9) | constraints + edge cases |
| The quantum-mechanics layer | GPT-5.5 (QuantumAlg 60.4%) | terms + physics |
| Second-lineage verification | Kimi K3.1 Pro (ProofBench 91%) | the proof + the test list |

BENCH COST: ~$50-100 across the build — milestones only.

## 9 · COMPLETION + RESUME

C17: a task is complete when the battery output is pasted, the commit
by explicit path is shown, HANDOFF is updated, a CR block is appended
if a rendered surface changed, and the knowledge copy is refreshed.
An AI that says "done" without the first three is not done.

RESUME when a window fills: ask for the block, open a new chat, paste
it as the opener. One task per chat. The relay carries CR blocks
between backend and frontend — you are the carrier; no AI calls
another.

## 10 · THE WORK MAP — every remaining task (updated 2026-11-10)

### P · PRESENTER TRACK (ADDON orders govern)

| # | Task | Files | State |
|---|---|---|---|
| P-1 | Blueprint re-ingest proof (§4.0) | `docs/BLUEPRINT.v2.md` | OPEN |
| P-2 | Loaders 5-9 (deck, audit, competitors, tech_notes, approved_answers); file 4 load_blueprint in flight; 1-3 committed (ac19601, 090cf2f, 8f02867) | `harmos-presenter/corpus/ingest/` | in flight |
| P-3 | Domain layer: 26 dossiers + 5 loaders | `docs/DOSSIERS/market/`, `canon/` | queued |
| P-4 | store 10 -> embed 11 -> rerank 12 -> refresh 13 -> search 14 (speed governors bind 10-12) | `harmos-presenter/corpus/` | queued |
| P-5 | prompt 15 -> cite 16 -> generate 17 -> guards 18 (economics ban, weight-identity ban, banned claims) | `answer/` | queued |
| P-6 | intent 19 -> asr 20 -> vad 21 -> tts 22 -> session 23 — THE CLIP REQUEST FIRES HERE | `voice/` | queued |
| P-7 | api 24-25 · eval 26-29 · scripts 30-32 · README 33 | `api/`, `eval/` | queued |
| P-8 | harmos model build | `Modelfile.harmos` | blocked on the founder FROM word |
| P-9 | Voice clip 10-30 s -> `voice/owner.wav` | consent-gated, gitignored | fires at P-6 |

### B · BACKEND TRACK

| # | Task | Files | State |
|---|---|---|---|
| B-1 | P0-01: CLOSED (e8af43b DDL + regression test; the 226-line function nonexistent — 2026-11-10 AST sweep). Residue verify_multi_inclusion 82→49 in 1e8a49c. C16 STILL BARS: P0-03 and P0-05 remain open. | `src/harmos/lib/merkle.py` | CLOSED — founder-ordered re-scope 2026-11-10; residue committed 1e8a49c |
| B-1r | verify_multi_inclusion 82→49 (D122 residue; pure extraction, zero behavior change) | `src/harmos/lib/merkle.py` | committed `1e8a49c`; suite 1,682 passed, exit=0, bare shell; post-commit cross-check PASSED (2026-11-11: over-80 none, vmi 49) |
| B-2 | P0-03 security.py invariants | `src/harmos/core/security.py` | OPEN |
| B-3 | P0-05 circuit disposition | `circuits/` | gated on D79/D80/D81 |
| B-4 | 6b remediation: NEW migration disarms 0002; bazar models/schemas; agent.py strings | `migrations/`, `models/bazar.py`, `schemas/bazar.py:850`, `api/v1/agent.py:62,71` | assigned |
| B-5 | Bazar C12 shared rate store (redis >=5.1.0) | `services/` | queued |
| B-6 | ASK 23.1 ingestion + S4 tables + ask-v1 | `services/ask_*.py` | queued |
| B-7 | Hygiene: F30 F31 F34 F26 F29 | `scripts/`, crons | queued |
| B-8 | Stage 5 free window: SHA-512 root (D140, D162; the D85 SHA-384 wording is superseded) · E6 · genesis · first anchor | `lib/epoch.py` | gated |

### F · FRONTEND TRACK

| # | Task | Files | State |
|---|---|---|---|
| F-1 | Phases 11-18 (Auth -> ... -> deliver) | `src/routes/`, `src/components/` | queued — D122 unblocked |
| F-2 | D115: 8 ghost screens — build or remove | build package | queued |
| F-3 | D114: consolidate to copy.ts | `src/lib/` | queued |
| F-4 | D117: claim render gate | frontend `scripts/` | queued |
| F-5 | D116: frontend CI job | `.github/workflows/ci.yml` | queued |
| F-6 | 6b remediation: revenue.ts, RevenueSplitRing, EconomyFlow, PHASE-12 chips, prompt copies | `src/lib/`, `src/components/` | assigned |
| F-7 | H button + presenter client | `src/lib/presenter-client.ts` | gated on P-7 |

## 10a · THE CRYPTO-PATH RELAY — the two-paste loop

When Backend-AI works on a crypto-path file (merkle.py,
security.py, circuits/), the flow is ALWAYS:
1. Backend-AI emits a REVIEW-PACKET (one fenced block)
2. THE FOUNDER copies ONLY the fenced block (cut at its end fence
   — never carry the AI's commentary around it)
3. THE FOUNDER pastes it into the aegis chat (the standing
   T3-LOCAL thread)
4. Aegis returns: SAFE TO PROCEED / ANCHORS DIFFER / CORRECTIONS
5. THE FOUNDER pastes the verdict into the Backend-AI chat +
   "approved"
6. THE FOUNDER runs the terminal commands (grep, sed, the suite) —
   the AIs never touch the machine; the founder is the executor.
   When aegis needs an anchor output, the FOUNDER runs the
   command and pastes the output into the aegis chat.
7. Backend-AI edits → the founder runs the suite (1,682 exit=0)
   → commit → battery → HANDOFF updated → cross-check after commit

TWO windows side-by-side: Backend-AI (left), aegis (right).
Two pastes per crypto task — never five sequential chats.

THE KUN BENCH — invocation procedure (when a milestone fires):
1. Add the bench model to WebUI (Workspace → Models → + → the
   OpenRouter model: anthropic/claude-fable-5.2, etc.)
2. No preset needed — the KUN doc is pasted into the chat as the
   task message
3. Open the chat → paste the KUN-CONSTRAINT-SYSTEM doc + the
   specific problem → work → the bench emits its analysis
4. The bench runs at MILESTONES only — never daily
5. Kimi K3.1 verifies second-lineage (C13 — never same-family
   pairs: Terra+Astra+Luna / GLM+FlashX / Carbon+Gemini variants)

LOCAL WINDOWS (aegis, noorix-social): paste code in the message —
NEVER attach the collection. The containment law.

CLOUD WINDOWS (Haiku, Luna, Hy4): attach the collection once per chat
with the +/# control. Paste the ledger whole ONLY in Hy4 (the DOCS seat).

FOUNDER DECISIONS arrive as 'This needs your decision: [question]'
— from any AI. They are decisions, never GO-TOs. The open list is
§12.

## 11 · THE FOUR FILE STRUCTURES (updated)

THE KNOWLEDGE SET (31, WebUI collection harmos-contracts):
CONTRACT · COMMAND_PROTOCOL · SESSION_START · MODELS · both relays ·
HANDOFF · MODEL_PROMPTS · QUALITY_GATE · RESUME_FORMAT · ROADMAP ·
QDECK-CONCLAVE · VOICE_PRESENTER · README_COLLAB · founder_guide ·
PROOF-SYSTEM · KUN-CONSTRAINT-SYSTEM · PQ-VERIFICATION ·
VALIDATOR-ECONOMICS · BAZAR-AFFILIATE · ZK_AND_PQC_ARCHITECTURE ·
THREAT_MODEL · AUDIT · WIRE_FORMAT · ASK_CONTRACT · BACKEND_README ·
CODE_STANDARD · CBOM.json · motionRegistry.ts · PARAMETERS ·
THEME_CONTRACT. NEVER in RAG: the ledger (whole-paste DOCS), T3 source,
secrets, dossiers + QA banks (presenter corpus at docs/DOSSIERS/).

HARMOS AS IT STANDS: the repo — backend of record (26 routes, 73+
tables, 1,682 passing), frontend (Svelte 5, 4 gates: deck/bazar/ask/
verify), the presenter build in flight:
  harmos-presenter/
    config/settings.py          DONE ac19601
    corpus/chunking.py          DONE 090cf2f
    corpus/ingest/load_ledger.py DONE 8f02867
    corpus/ingest/load_blueprint.py IN FLIGHT (file 4)
    [loaders 5-9, store/embed/rerank/refresh, answer x4, intent,
     voice x4, api x2, eval x4, scripts x3, README — the queue]

BACKEND-AI SCOPE: services/, models/, schemas/, api/ + NEW migrations
only. NEVER: merkle.py, security.py, verify.py (T3), provers/,
circuits/, artifacts/, harmos-presenter/.

FRONTEND-AI SCOPE: components/, lib/, routes/ — THEME_CONTRACT tokens
only, motionRegistry entries, copy.ts. NEVER: harmos-presenter/
except the client module + the H button.

## 12 · FOUNDER DECISIONS — the open list

D79 (SAFE or UNSAFE) · D80 (keep proof or recompute) · D95 RESOLVED (D149, RFC 6962) · D100 residual (16 KUN parameters) · D83 form RESOLVED (D151) · D106 · the
supply-chain two · WIRE_FORMAT 570/571 · F38 · F40/F41 · economics
slots · Q1/Q3/Q4/Q5 · P-8 the FROM word · P-9 the clip · the investor
Q&As · the Container-2 deck changelist (manual, no AI).

## 13 · THE PRESET MAP

| WebUI entry | Paste | Status |
|---|---|---|
| aegis:40b | NOTHING — empty forever (Modelfile.aegis is the prompt) | LIVE |
| noorix-social | T3-FAST block (with GO-TO) | LIVE |
| or.Anthropic: Claude Haiku 5.5 | BACKEND-AI block (with GO-TO) | LIVE |; GLM 5.3 renamed [BACKEND-ESCALATION] |
| GPT Luna Latest | FRONTEND-AI block (with GO-TO) | LIVE |
| or.Tencent: Hy4 | DOCS block (with GO-TO) | LIVE |
| or.DeepSeek | dormant | dormant |
| Gemini 4 Carbon / GPT-6.1 Terra | BACKEND + FRONTEND blocks | TO ADD when invoked |
| KUN bench (Fable, Astra, 5.5, Kimi) | no presets — KUN doc pasted per milestone | TO ADD at milestones |

AFTER ANY CHANGE to MODEL_PROMPTS.md: re-paste the four blocks into
their WebUI presets — the preset, not the file, binds the chat.

## 14 · QUICK REFERENCE

# open any file
code -w "<path>"
# suite gate (bare shell)
cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend" && env -u HARMOS_PQC_PRIVATE_KEY .venv/bin/python -m pytest -q >/tmp/s.txt 2>&1; echo "exit=$?"; tail -2 /tmp/s.txt
# verify the collection
(cd /home/harmos/harmos-rag-knowledge && sha256sum -c /home/harmos/harmos-upload-manifest.sha256 | grep -v ': OK$' || echo "all OK")
# regenerate the manifest
(cd /home/harmos/harmos-rag-knowledge && sha256sum * > /home/harmos/harmos-upload-manifest.sha256)
# WebUI model state
docker exec open-webui python3 -c "
import sqlite3, json
c = sqlite3.connect('/app/backend/data/webui.db')
for name, params in c.execute('select name, params from model order by name').fetchall():
    p = json.loads(params) if params else {}
    print(name, ': system=', len(p.get('system') or ''), ', ctx=', p.get('num_ctx','unset'))
"

## 15 · WHAT THE FLEET NEVER DOES

Never puts T3 source in a cloud window. Never corroborates within a
family (C13). Never runs the KUN bench daily. Never attaches the
collection in a local window. Never pastes the ledger anywhere but
DOCS. Never reveals model identity, economics figures, or founder-only
numbers. Never opens a chat without HANDOFF (or a GO-TO) as the opener.