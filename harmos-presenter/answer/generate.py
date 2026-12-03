"""HARMOS PRESENTER - GENERATE (the chat route's client).

File 17 of the presenter build. VOICE_PRESENTER §3 line 58 is
the authority: 'answer/generate.py # calls the gateway, never
Ollama directly'.

Design, binding:
1. ONE CLIENT PER ROUTE (§4): this is the chat/reasoning route's
   client - noorix-judge via the gateway's OpenAI-compatible
   /chat/completions. base_url + model caller-supplied slots;
   never Ollama's port, never a hardcoded host, never a cloud
   fallback for a local role. Same stdlib-POST shape as embed
   (11) and rerank (12); no auth header (the nk1 flag).
2. GROUNDED PIPELINE (§3 lines 56-58, composed): build the
   prompt (15), call the chat route, return the answer WITH its
   resolved citations - cite.py (16) applied to the [n] block
   ids the model cites. An empty retrieval NEVER builds a
   prompt: the fixed NO_CITATION_REPLY returns (§8 rule 1),
   with an empty citation list.
3. GUARDS ARE THE CALLER'S STAGE (file 18, built next):
   generate returns (answer, citations, results); the caller
   runs guards.check_answer on the answer before any surface
   sees it. This module never bypasses, never pre-runs guards,
   never imports them - the pipeline is bounded from both ends.
4. VALIDATION, fail-closed named: response shape (choices list,
   one message, content non-empty), finish reason checked -
   'length' is refused (a truncated answer is a broken answer;
   name it, never ship it); temperature 0 (deterministic
   posture), max_tokens a caller slot with a floor.
5. NO CLOCKS, no randomness in this module; the model's own
   nondeterminism is bounded by temperature 0 and recorded, not
   hidden.
6. INJECTABLE generate_fn: batteries fake the call and run
   fully offline; the live call is operational, never a test.
"""
from __future__ import annotations

import json
import urllib.request

from ..retrieve.search import SearchResult
from .cite import resolve_citation
from .prompt import NO_CITATION_REPLY, build_grounded_prompt, fit_passages

__all__ = ["GenerateError", "build_chat_payload", "extract_cited_uids",
           "generate_answer", "discover_context_tokens", "prompt_char_budget"]

# Context budget (2026-11-15). The prompt must fit the chat model's context
# minus the reply. Characters per token is a FLOOR, not an average: this
# corpus measured 3.32 chars/token (37,105 chars -> 11,182 tokens), and
# denser scripts (Arabic, Urdu) tokenize tighter, so 2.5 leaves headroom.
CHARS_PER_TOKEN_FLOOR = 2.5
PROMPT_MARGIN_TOKENS = 256


def prompt_char_budget(context_tokens: int, max_tokens: int) -> int:
    """Max prompt characters for a model context and reply allowance."""
    room = context_tokens - max_tokens - PROMPT_MARGIN_TOKENS
    if room <= 0:
        raise GenerateError(f"prompt_char_budget: context {context_tokens} "
                            f"leaves no room for max_tokens {max_tokens}")
    return int(room * CHARS_PER_TOKEN_FLOOR)


def _context_from_models_payload(info, model):
    """Extract the context length for `model` from a /v1/models payload.

    Returns the int, or None — llama-swap attaches context metadata only
    to LOADED models (measured 2026-12-03: bolt/embed loaded carry
    context_length; glimmer unloaded carries none).
    """
    want = model.split(":")[0]
    for entry in info.get("data") or []:
        eid = str(entry.get("id", ""))
        if eid != model and eid.split(":")[0] != want:
            continue
        for candidate in (
            entry.get("context_length"),
            entry.get("context_window"),
            (entry.get("meta") or {}).get("n_ctx"),
            ((entry.get("meta") or {}).get("llamaswap") or {}).get("n_ctx"),
        ):
            if isinstance(candidate, int) and candidate > 0:
                return candidate
    return None


def discover_context_tokens(base_url, model, *, timeout=10.0):
    """Read the model's context length from llama-swap's model list.

    If the model is unloaded, its entry carries no context metadata —
    so this forces the load with a 1-token chat (what any real request
    does anyway), re-fetches, and reads. Doctrine kept: never guess a
    context. A guessed context is how the 8,192-token overflow happened.
    """
    label = "discover_context_tokens"
    root = base_url.rstrip("/")
    root = root[:-3] if root.endswith("/v1") else root

    def _fetch():
        request = urllib.request.Request(
            root + "/v1/models", method="GET",
            headers={"Content-Type": "application/json", "User-Agent": _UA})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            raise GenerateError(f"{label}: cannot read {model!r} from "
                                f"{root}/v1/models: {type(exc).__name__}: {exc}") from exc

    info = _fetch()
    found = _context_from_models_payload(info, model)
    if found:
        return found

    # Unloaded model: force the load with a minimal chat, then re-read.
    load_req = urllib.request.Request(
        root + "/v1/chat/completions",
        data=json.dumps({"model": model,
                         "messages": [{"role": "user", "content": "hi"}],
                         "max_tokens": 1}).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json", "User-Agent": _UA})
    try:
        with urllib.request.urlopen(load_req, timeout=120.0) as response:
            response.read()
    except Exception as exc:
        raise GenerateError(f"{label}: cannot load {model!r} for context "
                            f"discovery: {type(exc).__name__}: {exc}") from exc
    info = _fetch()
    found = _context_from_models_payload(info, model)
    if found:
        return found
    raise GenerateError(f"{label}: {root}/v1/models names no context for {model!r} "
                        f"even after a forced load")

_UA = "harmos-presenter-generate/1.0 (noorix gateway)"


class GenerateError(RuntimeError):
    """The generate route refused or the gateway answered badly."""


def build_chat_payload(prompt: str, model: str, *,
                       max_tokens: int = 2048) -> dict:
    """The OpenAI-compatible chat body. Pure."""
    return {"model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.0, "max_tokens": max_tokens}


def _http_generate(prompt: str, *, base_url: str, model: str,
                   max_tokens: int, timeout: float) -> dict:
    """One plain POST to the chat route. No auth header."""
    url = base_url.rstrip("/") + "/chat/completions"
    body = json.dumps(build_chat_payload(prompt, model,
                                         max_tokens=max_tokens)
                      ).encode("utf-8")
    request = urllib.request.Request(
        url, data=body, method="POST",
        headers={"Content-Type": "application/json",
                 "User-Agent": _UA})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def extract_cited_uids(answer: str,
                       results: list[SearchResult]) -> list[str]:
    """The [n] ids the model actually cited, as uids, in first-use
    order, deduplicated - cite.py's (16) display strings are
    resolved from these by the caller. Pure."""
    import re
    cited: list[str] = []
    seen: set[int] = set()
    for match in re.finditer(r"\[(\d+)\]", answer):
        n = int(match.group(1))
        if n in seen or not 1 <= n <= len(results):
            continue
        seen.add(n)
        uid = results[n - 1].uid
        if uid not in cited:
            cited.append(uid)
    return cited


def _parse_answer(response: object, label: str) -> str:
    """Fail-closed parse: one choice, content non-empty, finished."""
    if not isinstance(response, dict) or "choices" not in response:
        raise GenerateError(
            f"{label}: response lacks 'choices': "
            f"{type(response).__name__}")
    choices = response["choices"]
    if not isinstance(choices, list) or len(choices) == 0:
        raise GenerateError(f"{label}: 'choices' is empty")
    if len(choices) > 1:
        raise GenerateError(f"{label}: {len(choices)} choices - one "
                            "answer is the contract")
    choice = choices[0]
    if not isinstance(choice, dict) or "message" not in choice:
        raise GenerateError(f"{label}: choice lacks 'message'")
    content = choice["message"].get("content")
    if not isinstance(content, str) or not content.strip():
        raise GenerateError(f"{label}: empty answer content - refusing "
                            "to present nothing")
    finish = choice.get("finish_reason", "stop")
    if finish == "length":
        raise GenerateError(
            f"{label}: finish_reason 'length' - the answer truncated "
            "at the token cap; a broken answer is refused, never "
            "shipped; raise max_tokens and re-ask")
    return content.strip()


def generate_answer(question: str, results: list[SearchResult], *,
                    base_url: str, model: str,
                    modality: str | None = None,
                    asker_name: str | None = None,
                    max_tokens: int = 2048, timeout: float = 120.0,
                    context_tokens: int | None = None,
                    generate_fn=None) -> tuple[str, list[str]]:
    """Grounded generate: question + passages -> (answer, cited uids).

    Empty retrieval returns the §8 fixed line with no citations
    (never a prompt, never a model call). Otherwise: prompt (15)
    -> the chat route -> parsed answer + the uids it actually
    cited, first-use order, deduplicated.
    """
    label = "generate_answer"
    if not isinstance(question, str) or not question.strip():
        raise GenerateError(f"{label}: question must be a non-empty "
                            f"string, got {question!r}")
    if not isinstance(results, (list, tuple)):
        raise GenerateError(f"{label}: results must be a list, got "
                            f"{type(results).__name__}")
    if not isinstance(max_tokens, int) or isinstance(max_tokens, bool) \
            or max_tokens < 256:
        raise GenerateError(f"{label}: max_tokens must be int >= 256, "
                             f"got {max_tokens!r}")
    if not results:
        return NO_CITATION_REPLY, []
    results = list(results)
    if context_tokens is not None:
        # Keep only the passages that fit; cite only against those.
        results = fit_passages(
            question, results,
            max_prompt_chars=prompt_char_budget(context_tokens, max_tokens),
            modality=modality, asker_name=asker_name)
    prompt = build_grounded_prompt(question, results,
                                   modality=modality,
                                   asker_name=asker_name)
    fetch = generate_fn if generate_fn is not None else _http_generate
    try:
        response = fetch(prompt, base_url=base_url, model=model,
                         max_tokens=max_tokens, timeout=timeout)
    except GenerateError:
        raise
    except Exception as exc:
        raise GenerateError(
            f"{label}: the gateway call failed: "
            f"{type(exc).__name__}: {exc}") from exc
    answer = _parse_answer(response, label)
    return answer, extract_cited_uids(answer, list(results))