> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.
> RETIRED 2026-11-13 (D125). Workflow authority: docs/collab/HANDOFF.md + ledger Appendix G/H. Retained for provenance and the stage audit. Do not execute.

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
| T3 crypto | aegis:40b — the T3-LOCAL canon | $0 local | the Modelfile carries the contract; the WebUI preset stays EMPTY (MODEL_PROMPTS) |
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

## When — the routing table

Nothing switches automatically. Every layer picks per request: OpenRouter uses the
`model` field, Open WebUI uses the chat dropdown (one model per chat), Ollama uses
whatever the request names. No component reads this file and dispatches.

So the decision is a PATH TEST, not a judgement. Look at the file you are about
to touch:

| Path being edited | Model | Why |
|---|---|---|
| src/harmos/lib/merkle.py | LOCAL ONLY | T3, signing |
| src/harmos/api/v1/verify.py | LOCAL ONLY | T3, verification |
| src/harmos/core/security.py | LOCAL ONLY | T3 boundary |
| src/harmos/provers/, circuits/, artifacts/ | LOCAL ONLY | keys, vk, SRS |
| anything reading .env or pqc.env | LOCAL ONLY | secret adjacency |
| harmos-frontend-v2/** | GLM 5.3 Flash | UI, no secrets |
| src/harmos/services/, models/, schemas/ | GLM 5.3 | backend, non-T3 |
| docs/, ledger, contracts | anything cheap | public artifacts |

THE ONE RULE THAT COVERS ALL OF IT: if the file can reach a signature or a key,
it does not leave the machine. That is D30 item 4.

## Presets — one click instead of a decision

Open WebUI model presets = a base model plus a system prompt, appearing as its own
dropdown entry. Create four, and "which model" becomes "which preset":

| Preset | Base model | Carries |
|---|---|---|
| BACKEND-AI | GLM 5.3 | role, CONTRACT digest, C16, no git add -A |
| FRONTEND-AI | GLM 5.3 Flash | role, CONTRACT §2/§7/§8, theme authority |
| T3-LOCAL | noorix-coder:latest | never transmit file contents |
| T3-FAST | noorix-social:latest | same, faster |

UNVERIFIED: the exact menu path in your WebUI build. Check it before relying on it.

## What would be automatic

A proxy that inspects the file path in the request and refuses to forward
T3-class content to a non-local endpoint. ~150 lines of FastAPI, which this
project already runs.

STATUS: blocked by C16. New feature file, and five P0 rows are open. Presets work
today; the proxy comes after a P0 row closes.

## The transfer prompt rule

Whichever model writes a new code file also emits a transfer prompt, so a
different model can produce the same file from the prompt alone. Shape is in
COMMAND_PROTOCOL.md. This exists because the model that wrote the contract is
not always the model that should write the code.