RESUME
Where
project: /data/Omen/AI_Projects/Harmos AI
branch: HEAD:
last completed:

What was being done
State on disk (verify before trusting)
file: state: verified: <yes/no>
Gates
G0 intake: <PASS/E1 only/OPEN> G1 derive: <...>
G2 execute: <...> G3 repro: <...>
G4 claim: <...> G5 signoff: <...>

Blocked on
<decision or input, named>

Next single action
<one command or one decision — not a plan>

Do not
re-read the whole ledger
restate what is above
begin any task other than "Next single action"

The last two lines matter most. Without them a resumed model spends its whole
fresh context re-orienting and never reaches the work.

## Layer 3 — the tripwire (needs a proxy, not a UI patch)

Open WebUI exposes no token-budget hook. A proxy does, and it is model-agnostic.
WebUI → budget-proxy (:8010) → model endpoint
reads usage.prompt_tokens per response
compares to the model's context length
at 80%: injects a system message into the NEXT request
at 92%: refuses to forward, returns the resume block only


Injected message at 80%:
CONTEXT BUDGET: 81% used (212,000 / 262,144 tokens).
Stop the current task. Emit a RESUME block in the fixed format from
docs/collab/RESUME_FORMAT.md, using only what you verified in this session.
Do not start anything new.


WHY A PROXY: one implementation covers Ollama, OpenRouter and any
OpenAI-compatible endpoint. A WebUI patch covers one UI.

STATUS: Layer 3 is DESIGN ONLY. New file, so C16 bars it until a P0 row closes.
Layer 2 works today with no code.
EOF
cat > docs/collab/MODELS.md <<'EOF'
# MODEL ASSIGNMENT

Verified 2026-11-08. Prices per 1M tokens (in/out).

## The rule that outranks every benchmark

Signing, verification, keys and anything T3 stay LOCAL. The product is data
sovereignty; routing the signing path's source through a US aggregator that fans
out to Chinese labs is the contradiction a diligence team finds first.

## Assignment

| Role | Model | Cost | Why |
|---|---|---|---|
| Frontend | GLM 5.3 Flash | $0.15 / $0.50 | value leader, coding pctl 79 |
| Frontend, hard | GPT-6 Luna | $0.10 / $0.50 | cheapest 1.05M-context frontier tier |
| Backend | GLM 5.3 | $1.40 / $4.40 | agentic 53.1 — the number backend needs |
| Backend bulk | GPT-6 Luna | $0.10 / $0.50 | pending the A/B test |
| Large writes | Claude Sonnet 5.5 | $2 / $10 | only if the cheap tier fails |
| T3 crypto | noorix-coder (Qwen3.5-27B) | $0 local | 262K ctx, already installed |
| T3 fast | noorix-social (Qwen3-30B-A3B MoE) | $0 local | ~3B active, faster |
| Local upgrade | Flint 40B | $0 local | after Ollama 0.40.15, pending A/B |

Claude Opus is NOT in this plan at any tier. Sonnet 5.5 gives React arena 1820
against Opus 1862 for half the price.

## Local tags and what they really are (verified by ollama show)

| Tag | Architecture | Params | Context |
|---|---|---|---|
| noorix-coder / challenger / challenger-27b | qwen35 | 26.9B | 262,144 |
| noorix-code-fallback / harmos-32b-coder | qwen2 | 32.8B | 32,768 |
| noorix-social | qwen3moe | 30.5B | 262,144 |
| noorix-vision | gemma3 | 27.0B | 131,072 |
| noorix-guard / guard-8b | llama | 8.0B | 131,072 |

FINDING: coder, challenger and challenger-27b are ONE blob. Asking challenger to
critique coder is a model reviewing itself, which is zero independent
corroboration. ASK's S1 signal must never route that pair.

## The A/B that decides the local stack

One prompt, three models, same task, count the defects. Benchmark scores transfer
poorly across codebases; this measures yours.
ollama run flint:40b "$(cat task.md)"
ollama run noorix-coder "$(cat task.md)"
ollama run noorix-social "$(cat task.md)"


Score on: length asserts present, bare-except count, type hints on every
signature, docstring quality, whether it invented an API.
EOF
wc -l docs/collab/RESUME_FORMAT.md docs/collab/MODELS.md