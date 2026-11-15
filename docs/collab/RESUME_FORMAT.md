> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.
> RETIRED 2026-11-13 (D125). Workflow authority: docs/collab/HANDOFF.md + ledger Appendix G/H. Retained for provenance and the stage audit. Do not execute.

# RESUME FORMAT — the three layers

The resume protocol. Layer 1 (write-ahead state) and Layer 2 (the RESUME block)
are CURRENT — they work today and need no code. Layer 3 (the context tripwire)
is IN BUILD: design complete, implementation deferred by decision 2026-11-08.

2026-11-08 rewrite: a corrupted tail (a MODELS.md heredoc remnant) that had
lodged in this file was removed. MODELS.md is a separate, complete file.

---

## The RESUME block (Layer 2)

```text
RESUME
WHERE
  project: /data/Omen/AI_Projects/Harmos AI
  branch: stage1-real-pqc   HEAD: <sha>
  last completed: <one line>

WHAT WAS BEING DONE
  <one line>

STATE ON DISK (verify before trusting)
  file: <path>   state: <state>   verified: <yes/no>

GATES
  G0 intake: <PASS | E1 only | OPEN>   G1 derive: <...>
  G2 execute: <...>   G3 repro: <...>   G4 claim: <...>   G5 signoff: <...>

BLOCKED ON
  <decision or input, named — founder decisions say so>

NEXT SINGLE ACTION
  <ONE command or ONE decision — not a plan>

DO NOT
  re-read the whole ledger
  restate what is above
  begin any task other than NEXT SINGLE ACTION
```

The last two lines matter most: without them a resumed model spends its whole
fresh context re-orienting and never reaches the work.

## Layer 1 — write-ahead state (CURRENT)

Before any state-changing step, the state it is about to change is written
down: the git tree, the ledger status surface, the task record. The RESUME
block quotes that written state, so the next window verifies instead of
trusting. Works today because it is a discipline, not code.

## Layer 2 — the handoff (CURRENT)

At the end of a session — or on demand — ask the window to emit the block above
"using only what you verified in this session". Paste it as the FIRST message
of the new chat. The block is exact, on-disk and auditable; a summary of it
would be a paraphrase.

## The new-window recipe

1. Paste the RESUME block — it goes first, before anything else.
2. Attach the Knowledge collection with the `+` / `#` control — RAG is
   per-attachment, never a per-chat assumption.
3. DOCS window only: paste the ledger WHOLE. Never RAG — chunking splits a
   D-entry mid-table and retrieval returns a rule with no owner.
4. Work. Hand off again the same way when the window fills.

## Maximum context per window — set it per model, never globally

Open WebUI's global `num_ctx` is ignored; only per-model, per-user and per-chat
settings take effect (open-webui issue #26209). So the Context Length field
lives on each model's Advanced Params — set it there:

| Window | Set context to | Note |
|---|---|---|
| T3-LOCAL — aegis:40b | 32768 | measured working; holds the ~25k-token ledger |
| T3-FAST — noorix-social | 262144 per MODELS.md — measure VRAM before trusting | KV cache grows with context; 48 GB may not hold model + full KV |
| BACKEND-AI — GLM 5.3 | the provider's max — UNVERIFIED: read it from the OpenRouter model page | set in the model's advanced params |
| FRONTEND-AI — GLM 5.3 Flash | the provider's max — UNVERIFIED: same source | |
| DOCS — GPT-6 Luna | 1,050,000 (1.05M) | the ledger's home; fewest handoffs of all |

Two facts that shape the strategy:

- **Cloud overflow is loud.** The provider rejects an oversized prompt with a
  "prompt too long" error. The task stops visibly.
- **Local overflow is silent.** On Ollama 0.40.x a conversation that exceeds
  `num_ctx` is not refused — the runner keeps the first ~5 tokens and the last
  half of the window and drops the rest, with no error (external source
  analysis of the 0.40 runner, particula.tech, 2026-08-27). A long T3 session
  quietly forgets its own beginning. This is why Layer 3 matters most on the
  local windows.

The cheapest context strategy of all: route long work to the DOCS 1.05M window.
Fewer handoffs beat bigger windows.

## What WebUI offers instead — and why it is not the same thing

- **Context Compaction** (`chat.context_compaction.enable`, measured false in
  this build): at a token threshold (default 80,000) a model summarizes older
  messages, the most recent ~40% is kept verbatim, and the conversation
  continues from a rolling checkpoint. System prompt, tools and RAG are
  preserved; the summary is clickable in the UI. It is a paraphrase, it can
  silently decline to run, and it rewrites what the model remembers. Right for
  long casual chats; wrong for state-carrying work. Keep OFF globally;
  optionally enable per-model on cloud windows later. Never on T3.
- **Memories**: per-user, stored in the WebUI database, injected into context
  at ~2k-character budgets; agentic self-management needs a solid tool-calling
  model and its quality is model-dependent. It is paraphrase memory. The
  durable memory of this project is the files — ledger, HANDOFF, git, the
  knowledge set — attached per chat, never a feature that paraphrases.
  Memories stay OFF for T3 windows (bare-window rule); they are optional for
  preferences in cloud windows.
- **Stopgap until Layer 3 exists:** a standing line in a window prompt —
  "when you judge the context is near full, emit a RESUME block now". Models
  cannot count their own tokens, so this fires late or never. It is a
  convenience, not a control, and is labelled as such wherever used.

## Layer 3 — the context tripwire: IN BUILD, implementation deferred

**Deferral reason (2026-11-08):** a new script — `scripts/*.py` are D23-exempt
per the v1.4 register, which is absent from disk, so the exemption is carried
and not re-verified — so C16 does not block it; and it is not required for
Layers 1–2, which work today. Build it when long single-window sessions start
losing work at the boundary. On local windows the case is already strong:
overflow there is silent amputation, not an error.

**Two implementation routes, one behaviour:**

1. **WebUI filter Function (preferred when all traffic is WebUI).** Open WebUI
   documents filter Functions as the supported hook for custom context policy.
   A `resume-tripwire` Function reads the conversation length per request and
   implements the two thresholds below. No new port, no proxy; per-model
   thresholds via advanced params.
2. **Budget proxy (for non-WebUI clients).** WebUI → budget-proxy (:8010) →
   model endpoint. One proxy covers Ollama, OpenRouter and any
   OpenAI-compatible API.

**The behaviour, identical on both routes:**

- reads the endpoint's reported usage (`prompt_tokens` +
  `completion_tokens`) and compares against the window's configured context;
- **80%**: injects into the NEXT request, after the user content:

```text
CONTEXT BUDGET: 81% used (212,000 / 262,144 tokens).
Stop the current task. Emit a RESUME block in the fixed format from
docs/collab/RESUME_FORMAT.md, using only what you verified in this session.
Do not start anything new.
```

- **92%**: refuses to forward; returns the resume-block instruction alone;
- **upstream failure mode:** when the endpoint reports no usage, estimate
  tokens from request bytes ÷ 4 and mark the injected message
  "ESTIMATED — upstream does not report usage"; an estimate that cannot be
  bounded refuses to forward rather than guess silently;
- **state:** per-conversation token ledger in memory, keyed by conversation
  id; content is never logged.

## Status

| Layer | State |
|---|---|
| 1 — write-ahead state | CURRENT (discipline, works today) |
| 2 — the RESUME block | CURRENT (works today) |
| 3 — the tripwire | IN BUILD — design complete, implementation deferred 2026-11-08 |