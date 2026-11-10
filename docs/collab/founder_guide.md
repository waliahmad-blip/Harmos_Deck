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
| BACKEND-AI | GLM 5.3 | Gemini 4 Carbon (P0 closes) · GPT-6.1 Terra (agentic) | $1.40/$4.40 |
| FRONTEND-AI | Gemini 4 Carbon | GPT-6.1 Terra (routine) · GPT-6 Luna (budget) | $2/$10 intro |
| DOCS | Muse Ember | Tencent Hy4 (fallback) · Claude Fable 5.2 batch (decisive docs) | $0.10/$0.50 |
| KUN bench | Claude Fable 5.2 (proofs) | Gemini 4 Carbon (context) · GPT-6 Astra (theory) · GPT-5.5 (quantum) · Kimi K3.1 (verifier) | $8/$40, rare |
| TTS | fish s2.1-pro | drama-3 · Piper | $15/1M bytes |
| Presenter runtime | noorix-embed · router · judge · faster-whisper | none — committed settings.py | $0 |

C13 FORBIDDEN PAIRS (same lineage, never corroborate): Terra+Astra+Luna
(OpenAI) · GLM+FlashX (Z.ai) · Carbon+Gemini variants (Google).
Cross-family checks: Gemini<->GLM · Claude<->Kimi.

FALLBACKS: Muse Ember drifts -> Qwen3.7-Plus ($0.32/$1.28). Carbon
absent from OpenRouter -> Terra takes frontend. Luna = budget keeper.

CLAUDE FABLE NOTE (live-checked): its caps/refusals live in Claude
Code (the consumer product), NOT the API OpenRouter resells. Via
OpenRouter: no caps, pay per token. ONE test at a time (truncation).

---

## 2 · WEBUI — the complete state (all set, nothing left)

| Setting | State |
|---|---|
| RAG: splitter ON · extensions md/txt/json/ts · base_url · embed noorix-embed | set + verified |
| aegis:40b — preset EMPTY (law) · ctx 32768 · caps OFF | live |
| noorix-social — T3-FAST preset + GO-TO · ctx 262144 · caps OFF | live |
| GLM 5.3 — BACKEND-AI preset + GO-TO | live |
| GPT Luna — FRONTEND-AI preset + GO-TO | live |
| Muse Ember — DOCS preset + GO-TO | live (created + published) |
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
```
