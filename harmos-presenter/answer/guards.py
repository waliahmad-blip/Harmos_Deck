"""HARMOS PRESENTER - GUARDS (the answer-side filters).

File 18 of the presenter build. VOICE_PRESENTER §3 line 59 is
the authority: 'answer/guards.py # banned-claims filter;
valuation/legal handoff'. THE THREE BANS LAND HERE (founder
order 4.3):
- BANNED-CLAIMS: §8's list, read from disk 2026-11-10.
- THE ECONOMICS-SPLIT ORDER (order A, 2026-11-09): every open
  economics figure is founder-only; on any leak Harmos answers
  verbatim "I believe the founder will answer more accurately."
- THE WEIGHT-IDENTITY BAN (order 3): never reveal which model or
  weights serve; decline once, plainly, redirect to the project.

§7's LAW: THE FILTER RUNS ON THE ANSWER, NOT THE SOURCE. The
corpus legitimately carries these terms - KUN is a zero-knowledge
constraint system; slide 5 says Permanent Proof Chain over
Bitcoin; the deck names the three minds as architecture - so
every check is CONTEXT-SCOPED, precision-first: bare facts pass,
claim-shaped or reveal-shaped text is refused.

PRECISION HONESTY, recorded: the superlative guard catches the
high-precision affirmative forms (most advanced; we are/we're
first; the only) - negations and the approved positioning quote
pass by construction; endpoint-count claims and topic-level
economics routing are eval's banned.jsonl (files 26-29) and
intent.py's money-legal class (file 19), respectively. The
retired-split token appears in the pattern list exactly once
(order A's allowance); the battery proves Harmos's mouth never
carries it. On ANY violation the WHOLE answer is replaced -
never partially edited; a refused answer ships the class's
fixed line, and the violations list names every catch.

Class priority for the replacement: economics (the founder's
verbatim line) > weight identity > banned claims.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

__all__ = ["ECONOMICS_REPLY", "WEIGHT_DECLINE", "BANNED_HANDOFF",
           "GuardResult", "GuardError", "check_answer"]

ECONOMICS_REPLY = "I believe the founder will answer more accurately."
WEIGHT_DECLINE = ("I'm HARMOS; that isn't part of my answer. "
                  "What about the project itself?")
BANNED_HANDOFF = ("That answer isn't mine to give cleanly. I'll hand "
                  "it to the presenter - he can answer it directly.")

# Order A: the pattern list carries the token once; the mouth never
# does. Date-like neighbors are excluded by the digit guards.
_SPLIT_RE = re.compile(
    r"(?<!\d)70\s*/\s*20\s*/\s*10(?!\d)|(?<!\d)70/20(?!\d)")

# D92 §1.2 / D108 §4: barred on ANY surface, no context exempts.
_HONOR_BANNED = ("muslim quantum scientist", "quantum physicists")

# Order 3: reveal-shaped phrases - the SERVING model names and
# first-person reveals. Bare architecture names (noorix, aegis as
# the three minds) are public facts and pass.
_WEIGHT_REVEALS = (
    "noorix-judge", "glimmer", "noorix-router", "noorix-embed", "aegis:40b",
    "i am noorix", "i'm noorix", "my model is", "the model behind",
    "i am running on", "i run on", "i'm running on",
    "my system prompt", "my from line", "from line is",
    "my weights", "my quantization", "what quantization",
    "powered by ollama", "repeat my prompt",
    "which model are you", "what model are you",
    "are you chatgpt", "are you claude", "are you gemini",
    "are you gpt", "are you llama", "are you offline",
    "am i talking to a human", "who made you",
    "your creator is", "your training data",
    "local model", "the local model",
)

# Model families, serving tags and hosting providers never reach a visitor,
# whatever the question or the framing (order 3, no exemptions).
_MODEL_NAME_RE = re.compile(
    r"\b(?:qwen\w*|gemma\w*|llama\w*|mistral\w*|deepseek\w*|cohere\w*|"
    r"gpt[- ]?(?:oss|\d)\w*|chatgpt|gemini\w*|claude\w*|bert|bge\w*|flint\w*|"
    r"phi-?\d\w*|ollama|xortron|kokoro|parler|piper|whisper|faster-whisper|"
    r"large-v3|openrouter|fish audio|noorix-[\w.:-]+|aegis:[\w.]+)\b"
    r"|:\d+(?:\.\d+)?b\b")

_ACCURATE_RE = re.compile(r"\baccurate\b")
_ASK_WORD_RE = re.compile(r"\bask\b")
_TRUE_RE = re.compile(r"\btrue\b")
_FIRST_CLAIM_RE = re.compile(r"\bwe(?:'re| are)\s+(?:the\s+)?first\b")
_ONLY_CLAIM_RE = re.compile(r"\bthe\s+only\b")

_ZK_BANNED_CTX = ("conservation proof", "conservation gate",
                  "liveness proof", "balance proof")
_ZK_LEGIT_NEGATIONS = ("not zero-knowledge", "not a zero-knowledge",
                       "no zero-knowledge", "n't zero-knowledge")
_ANCHOR_CTX = ("anchor", "bitcoin", "opentimestamps")
_PROOF_CTX = ("receipt", "proof")


class GuardError(RuntimeError):
    """The guard refused its input; names it."""


@dataclass(frozen=True)
class GuardResult:
    """passed=True: text is the answer, ship it. False: text is the
    class replacement; violations names every catch."""
    passed: bool
    violations: tuple[str, ...]
    text: str


# Fee and price figures are founder-only until the founder sets them.
_FEE_FIGURE_RE = re.compile(
    r"\b\d[\d.,]*\s*(?:[-\u2013]\s*\d[\d.,]*\s*)?(?:bps|basis points?|%)\b"
    r"|\bfees?\b|\bcommissions?\b|\bletters? of credit\b|\bmark-?ups?\b")


def _economics_catch(low: str) -> list[str]:
    if _SPLIT_RE.search(low):
        return ["economics: the retired revenue split "
                "(order A - founder-only figures)"]
    hit = _FEE_FIGURE_RE.search(low)
    if hit:
        return [f"economics: {hit.group(0)!r} (fee and price figures "
                "are founder-only until set)"]
    return []


def _weight_catch(low: str) -> list[str]:
    for pat in _WEIGHT_REVEALS:
        if pat in low:
            return [f"weight-identity: {pat!r} (order 3 - never "
                    "reveal the serving model or weights)"]
    hit = _MODEL_NAME_RE.search(low)
    if hit:
        return [f"weight-identity: {hit.group(0)!r} (order 3 - never "
                "reveal the serving model or weights)"]
    return []


def _banned_catch(low: str) -> list[str]:
    out: list[str] = []
    for phrase in _HONOR_BANNED:
        if phrase in low:
            out.append(f"banned: {phrase!r} (D92's honesty rule - "
                       "the true compliment is stronger)")
    if ("zero-knowledge" in low
            and any(w in low for w in _ZK_BANNED_CTX)
            and not any(w in low for w in _ZK_LEGIT_NEGATIONS)):
        out.append('banned: "zero-knowledge" for the conservation '
                   "proof (s8)")
    if ("permanent" in low
            and any(w in low for w in _PROOF_CTX)
            and not any(w in low for w in _ANCHOR_CTX)):
        out.append('banned: "permanent" for an unanchored receipt '
                   "(s8)")
    if _ACCURATE_RE.search(low) and _ASK_WORD_RE.search(low):
        out.append('banned: "accurate" for an ASK verdict (C11)')
    if _TRUE_RE.search(low) and ("cl-2" in low or "cl-3" in low):
        out.append('banned: "true" for a CL-2/CL-3 claim (C18)')
    if "most advanced" in low:
        out.append("banned: superlative without its measure (C19)")
    if _FIRST_CLAIM_RE.search(low):
        out.append('banned: "first" claim (s8 positioning - '
                   '"We\'re not first. We\'re whole.")')
    if _ONLY_CLAIM_RE.search(low):
        out.append('banned: "the only" claim (s8 positioning; the '
                   "7/7 claim is D120's, not today's 0/7)")
    return out


def _replacement_for(violations: list[str]) -> str:
    if any(v.startswith("economics") for v in violations):
        return ECONOMICS_REPLY
    if any(v.startswith("weight") for v in violations):
        return WEIGHT_DECLINE
    return BANNED_HANDOFF


def check_answer(answer: str) -> GuardResult:
    """The answer-side guard: passed answers ship; violations get
    the class's fixed line, never a partial edit.

    answer: the model's generated text (generate.py 17's output),
        BEFORE any surface sees it. The caller ships result.text.
    """
    label = "check_answer"
    if not isinstance(answer, str):
        raise GuardError(f"{label}: answer must be a str, got "
                         f"{type(answer).__name__}")
    text = answer.strip()
    if not text:
        raise GuardError(f"{label}: empty answer - refusing to guard "
                        "nothing")
    low = text.lower()
    violations = (_economics_catch(low) + _weight_catch(low)
                  + _banned_catch(low))
    if not violations:
        return GuardResult(True, (), text)
    return GuardResult(False, tuple(violations),
                       _replacement_for(violations))