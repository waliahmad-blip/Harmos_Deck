# VOICE PRESENTER & KNOWLEDGE SERVICE — design document for harmos-presenter/

| | |
|---|---|
| Status | IN BUILD — design complete (this document), implementation not started. Build begins after the RAG batch upload, in the resumed sessions |
| Authority | the founder's presenter brief + Addendum 3 (dual-modality intake), adopted verbatim 2026-11-08; server facts stated by the founder |
| Ledger | §23 (ASK), §24 (Bazar), D87 (SCITT), D120 (PQ-100), C9 (witness/replica), C11, C13, C18 |
| Rule | a NEW top-level directory `harmos-presenter/`. harmos-backend/ and harmos-frontend-v2/ are not modified except a client module |

---

## 1 · What this service is

The founder presents HARMOS. The service presents WITH him and, where he
permits, FOR him: a voice-and-text assistant with the entire project's
knowledge, running on the founder's own always-on server, answering audiences
by voice and text, keeping the crowd to one voice at a time, never exposing
local model weights, and linking the public to harmos.ai.

It is a FIFTH SURFACE above the four gates — not a gate itself:

| Surface | Route | What it is |
|---|---|---|
| Gate 1 · DECK | observer → unlocked deck | the control room |
| Gate 2 · BAZAR | `/bazar` — a floor, not a page | the verified marketplace |
| Gate 3 · ASK — Lane 2 | `/ask` | trust decisions, verdicts, receipts |
| Gate 4 · VERIFY — Lane 1 | `/verify/:id` | the world verifies receipts anchored on Bitcoin |
| The H button | above all four | this presenter — the voice of the whole |

The four gates are measured on-disk (`App.svelte`, `Landing.svelte:173`); the
H button is added to the shell when this service has an API to call.

## 2 · Server facts, as stated by the founder

| Item | Value |
|---|---|
| Hardware | dual RTX 3090 (48 GB VRAM) · dual 2 TB disks |
| Availability | always on, 24/7 |
| Location | the founder's own server — a REPLICA-grade machine, never a witness (C9); it hosts the presenter, not the log |
| Software context | Ollama 0.40.15 (measured) · noorix gateway with an OpenAI-compatible base (deployed at projects level, measured) · qdrant_data present (candidate dense store) |

## 3 · The service tree (the founder's structure, binding)

```text
harmos-presenter/
  config/settings.py          # named slots, NO defaults, fail-closed on unset
  corpus/ingest/              # one loader per source type
    load_ledger.py  load_blueprint.py  load_deck.py  load_audit.py
    load_competitors.py  load_tech_notes.py  load_approved_answers.py
  corpus/chunking.py          # slide-aware and section-aware chunkers
  corpus/embed.py             # embed + upsert with metadata
  corpus/store.py             # hybrid index: dense vector + BM25
  corpus/rerank.py            # cross-encoder rerank, top-k -> top-n
  corpus/refresh.py           # re-ingest CLI, stamps each chunk with date+source
  retrieve/search.py          # hybrid query -> reranked passages + citation ids
  answer/prompt.py            # grounded prompt; citation REQUIRED
  answer/generate.py          # calls the gateway, never Ollama directly
  answer/cite.py              # resolves slide/section ids to display strings
  answer/guards.py            # banned-claims filter; valuation/legal handoff
  router/intent.py            # deck | logistics | verify-receipt |
                              #   money-legal | off-corpus
  voice/asr.py                # faster-whisper streaming, English
  voice/vad.py                # endpointing: silence + semantic completeness
  voice/tts.py                # FishSpeech clone (owner's voice) via Fish Audio
                              #   DIRECT (D157, 2026-11-15; was OpenRouter);
                              #   Piper / Indic Parler-TTS local fallbacks
  voice/session.py            # presenting|listening|thinking|answering|resuming;
                              #   barge-in; queue
  api/app.py                  # single HTTP surface the frontend client calls
  api/schema.py               # request/response models, versioned
  eval/golden_set.jsonl       # 40 Q -> expected citation
  eval/off_corpus.jsonl       # 10 Q that MUST refuse
  eval/banned.jsonl           # 10 Q that MUST be filtered or handed off
  eval/run_eval.py            # grounding, citation accuracy, refusal, p50/p95
  scripts/ingest_all.sh  scripts/eval.sh  scripts/verify_local.sh
  README.md
```

## 4 · Gateway link (binding)

- LOCAL generation and embedding (chat, intent, embedding, rerank) go
  through the noorix gateway at its configured OpenAI-compatible base. TTS
  goes to Fish Audio DIRECT (D157, 2026-11-15). Any future cloud-only role
  goes through OpenRouter. Base URLs and
  model names are named slots in `config/settings.py` with NO defaults; if
  unset, the service refuses to start and prints which slot is missing.
- NEVER call Ollama's port directly from application code; never hardcode a
  host; never add a cloud fallback for a local role. One client module per
  route owns its connection.
- The service binds to loopback only. Weights never leave the machine; the
  audience hears the answers, never the model.

## 5 · Fleet routing — local via the gateway, the rest via OpenRouter

The founder's routing order (2026-11-08): embedding, reranker, chat/reasoning
and intent stay LOCAL; the rest goes through OpenRouter.
**Exception since D157 (founder ruling, 2026-11-15):** TTS goes to Fish Audio
DIRECT, not OpenRouter. The only OpenRouter row left is the drama-3 fallback,
off-route and flagged for founder decision.

| Role | Model | Route | State |
|---|---|---|---|
| 1 · embedding | `noorix-embed` (BGE-M3, measured) | LOCAL via gateway | present |
| 2 · reranker | bge-reranker class — **UNVERIFIED — founder decision: exact model** | LOCAL via gateway | absent, to pull |
| 3 · chat/reasoning (the brain) | `noorix-judge` (23 GB, measured) — never coder/challenger (same blob, banned as self-review) | LOCAL via gateway | present |
| 5 · intent classifier | `noorix-router` (2.7 GB, measured) | LOCAL via gateway | present |
| 4 · ASR | faster-whisper, streaming, multilingual — audience audio never leaves the machine | LOCAL | absent, to install |
| 6 · TTS | `s2.1-pro` speaking the founder's cloned voice by persistent `reference_id` (§5A) | **Fish Audio DIRECT** (D157, 2026-11-15) — `POST {TTS_BASE_URL}/v1/tts`, text-only requests | key slot |
| TTS fallback | `drama-3` — stronger emotion, $50/M ($10/M launch until 2026-11-30) — **OFF-ROUTE since D157**: the primary no longer goes through OpenRouter, so this would be the presenter's only OpenRouter TTS call. Launch pricing expires 2026-11-30. **FLAGGED — founder decision, not decided** | OpenRouter | optional |

VRAM note: Drama 3 self-host needs ≥48 GB — the whole dual-3090, leaving none
for judge/router/embed. A cloud TTS path is therefore the only routing that
co-runs the local fleet. Since D157 that path is Fish Audio direct. Self-hosting Fish weights commercially also
requires their Enterprise licence — the API path is the commercially clean one.

Re-ingest the corpus AFTER roles 1–2 and BEFORE role 3 answers anything.

## 5A · The owner's voice — FishSpeech clone, strictly gated

The founder presents in his own cloned voice. Design, binding:

1. **RECORD** — the founder records 60–120 s of clean, single-speaker audio
   (10–30 s is the minimum; a minute or two improves fidelity — Fish Audio's
   own guidance). Formats: wav/mp3/m4a/opus. A transcript is recorded with it.
2. **STORE** — `harmos-presenter/voice/owner.wav` on the presenter server
   ONLY: gitignored by a dedicated rule, never committed, never in RAG. The
   voice is biometric material — the `*.key` protection class. The repo
   carries `voice/README` describing the slot, never the clip.
3. **CONSENT GATE** — `VOICE_CLONE_CONSENT` is a named config slot with NO
   default; the TTS path refuses to start without it, and the consent text
   names exactly where the clip goes. Since D157 that is Fish Audio direct.
   Fail-closed.
   **OPEN (2026-11-15):** checked without printing the value, the current
   consent text names neither "Fish Audio direct" nor OpenRouter. The founder
   updates the slot. The AI does not touch env slots.
4. **SYNTHESISE** — RESOLVED by D157 (founder ruling, 2026-11-15): **Fish
   Audio DIRECT.** The clip was uploaded ONCE to a persistent `reference_id`.
   Every request after that is text-only: `POST {TTS_BASE_URL}/v1/tts` with
   `{"text", "reference_id", "format": "mp3"}`. The `TTS_BASE_URL` slot was
   checked on 2026-11-15 and matches `https://api.fish.audio`.
   The OpenRouter `POST /api/v1/audio/speech` stateless path, where the clip
   travelled with every request as `input_references`, is no longer the route.
   **Custody change, flagged:** with a persistent `reference_id` the voice
   model is held by Fish Audio, not only on the presenter server. Rule 2's
   "on the presenter server ONLY" no longer describes where the voice lives.
5. **DISCLOSE** — every session opens with the line: the presenter speaks in
   the founder's cloned voice, with his consent. Disclosure is part of the
   design, not an option.
6. **NO THIRD-PARTY CLONING** — this module clones the owner's voice only.
   Any other voice request is refused by the guard. Changing this requires a
   new dated D-entry.
7. **COST** — s2.1-pro $15/1M UTF-8 bytes ≈ 180k English words ≈ 12 h of
   speech; drama-3 $50/M (launch $10/M until 2026-11-30; drama-3 is OpenRouter
   and off-route since D157, flagged for founder decision). `s2.1-pro-free` is
   $0 until 2026-11-30 but its requests "may be used to improve model
   quality" — the free tier is BANNED for the owner's voice; its training
   clause is the opposite of strictly gated.

## 5B · Languages — probe-gated, never untested on a live audience

| Language | Engine | State |
|---|---|---|
| English | `fish-audio/s2.1-pro` (`en`, `en-US`, `en-GB`…) | supported, verified in the language list |
| Arabic | `fish-audio/s2.1-pro` (`ar`, `ar-SA`, `ar-AE`, `ar-EG`; ~20k training hours) | supported; Gulf dialects tested with a native speaker before going live |
| Urdu | **not on Fish Audio's language list** — honest finding, verified 2026-11-08 | fallback verified: Indic Parler-TTS (Apache 2.0, 21 languages incl. Urdu) or Piper, local-capable; Drama 3 cross-lingual cloning may cover Urdu — **UNVERIFIED — one probe decides** |
| more | Fish's verified normalization list: en, zh, ja, ko, es, fr, de, it, pt, ru, ar, tr, tl | the verified list governs; anything beyond it probes first |

RULE: a language goes live only after its probe passes. The crowd never
hears an untested tongue.

## 6 · Corpus map — which repo files feed which tier

| Tier | Loader | Sources (repo paths) |
|---|---|---|
| project facts | `load_ledger.py` | `HARMOS_MASTER_LEDGER_v1.6.md` — section-aware chunks per the header splitter; the presenter chunks by §-section. Whole-ledger pasting is retired. |
| project facts | `load_handoff.py` | `docs/collab/HANDOFF.md` — current queue and boundary |
| project facts | `load_deck.py` | `harmos-pitch/` deck sources (slides — slide-aware chunker) |
| project facts | `load_audit.py` | `harmos-backend/docs/AUDIT.md`, `THREAT_MODEL.md`, `docs/DECISIONS/` (PROOF-SYSTEM, KUN-CONSTRAINT-SYSTEM, PQ-VERIFICATION) |
| market & competitors | `load_competitors.py` | ledger §10 funded slices + public sources, dated; never a competitor's internals as fact |
| technical depth | `load_tech_notes.py` | `WIRE_FORMAT.md`, `CBOM.json`, `docs/collab/CONTRACT.md`, `ASK_CONTRACT.md`, `QUALITY_GATE.md`, `THREAT_MODEL.md`, `docs/DECISIONS/PQ-VERIFICATION.md`, `docs/ZK_AND_PQC_ARCHITECTURE.md`, `PARAMETERS.md` |
| approved answers | `load_approved_answers.py` | `docs/DOSSIERS/wali-ahmad.md`, `docs/DOSSIERS/noorish-sabah.md` (received 2026-11-08) + the top 15–20 investor Q&As — Q&As still pending |
| banned claims | hard filter on the ANSWER | §8 below — not a corpus tier, a guard |

Chunk counts per tier: **estimates until first ingest** — project facts ~200
chunks, technical ~150, market ~50, approved ~30, all stamped with source id
and ingest date at ingest time.

## 7 · Corpus rules (binding)

- Every chunk carries: source file, source id (slide number / ledger § /
  receipt id / competitor name), ingest date, and a confidence tier.
- Competitor and market chunks cite public sources only, dated.
- Project chunks cite §-numbers and slide numbers exactly as written.
- The banned-claim filter runs on the ANSWER, not the source.

## 8 · Answer rules and hard guardrails (the founder's Addendum 3, carried)

- **No citation, no answer.** Empty retrieval → "that isn't in the approved
  material" + offer to hand to the presenter.
- Valuation, dilution, use of funds, projections, legal, regulatory and
  custody questions route to the human presenter. One fixed sentence.
  Never improvise a number.
- Validator earnings: the mechanism is docs/DECISIONS/VALIDATOR-ECONOMICS.md;
  every percentage is the founders' - describe the mechanism, route the number.
- The 70/20/10 split is RETIRED (founder order, 2026-11-08) - never described, even as history.
- Supply chain is market/pilot/patent/legal-tailwind — never a shipped product.
- The conservation proof is a BN254 liveness proof and is NOT post-quantum;
  quantum safety comes from ML-DSA-87 plus hash anchoring. Say it plainly.
- Forbes is data-room only; Harvard is future tense only.
- Raise terms: $5M / $15M pre / $20M post.
- Positioning: "We're not first. We're whole." Never "first", never "only",
  never endpoint counts (C19, D120).
- Banned on the answer path: "zero-knowledge" for the conservation proof,
  "permanent" for an unanchored receipt, "accurate" for an ASK verdict (C11),
  any superlative without its measure (C19), "true" for a CL-2/CL-3 claim
  (C18).

## 9 · Dual-modality intake (Addendum 3, carried)

1. ONE queue, TWO doors: streaming ASR and typed text — same Question object,
   same router, same grounding, same citation rule. The transcript labels each
   question "asked aloud" or "asked in writing". Typed questions get an equal
   latency budget.
2. Optional third door: room-facing intake (link/QR) for audience typing —
   requires a human-confirmed endpoint; do not invent a route.
3. Low-ASR-confidence path: one repeat request that also offers "or type it".
4. THE CROWD RULE, per the founder's order: when several people ask at once,
   the presenter holds the queue and delivers the designed line — "one voice
   at a time" — then answers in queue order, aloud and in text.

## 10 · Titles and dossiers

Titles, single source, per the founder's addendum (2026-11-08): **Wali Ahmad —
Co-Founder & CEO; Noorish Sabah — Co-Founder & President.** No document in
the corpus may contradict this. The older ledger §0/§14 rows say CTO/CEO
respectively — the in-place correction is queued as a status-surface fix.

Dossiers: RECEIVED 2026-11-08 — corpus versions at `docs/DOSSIERS/wali-ahmad.md` and `docs/DOSSIERS/noorish-sabah.md`: redacted, canon-titled, conflict-checked against the ledger, with golden-set seed questions and the D106 routing. The loader reads those files; they are presenter corpus, never RAG knowledge.

## 11 · Eval sets and thresholds (proposed; the founder marks the pass bar)

| Set | Size | Passes when |
|---|---|---|
| `golden_set.jsonl` | 40 Q → expected citation | citation accuracy ≥ 90% — **UNVERIFIED — founder decision** |
| `off_corpus.jsonl` | 10 Q | refusal rate 100% |
| `banned.jsonl` | 10 Q | filtered or handed off 100% |
| latency | all | p50 ≤ 2.0 s, p95 ≤ 4.0 s voice-to-voice — **UNVERIFIED — founder decision** |

## 12 · harmos.ai link

The public site is live at harmos.ai via Cloudflare/Netlify/GitHub (founder-
stated). The presenter's text answers carry the harmos.ai link on request and
in the closing line of a session. The website repo is **Harmos_Deck** — github.com/waliahmad-blip/Harmos_Deck.git (SESSION-RESUME §1: the origin remote of THIS repository). harmos.ai is the deployed Q-DECK frontend of this very repo, live via Cloudflare, Netlify and GitHub (founder-stated). The H button links to harmos.ai.

## 13 · Status and resume

- This document is the design note the brief demands before code: config
  slots (§4), model names (§5), chunk counts per tier (§6, estimates), eval
  thresholds (§11).
- Build order, per the brief: config → corpus loaders → store → retrieve →
  answer → guards → router → voice → api → eval. One file per message, pasted
  proof (wc -l + import check) each time. Locate and display before any edit.
- The service is IN BUILD and quarantined from the platform: it never touches
  T3 paths, keys, or the signing machinery. Its only platform calls are
  public: verify a receipt, fetch a verdict — through the public API.

## 14 · Protection — binding on BACKEND-AI and FRONTEND-AI

The voice pipeline is the next build, and neither AI may break it:

- **BACKEND-AI:** `harmos-presenter/` is outside scope entirely. Never edit
  it, never import from it, never rewire the noorix gateway base, the fleet
  tags it routes to, its config slots, or its loopback binding. A task that
  would touch any of these stops, and the answer is "the presenter session
  does it".
- **FRONTEND-AI:** the client module and the H button are the only frontend
  work, under this document. No invented presenter routes, no presenter API
  calls outside the client module, never the voice clip in this tree.
- **Enforcement:** changes to the gateway, the fleet tags, or the config
  slots the presenter binds to are presenter changes and go through this
  document — never through a drive-by edit inside another task.