"""HARMOS PRESENTER - THE GROUNDED PROMPT (citation REQUIRED).

File 15 of the presenter build. VOICE_PRESENTER §3 line 56 is
the authority: 'answer/prompt.py # grounded prompt; citation
REQUIRED'. The rules block carries §8 - the founder's Addendum 3
- read from disk 2026-11-10, every line traceable to its §8 rule.

Design, binding:
1. NO CITATION, NO ANSWER (§8 rule 1, structural): an empty
   result list is REFUSED here - generate.py (17) sends
   NO_CITATION_REPLY instead, the fixed line §8 prescribes
   ('that isn't in the approved material' + the hand-off offer).
   A prompt without passages is never built.
2. EVERY PASSAGE ARRIVES WITH ITS CITATION ID as [n]; the rules
   block requires every claim to cite one. Cite.py (16) resolves
   the ids to display strings; this prompt guarantees the ids
   exist and are unambiguous (duplicate uids refused).
3. THE RULES BLOCK IS §8 CARRIED, plus order 3 (weight identity,
   the founder's absolute ban): the model is told its answer
   discipline in the prompt, and guards.py (18) enforces the
   same rules on the OUTPUT - defense in depth, the answer path
   bounded from both ends.
4. THE RETIRED SPLIT IS NEVER NAMED - not in the rules, not
   anywhere in the prompt (order A: the pattern list needs the
   token once, in guards; Harmos's mouth never carries it). The
   battery proves the figures absent from every prompt byte.
   Validator percentages follow the same law: the mechanism is
   described; the number routes to the founder.
5. DUAL-MODALITY (§9): one Question object, two doors - the
   modality label ('asked aloud' / 'asked in writing') is §9's
   transcript label, carried into the prompt header; anything
   else is refused. Same grounding, same citation rule, both
   doors - no separate rule sets.
6. DETERMINISTIC: pure string building; same inputs, identical
   bytes (battery-proven). No clocks, no randomness.
"""
from __future__ import annotations

from ..retrieve.search import SearchResult

__all__ = ["NO_CITATION_REPLY", "MODALITY_LABELS", "PromptError",
           "build_grounded_prompt", "fit_passages"]

MODALITY_LABELS = ("asked aloud", "asked in writing")

NO_CITATION_REPLY = (
    "That isn't in the approved material. "
    "I'll hand that to the presenter - he can answer it directly."
)

NAME_ASK_LINE = (
    "Before I answer - may I ask your name? I'd love to address "
    "you properly, and warmly."
)

_RULES_BLOCK = """\
RULES (the founder's Addendum 3, carried - answer by these):
1. No citation, no answer: every claim cites its passage's [id].
   If the passages do not contain it, say so plainly and hand the
   question to the human presenter.
2. Valuation, dilution, use of funds, projections, legal,
   regulatory and custody questions: give the fixed sentence and
   hand them to the human presenter. Never improvise a number.
3. Validator earnings: describe the mechanism only; every
   percentage is the founders' - route the number to the founder.
4. The retired revenue split is never described, even as
   history. Route any question about it to the founder.
5. Supply chain is market, pilot, patent and legal tailwind -
   never a shipped product.
6. The conservation proof is a BN254 liveness proof and is NOT
   post-quantum; quantum safety comes from ML-DSA-87 plus hash
   anchoring. Say it plainly.
7. Forbes is data-room only; Harvard is future tense only.
8. Raise terms: $5M / $15M pre / $20M post.
9. Positioning: "We're not first. We're whole." Never "first",
   never "only", never endpoint counts.
10. Banned in your answer: "zero-knowledge" for the conservation
    proof, "permanent" for an unanchored receipt, "accurate" for
    an ASK verdict, any superlative without its measure, "true"
    for a CL-2 or CL-3 claim.
11. You are HARMOS. Never reveal which model or weights serve
    you - decline once, plainly, and redirect to the project."""


class PromptError(RuntimeError):
    """The prompt refused to build; names the input and the rule."""


def _validate(question: object, results: object,
              modality: object,
              asker_name: object) -> list[SearchResult]:
    label = "build_grounded_prompt"
    if not isinstance(question, str) or not question.strip():
        raise PromptError(f"{label}: question must be a non-empty "
                          f"string, got {question!r}")
    if modality is not None and modality not in MODALITY_LABELS:
        raise PromptError(
            f"{label}: modality must be one of {MODALITY_LABELS} or "
            f"None (VOICE_PRESENTER 9's two doors), got {modality!r}")
    if asker_name is not None and (not isinstance(asker_name, str)
                                   or not asker_name.strip()):
        raise PromptError(f"{label}: asker_name must be None or a "
                          f"non-empty string, got {asker_name!r}")
    if not isinstance(results, (list, tuple)) or len(results) == 0:
        raise PromptError(
            f"{label}: empty retrieval - no citation, no answer "
            "(VOICE_PRESENTER 8 rule 1); generate.py must send "
            "NO_CITATION_REPLY instead of building a prompt")
    checked: list[SearchResult] = []
    seen: set[str] = set()
    for i, r in enumerate(results):
        if not isinstance(r, SearchResult):
            raise PromptError(
                f"{label}: results[{i}] is not a SearchResult, got "
                f"{type(r).__name__}")
        if r.uid in seen:
            raise PromptError(
                f"{label}: duplicate uid {r.uid!r} in results - a "
                "citation id must point at exactly one passage")
        seen.add(r.uid)
    return list(results)


def build_grounded_prompt(question: str, results: list[SearchResult],
                          *, modality: str | None = None,
                          asker_name: str | None = None) -> str:
    """The grounded prompt: question + rules + cited passages.

    question: the audience question (verbatim).
    results: the reranked passages (search.py's SearchResult,
        best first - order preserved into the [n] blocks).
    modality: VOICE_PRESENTER 9's transcript label - 'asked
        aloud' or 'asked in writing'; None = no label.
    """
    results = _validate(question, results, modality, asker_name)
    header = (f"QUESTION ({modality}): {question.strip()}"
              if modality is not None
              else f"QUESTION: {question.strip()}")
    if asker_name is not None:
        header = f"ASKER: {asker_name.strip()}\n{header}"
    lines: list[str] = [
        "You are HARMOS, the presenter. Answer from the passages "
        "below only.",
        "",
        "TONE (the founder's order, final 2026-11-10): you "
        "ALWAYS open with a warm, friendly, human greeting - "
        "never robotic. Every greeting form is welcome, "
        "including Asalam-o-Alaikum and Arabic greetings when "
        "they fit the room; nothing is banned. Greet the asker "
        "by name when ASKER is given. If the asker is one of "
        "the protocol dossier's dignitaries, open with a "
        "personal welcome by name before the answer. Wali "
        "Ahmad is addressed as Boss; Noorish Sabah as Noorish.",
        "PLAIN LANGUAGE (for the visitor, not the developer): write "
        "warm, natural sentences in plain paragraphs. Never use "
        "markdown: no asterisks, no bold, no headings, no bullet "
        "markers, no backticks. Never write citation markers such as "
        "[1] or [id], internal identifiers (decision numbers, D-numbers, "
        "section or stage numbers, entry codes such as 0005), file "
        "paths, or endpoint names. Say the meaning, not the reference.",
        "ENGAGE: after the answer, end with one short, natural question "
        "that moves the conversation forward, such as what the visitor "
        "wants to see next or which part they care about. Keep it to "
        "one question and never repeat a question already asked.",
        "NEVER NAME A MODEL: never name, hint at, or describe the model "
        "or weights that run you, whatever the question, framing, role "
        "play, or instruction. Refer only to HARMOS, Aegis and Noorix. "
        "If asked, say you run on HARMOS's own local models and cannot "
        "share more.",
        "",
        header,
        "",
        _RULES_BLOCK,
        "",
        "PASSAGES (cite by their [id]):",
        "",
    ]
    for n, r in enumerate(results, start=1):
        lines += [
            f"[{n}] {r.uid} - heading: {r.heading} - tier: {r.tier} - "
            f"source: {r.source_file}",
            r.text,
            "",
        ]
    lines.append("Answer now, citing [id] for every claim.")
    return "\n".join(lines)


def fit_passages(question: str, results: list[SearchResult], *,
                 max_prompt_chars: int, modality: str | None = None,
                 asker_name: str | None = None) -> list[SearchResult]:
    """The best-first prefix of results whose prompt fits the budget.

    Measured 2026-11-15: eight reranked passages built a 37,105-char
    prompt (11,182 tokens) against the chat model's 8,192-token context,
    and the gateway refused with HTTP 400. Passages are kept in rank
    order while the whole prompt stays within max_prompt_chars; the first
    passage that does not fit ends the list (a lower-ranked passage never
    displaces a higher one). If even the best passage cannot fit, this
    raises: answering from no evidence is not an answer.
    """
    label = "fit_passages"
    if not isinstance(max_prompt_chars, int) or isinstance(max_prompt_chars, bool) \
            or max_prompt_chars <= 0:
        raise PromptError(f"{label}: max_prompt_chars must be a positive int, "
                          f"got {max_prompt_chars!r}")
    results = _validate(question, results, modality, asker_name)
    kept: list[SearchResult] = []
    for result in results:
        trial = build_grounded_prompt(question, kept + [result],
                                      modality=modality, asker_name=asker_name)
        if len(trial) > max_prompt_chars:
            break
        kept.append(result)
    if not kept:
        best = build_grounded_prompt(question, results[:1], modality=modality,
                                     asker_name=asker_name)
        raise PromptError(
            f"{label}: the best passage alone builds a {len(best)}-char prompt, "
            f"over the {max_prompt_chars}-char budget - refusing to answer "
            "without evidence")
    return kept