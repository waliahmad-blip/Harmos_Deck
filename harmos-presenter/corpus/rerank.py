"""HARMOS PRESENTER - RERANK (cross-encoder, top-k -> top-n).

File 12 of the presenter build. VOICE_PRESENTER §3 line 53 is
the authority: 'corpus/rerank.py # cross-encoder rerank,
top-k -> top-n'. §5 role 2: the reranker is bge-reranker class,
LOCAL via the gateway - UNVERIFIED founder decision on the exact
model, absent, to pull; settings' rerank_model slot is filled at
pull time.

THE SPEED GOVERNORS (order 2.1, binding from line one):
- 2.1.1 Rerank cost scales with candidate count: this module cuts
  a modest top-k (24-32) to a tight top-n (4-8) - ONE call per
  question, never per passage, never the whole corpus.
- 2.1.2 Tier filtering happened in the store BEFORE this stage;
  this module ranks only what it is handed.
- 2.1.3 The presenter answers from retrieved passages only - this
  returns positions + scores; search.py (14) maps them back to
  passages and citation ids.
- 2.1.4 The ban is on LIVE-WEB fetches in the QA path. The local
  gateway is the fleet itself (§4), not a live-web call; feed
  fetches stay scheduled (files 9e/9f). The reading is recorded
  here so it is explicit, not assumed.
- 2.1.5 p50/p95 targets are founder-set at eval (files 26-29).
- 2.1.6 These governors live here from the first line.

Design, binding (§4 + §5, read from disk 2026-11-10):
1. ONE CLIENT PER ROUTE (§4): this is the rerank route's client.
   base_url + model are caller-supplied slots (settings owns
   rerank_model); nothing hardcoded, never Ollama's port, never a
   cloud fallback for a local role.
2. NO AUTH HEADER by default (the nk1 flag, same as embed.py).
3. INJECTABLE rerank_fn (the feed-loader law): batteries fake the
   call and run fully offline; the live call is operational only.
4. WIRE FORMAT - PROVISIONAL, FLAGGED, ONE PLACE: the model is
   unpulled, so its serving protocol is unconfirmed. Default is
   the de-facto served-reranker contract (Cohere-style): POST
   {base}/rerank {model, query, documents, top_n} ->
   {'results': [{'index', 'relevance_score'}]}. _http_rerank +
   _parse_results own it; when the founder pulls the model and
   names its protocol, that is the only code that changes.
5. VALIDATION, fail-closed and named: 'results' present, exactly
   min(top_n, len(documents)) entries (more-or-fewer is a
   protocol break), index an int, distinct, in range; scores
   finite. Order is RESTORED by index, never trusted; output
   sorted score-desc, tie-broken by index - deterministic.
6. NO CLOCKS, no randomness: same inputs -> same output order.
"""
from __future__ import annotations

import json
import math
import urllib.request

__all__ = ["RerankError", "build_request_payload", "rerank_passages"]

_UA = "harmos-presenter-rerank/1.0 (noorix gateway)"


class RerankError(RuntimeError):
    """The rerank route refused or the gateway answered badly."""


def build_request_payload(query: str, documents: list[str], model: str,
                          top_n: int) -> dict:
    """The provisional served-reranker body (design note 4). Pure."""
    return {"model": model, "query": query,
            "documents": list(documents), "top_n": top_n}


def _http_rerank(query: str, documents: list[str], *, base_url: str,
                 model: str, top_n: int, timeout: float) -> dict:
    """One plain POST. No auth header (design note 2)."""
    url = base_url.rstrip("/") + "/rerank"
    body = json.dumps(
        build_request_payload(query, documents, model, top_n)
    ).encode("utf-8")
    request = urllib.request.Request(
        url, data=body, method="POST",
        headers={"Content-Type": "application/json", "User-Agent": _UA})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _validate_inputs(query: object, passages: object, top_n: object,
                     base_url: str, model: str, label: str) -> None:
    if not isinstance(query, str) or not query.strip():
        raise RerankError(f"{label}: query must be a non-empty string, "
                          f"got {query!r}")
    if not isinstance(passages, (list, tuple)) or len(passages) == 0:
        raise RerankError(f"{label}: passages must be a non-empty list, "
                          f"got {type(passages).__name__}")
    for i, p in enumerate(passages):
        if not isinstance(p, str) or not p.strip():
            raise RerankError(f"{label}: passages[{i}] is not a "
                              f"non-empty string: {p!r}")
    if not isinstance(top_n, int) or isinstance(top_n, bool) \
            or top_n <= 0:
        raise RerankError(f"{label}: top_n must be a positive int, got "
                          f"{top_n!r}")
    if not isinstance(base_url, str) or not base_url.strip():
        raise RerankError(f"{label}: base_url must be a non-empty "
                          f"string (a settings slot), got {base_url!r}")
    if not isinstance(model, str) or not model.strip():
        raise RerankError(f"{label}: model must be a non-empty string "
                          f"(a settings slot), got {model!r}")


def _parse_results(response: object, *, expected: int, doc_count: int,
                   label: str) -> list[tuple[int, float]]:
    """Fail-closed parse; order RESTORED by index, sorted by score."""
    if not isinstance(response, dict) or "results" not in response:
        raise RerankError(f"{label}: response lacks 'results': "
                          f"{type(response).__name__}")
    results = response["results"]
    if not isinstance(results, list):
        raise RerankError(f"{label}: 'results' is not a list")
    if len(results) != expected:
        raise RerankError(
            f"{label}: expected exactly {expected} results (top_n or "
            f"doc count), got {len(results)} - a protocol break")
    picked: list[tuple[int, float]] = []
    for i, item in enumerate(results):
        if not isinstance(item, dict) or "index" not in item \
                or "relevance_score" not in item:
            raise RerankError(f"{label}: results[{i}] lacks 'index' or "
                              "'relevance_score'")
        index = item["index"]
        if not isinstance(index, int) or isinstance(index, bool):
            raise RerankError(f"{label}: results[{i}].index is not an "
                              f"int: {index!r}")
        if not 0 <= index < doc_count:
            raise RerankError(f"{label}: results[{i}].index {index} is "
                              f"out of range 0..{doc_count - 1}")
        score = item["relevance_score"]
        if not isinstance(score, (int, float)) or not math.isfinite(score):
            raise RerankError(f"{label}: results[{i}].relevance_score "
                              f"is not finite: {score!r}")
        picked.append((index, float(score)))
    if len({i for i, _ in picked}) != len(picked):
        raise RerankError(f"{label}: duplicate index in results - order "
                          "cannot be restored")
    picked.sort(key=lambda t: (-t[1], t[0]))
    return picked


# Scoring cap (2026-11-15). A cross-encoder scores one (query, passage) pair
# inside the model's context: bge-reranker-v2-m3 holds 8,192 tokens. Measured:
# a 18,196-char passage is 5,412 tokens (3.36 chars/token). At a 2.5
# chars/token floor (denser scripts tokenize tighter) and 1,024 tokens for the
# query and template, 17,920 characters always fit. A longer passage is scored
# on its head only - the standard cross-encoder truncation - and the full
# passage still reaches the prompt by position; nothing is cut from evidence.
SCORING_CHAR_CAP = int((8192 - 1024) * 2.5)


def rerank_passages(query: str, passages: list[str], *, base_url: str,
                    model: str, top_n: int, timeout: float = 60.0,
                    rerank_fn=None) -> list[tuple[int, float]]:
    """Cross-encoder rerank: query + passages -> top-n, best first.

    Returns [(position, score)] - the position into the passages
    list, sorted score-desc, tie-broken by position. At most
    top_n entries; top_n >= len(passages) returns all, ranked.
    search.py (14) composes this with the store primitives.
    """
    label = "rerank_passages(...)"
    _validate_inputs(query, passages, top_n, base_url, model, label)
    fetch = rerank_fn if rerank_fn is not None else _http_rerank
    expected = min(top_n, len(passages))
    try:
        response = fetch(query, [p[:SCORING_CHAR_CAP] for p in passages],
                         base_url=base_url,
                         model=model, top_n=top_n, timeout=timeout)
    except RerankError:
        raise
    except Exception as exc:
        raise RerankError(
            f"{label}: the gateway call failed: "
            f"{type(exc).__name__}: {exc}") from exc
    return _parse_results(response, expected=expected,
                          doc_count=len(passages), label=label)