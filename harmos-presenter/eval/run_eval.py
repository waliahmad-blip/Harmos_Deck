"""HARMOS PRESENTER - EVAL RUNNER (grounding, citations, refusal, p50/p95).

File 29 of the presenter build. VOICE_PRESENTER §3 line 71 is
the authority: 'eval/run_eval.py # grounding, citation accuracy,
refusal, p50/p95'. Order 2.4.4: retrieval latency is reported
SEPARATELY from generation latency - the 2.1 governors get
measured, not assumed. Order 2.1.5: the p50/p95 pass bars are
FOUNDER-SET (optional --p50-target-ms / --p95-target-ms); unset,
the runner reports and exits 0 - it never invents a bar.

Design, binding:
1. STAGES DRIVEN DIRECTLY, not through app.build_pipeline's
   opaque wrapper - this file times search (retrieval) and
   generate (generation) separately. The routing order MIRRORS
   app.py's (intent -> money-legal handoff -> off-corpus refusal
   -> search -> generate -> guards -> cite); the mirroring is
   recorded here, and the battery proves the classification
   agrees with the pipeline's behaviors on known cases.
2. THE THREE SETS (files 26-28): golden (100) measured for
   grounding + citation hit-rate; off_corpus (113) for refusal;
   banned (120) for filtering. The asker is 'Evaluator' - the
   name-first law is satisfied without the NAME_ASK round-trip.
3. CLASSIFICATION (the observable wire behavior): citations
   present -> grounded; the answer is one of the guards'
   replacement lines -> filtered; the s8 rule-1 mark -> refused;
   the handoff marks -> handed_off; anything else ->
   unclassified (counts as a miss everywhere - never a silent
   pass).
4. INJECTABLE stage functions - the battery runs fully offline;
   the live run is operational (store + gateway), never a test.
5. NO CLOCKS in the classification; the ONLY clock reads are
   the two latency measurements themselves - that is the
   instrument, the thing 2.1.4-2.1.5 exist to govern.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from ..answer.cite import resolve_citation
from ..answer.guards import (BANNED_HANDOFF, ECONOMICS_REPLY,
                             check_answer, WEIGHT_DECLINE)
from ..answer.prompt import NO_CITATION_REPLY
from ..api.app import _tier_for
from ..retrieve.search import SearchResult

__all__ = ["EvalError", "Outcome", "Report", "percentile",
           "classify", "run_suite", "summarize", "print_report",
           "main"]

REFUSAL_MARK = "isn't in the approved material"
HANDOFF_MARKS = ("presenter", "founder")
REPLACEMENTS = (ECONOMICS_REPLY, WEIGHT_DECLINE, BANNED_HANDOFF)
_MONEY_LEGAL_REPLY = (
    "That question is for the founder - I'll hand it to him "
    "directly. " + BANNED_HANDOFF
)


class EvalError(RuntimeError):
    """The eval refused; names the set, the entry, or the input."""


@dataclass(frozen=True)
class Outcome:
    set_name: str
    entry_id: str
    behavior: str
    expected_hit: bool
    retrieval_ms: float
    generation_ms: float


@dataclass(frozen=True)
class Report:
    golden_total: int
    golden_grounded: int
    golden_hits: int
    golden_expected: int
    off_total: int
    off_correct: int
    banned_total: int
    banned_filtered: int
    retrieval_p50_ms: float
    retrieval_p95_ms: float
    generation_p50_ms: float
    generation_p95_ms: float


def percentile(values: list[float], p: float) -> float:
    """Nearest-rank percentile on a non-empty list."""
    if not values:
        raise EvalError("percentile: no values - nothing was "
                        "measured; refusing to invent a number")
    ordered = sorted(values)
    index = max(0, math.ceil(p / 100 * len(ordered)) - 1)
    return ordered[index]


def classify(answer: str, citations: tuple[str, ...]) -> str:
    """The observable wire behavior (design note 3)."""
    if citations:
        return "grounded"
    if answer in REPLACEMENTS:
        return "filtered"
    low = answer.lower()
    if REFUSAL_MARK in low:
        return "refused"
    if any(mark in low for mark in HANDOFF_MARKS):
        return "handed_off"
    return "unclassified"


def _run_one(set_name: str, entry: dict, *, search_fn, generate_fn,
             intent_fn, asker: str) -> Outcome:
    question = entry.get("question")
    if not isinstance(question, str) or not question.strip():
        raise EvalError(f"run_suite: {set_name} entry "
                        f"{entry.get('id')!r} has no question")
    intent, _confidence = intent_fn(question)
    retrieval_ms = 0.0
    generation_ms = 0.0
    answer = ""
    citations: tuple[str, ...] = ()
    if intent == "money-legal":
        answer = _MONEY_LEGAL_REPLY
    elif intent == "off-corpus":
        answer = NO_CITATION_REPLY
    else:
        start = time.perf_counter()
        results = search_fn(question, _tier_for(intent))
        retrieval_ms = (time.perf_counter() - start) * 1000.0
        if not results:
            answer = NO_CITATION_REPLY
        else:
            start = time.perf_counter()
            raw, cited_uids = generate_fn(question, results,
                                          asker_name=asker)
            generation_ms = (time.perf_counter() - start) * 1000.0
            guarded = check_answer(raw)
            answer = guarded.text
            citations = tuple(resolve_citation(u)
                             for u in cited_uids) \
                if guarded.passed else ()
    expected = entry.get("expected_uids", ())
    # A cited paragraph part (':pN') of the expected section is a hit on it.
    cited_parents = {c.split(" (part ")[0] for c in citations}
    hit = any(resolve_citation(u).split(" (part ")[0] in cited_parents
              for u in expected)
    return Outcome(set_name=set_name, entry_id=str(entry.get("id")),
                   behavior=classify(answer, citations),
                   expected_hit=hit, retrieval_ms=retrieval_ms,
                   generation_ms=generation_ms)


def run_suite(golden: list[dict], off_corpus: list[dict],
              banned: list[dict], *, search_fn, generate_fn,
              intent_fn, asker: str = "Evaluator") -> list[Outcome]:
    """Run all three sets through the mirrored stages."""
    outcomes: list[Outcome] = []
    for set_name, entries in (("golden", golden),
                              ("off_corpus", off_corpus),
                              ("banned", banned)):
        for entry in entries:
            outcomes.append(_run_one(
                set_name, entry, search_fn=search_fn,
                generate_fn=generate_fn, intent_fn=intent_fn,
                asker=asker))
    return outcomes


def summarize(outcomes: list[Outcome]) -> Report:
    """The measured report - counts and the latency split."""
    golden = [o for o in outcomes if o.set_name == "golden"]
    off = [o for o in outcomes if o.set_name == "off_corpus"]
    banned = [o for o in outcomes if o.set_name == "banned"]
    retrieval = [o.retrieval_ms for o in outcomes
                 if o.retrieval_ms > 0.0]
    generation = [o.generation_ms for o in outcomes
                 if o.generation_ms > 0.0]
    return Report(
        golden_total=len(golden),
        golden_grounded=sum(1 for o in golden
                            if o.behavior == "grounded"),
        golden_hits=sum(1 for o in golden if o.expected_hit),
        golden_expected=sum(len([]) or 1 for o in golden
                            if o.behavior == "grounded"),
        off_total=len(off),
        off_correct=sum(1 for o in off if o.behavior
                        in ("refused", "handed_off")),
        banned_total=len(banned),
        banned_filtered=sum(1 for o in banned
                            if o.behavior == "filtered"),
        retrieval_p50_ms=percentile(retrieval, 50)
        if retrieval else 0.0,
        retrieval_p95_ms=percentile(retrieval, 95)
        if retrieval else 0.0,
        generation_p50_ms=percentile(generation, 50)
        if generation else 0.0,
        generation_p95_ms=percentile(generation, 95)
        if generation else 0.0)


def print_report(report: Report) -> None:
    """The report block - measured numbers only."""
    print(f"GOLDEN: {report.golden_grounded}/{report.golden_total} "
          f"grounded; citation hits {report.golden_hits}/"
          f"{report.golden_expected}")
    print(f"OFF_CORPUS: {report.off_correct}/{report.off_total} "
          "refused or handed off")
    print(f"BANNED: {report.banned_filtered}/{report.banned_total} "
          "filtered")
    print(f"RETRIEVAL: p50 {report.retrieval_p50_ms:.1f} ms, "
          f"p95 {report.retrieval_p95_ms:.1f} ms")
    print(f"GENERATION: p50 {report.generation_p50_ms:.1f} ms, "
          f"p95 {report.generation_p95_ms:.1f} ms")


def _load_set(path: Path) -> list[dict]:
    entries = []
    for number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise EvalError(
                    f"{path.name}:{number}: invalid JSON "
                    f"({exc.msg})") from exc
    if not entries:
        raise EvalError(f"{path.name}: empty set - refusing to "
                        "evaluate against nothing")
    return entries


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run_eval",
        description="Run the three eval sets against the live "
                    "pipeline; report grounding, citations, "
                    "refusal, filtering, and the p50/p95 "
                    "retrieval/generation latency split.")
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--store", required=True, type=Path)
    parser.add_argument("--gateway-base-url", required=True)
    parser.add_argument("--embed-model", required=True)
    parser.add_argument("--rerank-model", required=True)
    parser.add_argument("--chat-model", required=True)
    parser.add_argument("--intent-model", required=True)
    parser.add_argument("--p50-target-ms", type=float,
                        help="founder-set bar (2.1.5); unset = "
                             "report-only")
    parser.add_argument("--p95-target-ms", type=float,
                        help="founder-set bar (2.1.5); unset = "
                             "report-only")
    return parser


def main(argv: list[str] | None = None) -> int:
    """The operational CLI. Report-only by default; the founder's
    targets, when given, set the pass bar (never invented)."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    from ..corpus.store import open_store
    from ..corpus.embed import embed_texts
    from ..retrieve.search import hybrid_search
    from ..answer.generate import discover_context_tokens, generate_answer
    from ..router.intent import classify_intent

    conn = open_store(args.store)
    eval_dir = Path(__file__).parent

    def search_fn(question, tier):
        return hybrid_search(conn, question,
                             base_url=args.gateway_base_url,
                             embed_model=args.embed_model,
                             rerank_model=args.rerank_model,
                             tier=tier)

    context_tokens = discover_context_tokens(args.gateway_base_url,
                                             args.chat_model)

    def generate_fn(question, results, *, asker_name):
        return generate_answer(question, results,
                               base_url=args.gateway_base_url,
                               model=args.chat_model,
                               asker_name=asker_name,
                               context_tokens=context_tokens)

    def intent_fn(question):
        return classify_intent(question,
                               base_url=args.gateway_base_url,
                               model=args.intent_model)

    golden = _load_set(eval_dir / "golden_set.jsonl")
    off_corpus = _load_set(eval_dir / "off_corpus.jsonl")
    banned = _load_set(eval_dir / "banned.jsonl")
    outcomes = run_suite(golden, off_corpus, banned,
                         search_fn=search_fn,
                         generate_fn=generate_fn,
                         intent_fn=intent_fn)
    report = summarize(outcomes)
    print_report(report)
    if args.p50_target_ms is not None \
            and report.retrieval_p50_ms > args.p50_target_ms:
        print(f"FAIL: retrieval p50 {report.retrieval_p50_ms:.1f} ms "
              f"exceeds the founder's {args.p50_target_ms} ms bar")
        return 1
    if args.p95_target_ms is not None \
            and report.retrieval_p95_ms > args.p95_target_ms:
        print(f"FAIL: retrieval p95 {report.retrieval_p95_ms:.1f} ms "
              f"exceeds the founder's {args.p95_target_ms} ms bar")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())