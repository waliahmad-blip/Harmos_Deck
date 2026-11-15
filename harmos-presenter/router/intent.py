"""HARMOS PRESENTER - INTENT ROUTER (the classifier).

File 19 of the presenter build. VOICE_PRESENTER §3 line 60 is
the authority: 'router/intent.py # deck | logistics |
verify-receipt | money-legal | off-corpus'. §5 role 5:
noorix-router (2.7 GB, measured), LOCAL via the gateway.

The five labels, frozen in the tree's order:
  deck           the pitch - the deck's claims, the product story
  logistics      the session's mechanics - schedule, flow, who
                 is present
  verify-receipt how to verify a receipt - the ASK / harmos.ai
                 surface; the operator answers with the live
                 tool, never corpus text
  money-legal    valuation, dilution, use of funds, projections,
                 legal, regulatory, custody (s8 rule 2: fixed
                 sentence + hand to the human presenter)
  off-corpus     none of the above (s8 rule 1's shape: refuse +
                 offer the handoff)

Design, binding:
1. ONE CLIENT PER ROUTE (s4): the intent route's client - the
   gateway's OpenAI-compatible /chat/completions; base_url +
   model caller-supplied slots; never Ollama's port; no auth
   header (the nk1 flag); never a cloud fallback for a local
   role.
2. THE VOCABULARY IS FROZEN - exactly the five labels. A sixth
   is a deliberate edit plus battery re-run, never a model
   invention: out-of-vocabulary is REFUSED, named.
3. OUTPUT CONTRACT: the label alone, optionally one confidence
   float in [0, 1]. Case-insensitive; anything else refused.
   THRESHOLDS ARE NOT THIS MODULE'S: eval (26-29) sets the pass
   bar; app.py (24) owns the fallback policy. The classifier
   returns (label, confidence | None) and decides nothing else.
4. TEMPERATURE 0, max_tokens 16 (a label is short) - the
   deterministic posture; the router's accuracy is MEASURED at
   eval, never assumed here.
5. INJECTABLE classify_fn: batteries fake the call, zero
   network. NO CLOCKS, no randomness.
"""
from __future__ import annotations

import json
import urllib.request

__all__ = ["INTENT_LABELS", "IntentError", "build_intent_payload",
           "parse_intent", "classify_intent"]

INTENT_LABELS: tuple[str, ...] = ("deck", "logistics", "verify-receipt",
                                  "money-legal", "off-corpus")

_INSTRUCTION = (
    "Classify the audience question into exactly one label from "
    "this list: deck, logistics, verify-receipt, money-legal, "
    "off-corpus. Reply with the label alone, optionally followed "
    "by one confidence number between 0 and 1. Nothing else.\n\n"
    "Question: "
)

_UA = "harmos-presenter-intent/1.0 (noorix gateway)"


class IntentError(RuntimeError):
    """The intent route refused; names the input."""


def build_intent_payload(question: str, model: str) -> dict:
    """The classification body. Pure: one user message, temp 0.

    reasoning_effort "none": a reasoning-capable classifier (measured
    2026-11-15: the intent slot's qwen3.5 model on Ollama 0.40.15)
    otherwise spends all 16 tokens on hidden reasoning and returns empty
    content with finish "length", which _parse_response correctly
    refuses. Measured on Ollama 0.40.15 only: two models that do not
    reason (noorix-judge, aegis:40b) answered normally with the field
    set. A stricter OpenAI-compatible backend may reject it; that is
    UNVERIFIED.
    """
    return {"model": model,
            "messages": [{"role": "user",
                          "content": _INSTRUCTION + question}],
            "temperature": 0.0, "max_tokens": 16,
            "reasoning_effort": "none"}


def parse_intent(content: object) -> tuple[str, float | None]:
    """'label' or 'label <float>' -> (label, confidence | None).

    Case-insensitive; the label must be one of the frozen five;
    the confidence, if present, must be a number in [0, 1].
    Everything else is refused, named.
    """
    label = "parse_intent"
    if not isinstance(content, str) or not content.strip():
        raise IntentError(f"{label}: empty classifier output - "
                          "refusing to guess an intent")
    parts = content.strip().split()
    match = next((k for k in INTENT_LABELS
                  if parts[0].lower() == k), None)
    if match is None:
        raise IntentError(
            f"{label}: {parts[0]!r} is not one of {INTENT_LABELS} - "
            "an out-of-vocabulary label is refused, never guessed")
    confidence = None
    if len(parts) == 2:
        try:
            value = float(parts[1])
        except ValueError as exc:
            raise IntentError(
                f"{label}: confidence {parts[1]!r} is not a number"
            ) from exc
        if not 0.0 <= value <= 1.0:
            raise IntentError(
                f"{label}: confidence {value} is outside [0, 1]")
        confidence = value
    elif len(parts) > 2:
        raise IntentError(
            f"{label}: expected 'label' or 'label confidence', got "
            f"{content.strip()!r}")
    return match, confidence


def _http_classify(question: str, *, base_url: str, model: str,
                  timeout: float) -> dict:
    """One plain POST to the intent route. No auth header."""
    url = base_url.rstrip("/") + "/chat/completions"
    body = json.dumps(build_intent_payload(question, model)
                      ).encode("utf-8")
    request = urllib.request.Request(
        url, data=body, method="POST",
        headers={"Content-Type": "application/json", "User-Agent": _UA})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _parse_response(response: object, label: str) -> tuple[str, float | None]:
    """One choice, non-empty content, finish 'stop' - then parse."""
    if not isinstance(response, dict) or "choices" not in response:
        raise IntentError(f"{label}: response lacks 'choices'")
    choices = response["choices"]
    if not isinstance(choices, list) or len(choices) != 1:
        raise IntentError(f"{label}: one classification is the "
                          "contract")
    choice = choices[0]
    content = choice.get("message", {}).get("content") \
        if isinstance(choice, dict) else None
    if choice.get("finish_reason") == "length":
        raise IntentError(f"{label}: the label truncated - garbage, "
                          "refused")
    return parse_intent(content)


def classify_intent(question: str, *, base_url: str, model: str,
                    timeout: float = 30.0,
                    classify_fn=None) -> tuple[str, float | None]:
    """Question -> (intent label, confidence | None).

    The classifier decides the label; app.py (24) owns the
    routing table and thresholds. Fail-closed on every shape
    violation; the gateway call is injectable for batteries.
    """
    label = "classify_intent"
    if not isinstance(question, str) or not question.strip():
        raise IntentError(f"{label}: question must be a non-empty "
                          f"string, got {question!r}")
    if not isinstance(base_url, str) or not base_url.strip():
        raise IntentError(f"{label}: base_url is a settings slot - "
                          f"got {base_url!r}")
    if not isinstance(model, str) or not model.strip():
        raise IntentError(f"{label}: model is a settings slot - got "
                          f"{model!r}")
    fetch = classify_fn if classify_fn is not None else _http_classify
    try:
        response = fetch(question, base_url=base_url, model=model,
                         timeout=timeout)
    except IntentError:
        raise
    except Exception as exc:
        raise IntentError(
            f"{label}: the gateway call failed: "
            f"{type(exc).__name__}: {exc}") from exc
    return _parse_response(response, label)