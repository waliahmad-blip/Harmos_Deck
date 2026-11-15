# harmos-presenter

The HARMOS voice-and-text presenting service: answers investor
and audience questions from the approved corpus, in the
founder's voice, with every answer cited, guarded, and warm.

Authority: VOICE_PRESENTER.md (§3's service tree, binding) and
the founder's orders of 2026-11-08/09/10. Built proof-gated:
every file landed with a battery. The 38 battery scripts live in
battery/ (run each with `python3 -I battery/prove_<name>.py`).
Until 2026-11-15 they sat outside the repo, uncommitted, so
the "N/N PASS" lines in earlier commit messages have no
committed script behind them.

## What it is

- A hybrid-retrieval QA service (dense vectors + BM25, fused
  by RRF) over the committed corpus: the master ledger, the
  blueprint, the 10-slide deck, the audit family, the tech
  notes, the approved answers (both QA banks + the protocol
  contacts dossier), and the 27 domain-knowledge dossiers.
- The persona law (founder order, final 2026-11-10): Harmos
  always opens warm and human, never robotic; no greeting form
  is banned. Name-first: the asker's name is asked before the
  first answer, remembered per session, never re-asked;
  dignitaries get a personal welcome by name. Wali Ahmad is
  addressed as Boss; Noorish Sabah as Noorish.
- The three bans on the answer path (guards.py): banned claims
  per VOICE_PRESENTER §8; the weight-identity ban (never reveal
  the serving model or weights - offline or online, any
  framing); the economics class (founder-only figures - the
  verbatim decline).
- The owner's cloned voice (tts.py): Fish Audio direct (ledger D157), not OpenRouter.
  The route uses a persistent reference_id, so Fish Audio holds the voice model (ledger D157 item 3b, FLAGGED).
  tts.py is UNCOMMITTED and held for a founder decision (ledger D157 item 4). Consent-gated with no bypass,
  the clip biometric (gitignored, never in RAG). Clip status:
  NOT YET RECORDED - TTS refuses until it exists.

## The tree

    harmos-presenter/
      __init__.py                 package markers (config, corpus, retrieve,
                                  answer, router, voice, api, eval)
      config/settings.py          named slots, no defaults, fail-closed
      corpus/chunking.py          slide/section/register chunkers
      corpus/ingest/             10 loaders (+ the two feed loaders,
                                  each package carries its __init__.py)
      corpus/store.py            hybrid index: dense vector + BM25
      corpus/embed.py            noorix-embed via the gateway
      corpus/rerank.py          cross-encoder rerank (top-k -> top-n)
      corpus/refresh.py          the re-ingest CLI (stamps date+source)
      retrieve/search.py         hybrid query -> reranked passages
      answer/prompt.py           grounded prompt; the persona law
      answer/cite.py             uid -> display string
      answer/generate.py         the chat route via the gateway
      answer/guards.py           the three bans, answer-side
      router/intent.py           deck | logistics | verify-receipt |
                                  money-legal | off-corpus
      voice/asr.py               faster-whisper (lazy; not installed)
      voice/vad.py               endpointing: silence + semantic
      voice/tts.py               the owner's voice, strictly gated
      voice/session.py           the five-state presenter loop
      api/schema.py              versioned request/response
      api/app.py                 the single HTTP surface (loopback)
      eval/golden_set.jsonl      100 grounded questions (triple-locked)
      eval/off_corpus.jsonl      113 that MUST refuse
      eval/banned.jsonl          120 that MUST be filtered
      eval/run_eval.py           grounding, citations, refusal, p50/p95
      scripts/ingest_all.sh      the re-ingest wrapper
      scripts/eval.sh            the eval wrapper
      scripts/verify_local.sh    the local-only pre-flight
      README.md                  this file

## Running it

1. Set the slots (all under HARMOS_PRESENTER_; settings refuses
   to start naming every unset slot):
   GATEWAY_BASE_URL, CHAT_MODEL, INTENT_MODEL, EMBED_MODEL,
   RERANK_MODEL, ASR_MODEL, TTS_BASE_URL, TTS_MODEL,
   TTS_KEY_ENV, VOICE_CLONE_CONSENT, VOICE_CLIP_PATH,
   CORPUS_DIR, DOSSIERS_DIR, LEDGER_PATH, HOST, PORT,
   DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES.

2. Pre-flight (no gateway, no model, no network):

       bash harmos-presenter/scripts/verify_local.sh \
         "/data/Omen/AI_Projects/Harmos AI" <store.sqlite>

3. Re-ingest the corpus (all load, then all write; any refusal
   means zero writes):

       bash harmos-presenter/scripts/ingest_all.sh \
         "/data/Omen/AI_Projects/Harmos AI" <store.sqlite> \
         <gateway-base-url> <embed-model>

4. Run the eval suite (report-only until the founder sets the
   p50/p95 bars):

       bash harmos-presenter/scripts/eval.sh \
         "/data/Omen/AI_Projects/Harmos AI" <store.sqlite> \
         <gateway-base-url> <embed-model> <rerank-model> \
         <chat-model> <intent-model> [p50-bar] [p95-bar]

5. Serve (loopback only; the audience never reaches the
   weights):

       POST /ask {"question": ..., "modality": "asked aloud" |
                  "asked in writing", "session_id": ...,
                  "asker_name": ...}
       GET /health

## The measured state (2026-11-10)

- Corpus: 629+ chunks across 46+ source files (the census
  self-anchors at every run; the loaders' batteries hold the
  per-source receipts).
- Eval sets: 100 golden (triple-locked: shape, live-census
  uids, terms-in-chunk), 113 refusals, 120 banned - every
  class probed in depth.
- Guards: 32/32 battery, including the unbanned-greeting proof,
  the weight-identity framings, and the economics decline.
- The five-state session, the two-gate VAD, and the name-first
  law: battery-proven on synthetic data; the live voice path
  waits on the clip.

## What is not yet live (named, never hidden)

- The owner's clip (order 4: 10-30s clean; recording aid in the
  session log; TTS refuses until it exists + consent).
- faster-whisper (absent; asr.py's lazy import refuses at use,
  naming the install command).
- The reranker model pull (§5 role 2, UNVERIFIED founder
  decision; rerank.py's wire format is flagged provisional).
- The harmos Ollama model (order 1: the founder's FROM word,
  then the backup-first build).
- The nk1 gateway-auth answer (embed/rerank/generate assume
  none; one settings slot + one header line if yes).

## The laws this build enforces

- Every answer cites its passages; a replaced answer carries no
  citations (the replaced-answer rule).
- The filter runs on the ANSWER, never the source; the whole
  answer is replaced, never partially edited.
- No clocks in the pipeline; no network in the QA path beyond
  the fleet's gateway; loopback only.
- Named, fail-closed refusals everywhere - the operator always
  learns which slot, which file, which rule.
- State changes run from script files; commits run through the
  gate; the base is frozen.