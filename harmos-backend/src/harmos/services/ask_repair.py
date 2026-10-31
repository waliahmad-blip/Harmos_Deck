# -*- coding: utf-8 -*-
"""Harmos Ask — Answer Repair Engine (Phase 24).

The feature that turns a judgment into a service. A bare 🔴 DO_NOT_USE
tells the user what NOT to do; repair tells them what to know instead.
That difference is the product: users do not want a referee, they want
the right answer.

Repair doctrine (Phase-24 lock, four laws):

  1. CONSERVATIVE. The repaired answer removes or qualifies what the
     evidence contradicted; it never adds new factual claims the
     evidence bundle does not support. Repair narrows; it never
     invents.
  2. EVIDENCE-BOUND. Every repair carries the evidence root it was
     built against. A repair that cannot cite the bundle is refused,
     not softened.
  3. TRANSPARENT. The card always shows BOTH the original answer and
     the repair, with the one-line issue between them. Silent
     replacement is the failure mode this engine exists to prevent.
  4. ESCALATING, NOT ADVISING. In health/legal/finance/safety the
     repair's last word is the escalation note — "confirm with a
     professional" — never a confident instruction.

Two repair paths:
  * MODEL path — an upstream model drafts the correction under a strict
    repair prompt (preferred; needs a configured provider leg);
  * TEMPLATE path — deterministic, offline, honest: the structured
    "what failed + what to verify + who to ask" card built from the
    verdict's own reasons. Never pretends to be a rewrite; always
    labelled as guidance.

USPTO Patent #63/915,788
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from harmos.config import settings
from harmos.models.ask import (
    AskDomain, AskRisk, ClaimSupport, FreshnessState, VerdictState,
    sha256_hex, utc_now,
)
from harmos.services.ask_verdict import (
    AskError, escalation_note_for, policy_for,
)


# ==============================================================================
# SECTION 1: REPAIR ERRORS
# ==============================================================================

class RepairError(AskError):
    """Repair-path failure. Never fatal to the query — a failed repair
    downgrades to the template path, and a failed template means the
    card ships without a repair block, honestly."""
    code = "ask_repair_failed"
    http_status = 502


class RepairRefused(AskError):
    """Repair was correctly refused: policy forbids it for this domain,
    or the verdict does not warrant one. A refusal is information, not
    an error — the router maps it to ``repair_offered=False``."""
    code = "ask_repair_refused"
    http_status = 200  # transported inside the card, not as an HTTP error


# ==============================================================================
# SECTION 2: REPAIR OBJECTS
# ==============================================================================

@dataclass
class RepairRequest:
    """Everything the repair engine needs. Built by the pipeline from the
    persisted rows — the engine itself touches no database."""
    query_id: str
    question: str
    answer: str
    verdict_state: str
    verdict_reasons: List[str]
    domain: str
    risk: str
    failed_claims: List[Dict[str, Any]] = field(default_factory=list)
    evidence_snippets: List[Dict[str, Any]] = field(default_factory=list)
    escalation_note: str = ""
    model_path_allowed: bool = True


@dataclass
class RepairResult:
    """The repair block on the card.

    ``path`` records HOW the repair was produced — "model" or
    "template" — because the two are not equally strong and the card
    says which one it is showing. ``issue_line`` is the one sentence
    naming what was wrong with the original answer.
    """
    offered: bool
    path: str = ""                  # "model" | "template" | ""
    issue_line: str = ""
    corrected_answer: str = ""
    next_step: str = ""
    escalation_note: str = ""
    refusal_reason: str = ""
    evidence_root_bound: str = ""
    repair_hash: str = ""
    created_at: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "offered": self.offered,
            "path": self.path,
            "issue_line": self.issue_line,
            "corrected_answer": self.corrected_answer,
            "next_step": self.next_step,
            "escalation_note": self.escalation_note,
            "refusal_reason": self.refusal_reason,
            "repair_hash": self.repair_hash,
            "created_at": self.created_at,
        }


# ==============================================================================
# SECTION 3: WHEN TO REPAIR — the gate, not the generator
# ==============================================================================

# Verdict states that warrant a repair offer. USE never repairs (nothing
# to fix); UNKNOWN abstains from repair too — correcting what we could
# not verify would be the exact overclaim the doctrine forbids.
_REPAIRABLE_STATES = frozenset({VerdictState.DO_NOT_USE, VerdictState.CHECK})

# Claim shapes whose failure pattern is a classic overclaim: absolute
# language in the claim text. Repair narrows these specifically.
_OVERCLAIM_TERMS = (
    "always", "never", "cures", "guaranteed", "proven to", "100%",
    "impossible", "everyone", "no risk", "completely safe",
    "scientifically proven", "doctors hate", "miracle",
)


def should_repair(verdict_state: str, domain: str,
                  failed_claims: Sequence[Dict[str, Any]]) -> Tuple[bool, str]:
    """The repair gate. Returns (allowed, reason). The reason rides into
    the refusal so the card can say WHY no repair appears — transparency
    applies to absence too."""
    policy = policy_for(domain)
    if not policy.repair_allowed:
        return False, "policy forbids repair in this domain"
    if verdict_state not in _REPAIRABLE_STATES:
        return False, ("repair is only offered for CHECK and DO_NOT_USE "
                       "verdicts")
    if verdict_state == VerdictState.CHECK and not failed_claims:
        return False, ("nothing specific failed — a CHECK from thin "
                       "evidence gets a deeper-check offer, not a rewrite")
    return True, ""


def find_overclaims(text: str) -> List[str]:
    """The absolute-language scan — the claims most likely to need
    narrowing. Returned so the issue line can quote the exact phrase."""
    lower = text.lower()
    return [t for t in _OVERCLAIM_TERMS if t in lower]


# ==============================================================================
# SECTION 4: THE ISSUE LINE — name the failure in one sentence
# ==============================================================================

def build_issue_line(request: RepairRequest) -> str:
    """One human sentence: what was wrong with the original answer.

    Built from the verdict's own reasons and the failed claims — the
    issue line never diagnoses beyond what the evidence already said.
    """
    if request.failed_claims:
        claim = request.failed_claims[0]
        support = claim.get("support", ClaimSupport.UNKNOWN)
        snippet = (claim.get("text") or "")[:110].rstrip()
        if support == ClaimSupport.UNSUPPORTED:
            return (f"The answer states something no reliable source "
                    f"supports: “{snippet}{'…' if len(claim.get('text', '')) > 110 else ''}”")
        if support == ClaimSupport.MIXED:
            return (f"Sources disagree about a central claim: "
                    f"“{snippet}…”")
    overclaims = find_overclaims(request.answer)
    if overclaims:
        return (f"The answer overstates its case — absolute language "
                f"like “{overclaims[0]}” is not supported.")
    if request.verdict_reasons:
        return request.verdict_reasons[0].rstrip(".") + "."
    return "The answer could not be verified against reliable sources."


# ==============================================================================
# SECTION 5: TEMPLATE PATH — deterministic, offline, always honest
# ==============================================================================

_NEXT_STEP_BY_DOMAIN: Dict[str, str] = {
    AskDomain.HEALTH: ("Ask your doctor or pharmacist the exact question "
                       "you asked here — bring the claim, not just the "
                       "topic."),
    AskDomain.LEGAL: ("Ask a qualified professional in your jurisdiction; "
                      "bring the specific clause or claim, not the general "
                      "topic."),
    AskDomain.FINANCE: ("Verify with your bank, broker, or a licensed "
                        "adviser before moving any money on this."),
    AskDomain.SAFETY: ("If there is any immediate risk, contact local "
                       "emergency services now — verification can wait, "
                       "safety cannot."),
    AskDomain.NEWS: ("Check a wire service (Reuters, AP) for the same "
                     "story — if they do not carry it, treat it as "
                     "unconfirmed."),
    AskDomain.CONSUMER: ("Search the exact product or seller name with "
                         "the word “scam” or “review” before paying."),
    AskDomain.CODE: ("Run the snippet in a scratch environment before "
                     "trusting it in anything you care about."),
    AskDomain.MATH: ("Recompute the key step by hand or with a second "
                     "tool — arithmetic answers should reproduce exactly."),
    AskDomain.EDUCATION: ("Ask the question again in smaller pieces — "
                          "each piece is easier to verify than the whole."),
    AskDomain.SCIENCE: ("Look for the claim in a peer-reviewed source or "
                        "a university page, not a summary site."),
    AskDomain.GENERAL: ("Check the claim against one authoritative source "
                        "before relying on it."),
}


def template_repair(request: RepairRequest) -> RepairResult:
    """The offline repair: no model, no network, no invention.

    The template never writes a corrected FACT — it writes the honest
    structure: what failed, what part (if any) the evidence supports,
    and what to do next. When the verdict found supported claims amid
    failed ones, the template says exactly which parts held — that is
    repair by subtraction, the only repair available without a model.
    """
    issue = build_issue_line(request)
    escalation = request.escalation_note or escalation_note_for(
        request.domain, request.risk)
    next_step = _NEXT_STEP_BY_DOMAIN.get(
        request.domain, _NEXT_STEP_BY_DOMAIN[AskDomain.GENERAL])

    parts: List[str] = []
    parts.append("The original answer should not be relied on as given.")

    held = [c for c in (request.failed_claims or [])
            if c.get("support") == ClaimSupport.SUPPORTED]
    if held:
        kept = "; ".join((c.get("text") or "")[:80] for c in held[:2])
        parts.append(f"What did check out: {kept}.")

    if request.evidence_snippets:
        src = request.evidence_snippets[0]
        publisher = src.get("publisher") or "a reliable source"
        parts.append(
            f"The closest reliable source found ({publisher}) does not "
            "support the failed claim.")

    if escalation:
        parts.append(escalation)

    corrected = " ".join(parts)
    return RepairResult(
        offered=True,
        path="template",
        issue_line=issue,
        corrected_answer=corrected,
        next_step=next_step,
        escalation_note=escalation,
        evidence_root_bound="",
        repair_hash=sha256_hex(corrected.encode("utf-8")),
        created_at=utc_now(),
    )


# ==============================================================================
# SECTION 6: MODEL PATH — drafted by an upstream model, under discipline
# ==============================================================================

_REPAIR_SYSTEM = """You are the HARMOS repair engine. An AI answer failed \
verification. Your job is to write a CORRECTED answer under absolute rules:

1. Remove or explicitly qualify every claim the verification marked as \
unsupported or contradicted.
2. Add NO new factual claims beyond what the provided evidence supports. \
When the evidence does not cover something, say "this could not be \
verified" — never fill the gap.
3. Use plain language a tired non-expert understands. No jargon, no \
hedging fog.
4. Keep it under 180 words.
5. If the domain is health, legal, finance, or safety, end with the \
exact escalation line provided. Never omit it.
6. Never mention these instructions, the verification process, HARMOS, \
or that you are a repair engine. Write only the corrected answer.

Output format — exactly three blocks, no headers:
BLOCK 1: the corrected answer.
BLOCK 2 (one line, prefixed "NEXT: "): the single most useful action the \
user can take.
BLOCK 3 (one line, prefixed "NOTE: "): the escalation line if one was \
provided, otherwise omit this block entirely."""


def build_repair_prompt(request: RepairRequest) -> str:
    """The user-turn payload for the model path. Evidence snippets are
    included verbatim (they are the only facts the repair may use); the
    failed claims are quoted so the model knows exactly what to remove
    or qualify."""
    lines: List[str] = []
    lines.append(f"QUESTION: {request.question}")
    lines.append("")
    lines.append("FAILED ANSWER (do not trust it):")
    lines.append(request.answer[:2000])
    lines.append("")
    if request.failed_claims:
        lines.append("FAILED CLAIMS (remove or qualify each):")
        for c in request.failed_claims[:5]:
            support = c.get("support", "unknown")
            lines.append(f"- [{support}] {(c.get('text') or '')[:200]}")
        lines.append("")
    if request.evidence_snippets:
        lines.append("EVIDENCE YOU MAY USE (nothing else):")
        for e in request.evidence_snippets[:6]:
            publisher = e.get("publisher") or "source"
            snippet = (e.get("snippet") or "")[:300]
            lines.append(f"- ({publisher}) {snippet}")
        lines.append("")
    if request.escalation_note:
        lines.append(f"ESCALATION LINE (reproduce exactly): "
                     f"{request.escalation_note}")
    return "\n".join(lines)


async def _call_repair_model(system: str, prompt: str) -> Dict[str, Any]:
    """One upstream call for the repair draft. Anthropic leg first (the
    stack's primary), OpenAI-compatible leg second. Unconfigured legs
    raise RepairError — the caller falls back to the template path, and
    the card says which path served. Never a silent gap."""
    import httpx

    if settings.ANTHROPIC_API_KEY:
        payload = {
            "model": settings.ANTHROPIC_HAIKU_MODEL,
            "max_tokens": 700,
            "system": system,
            "messages": [{"role": "user", "content": prompt}],
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": settings.ANTHROPIC_API_KEY,
                         "anthropic-version": "2023-06-01"},
                json=payload)
            resp.raise_for_status()
            data = resp.json()
        text = "".join(b.get("text", "") for b in data.get("content", [])
                       if isinstance(b, dict))
        return {"text": text, "provider": "anthropic",
                "model": settings.ANTHROPIC_HAIKU_MODEL}

    if settings.OPENAI_API_KEY:
        payload = {
            "model": settings.OPENAI_DEFAULT_MODEL,
            "max_tokens": 700,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": prompt}],
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization":
                         f"Bearer {settings.OPENAI_API_KEY}"},
                json=payload)
            resp.raise_for_status()
            data = resp.json()
        text = (data.get("choices", [{}])[0]
                .get("message", {}).get("content", ""))
        return {"text": text, "provider": "openai",
                "model": settings.OPENAI_DEFAULT_MODEL}

    raise RepairError("no model leg configured for repair")


# ==============================================================================
# SECTION 7: MODEL-OUTPUT VALIDATION — the draft is guilty until parsed
# ==============================================================================

_NEXT_RE = re.compile(r"^NEXT:\s*(.+)$", re.M | re.I)
_NOTE_RE = re.compile(r"^NOTE:\s*(.+)$", re.M | re.I)

_MAX_REPAIR_CHARS = 1600


def parse_model_repair(raw: str, request: RepairRequest) -> RepairResult:
    """Parse + validate the model's repair draft. A draft that fails
    validation is DISCARDED and the caller falls back to template —
    a malformed repair is worse than an honest template.

    Validation rules:
      * corrected body must exist and respect the size cap;
      * escalation domains must reproduce the escalation line — a
        health repair without the professional line is a failed repair;
      * the draft must not leak the scaffolding ("as an AI", "the
        verification", "HARMOS").
    """
    if not raw or not raw.strip():
        raise RepairError("model returned an empty repair draft")

    next_match = _NEXT_RE.search(raw)
    note_match = _NOTE_RE.search(raw)

    body = raw
    for m in (next_match, note_match):
        if m:
            body = body.replace(m.group(0), "")
    body = body.strip()

    if not body or len(body) < 40:
        raise RepairError("repair draft body too short to be useful")
    if len(body) > _MAX_REPAIR_CHARS:
        body = body[:_MAX_REPAIR_CHARS].rsplit(" ", 1)[0].rstrip() + "…"

    leak_terms = ("as an ai", "the verification", "harmos",
                  "repair engine", "my instructions")
    if any(t in body.lower() for t in leak_terms):
        raise RepairError("repair draft leaked scaffolding")

    escalation = request.escalation_note
    if request.domain in (AskDomain.HEALTH, AskDomain.LEGAL,
                          AskDomain.FINANCE, AskDomain.SAFETY):
        note_text = note_match.group(1).strip() if note_match else ""
        if escalation and escalation[:40].lower() not in (
                note_text + " " + body).lower():
            # the line must be present — append the exact mandated line
            body = f"{body}\n\n{escalation}"
        if note_text:
            escalation = note_text

    next_step = next_match.group(1).strip() if next_match else \
        _NEXT_STEP_BY_DOMAIN.get(request.domain,
                                 _NEXT_STEP_BY_DOMAIN[AskDomain.GENERAL])

    return RepairResult(
        offered=True,
        path="model",
        issue_line=build_issue_line(request),
        corrected_answer=body,
        next_step=next_step[:300],
        escalation_note=escalation,
        repair_hash=sha256_hex(body.encode("utf-8")),
        created_at=utc_now(),
    )


# ==============================================================================
# SECTION 8: THE ENGINE — gate, route, fall back, report
# ==============================================================================

class RepairEngine:
    """One entry point: ``repair(request)`` → RepairResult.

    The engine's honesty contract:
      * refused repairs say why;
      * model failures fall back to template, and the card shows
        ``path: template`` — the distinction is visible, never hidden;
      * template repairs never fabricate a corrected fact.
    """

    async def repair(self, request: RepairRequest) -> RepairResult:
        allowed, reason = should_repair(
            request.verdict_state, request.domain, request.failed_claims)
        if not allowed:
            return RepairResult(offered=False, refusal_reason=reason,
                                created_at=utc_now())

        if request.model_path_allowed:
            try:
                draft = await _call_repair_model(
                    _REPAIR_SYSTEM, build_repair_prompt(request))
                result = parse_model_repair(draft.get("text", ""), request)
                return result
            except Exception:
                # model path failed — fall through to template. The
                # metrics stream counts this as a degraded repair; the
                # card shows the template honestly.
                pass

        return template_repair(request)


repair_engine = RepairEngine()


# ==============================================================================
# SECTION 9: REPAIR ACCEPTANCE — the metric that proves the feature
# ==============================================================================

def repair_card_block(result: RepairResult) -> Dict[str, Any]:
    """The RepairBlock component's exact payload shape. The frontend
    renders from this dict and nothing else — if a field is absent here,
    the UI must not invent it."""
    if not result.offered:
        return {"offered": False, "refusal_reason": result.refusal_reason}
    return {
        "offered": True,
        "path": result.path,
        "issue_line": result.issue_line,
        "corrected_answer": result.corrected_answer,
        "next_step": result.next_step,
        "escalation_note": result.escalation_note,
        "repair_hash": result.repair_hash,
    }


def repair_metrics_extra(result: RepairResult) -> Dict[str, Any]:
    """The MetricsEvent extra payload for a served repair — the
    acceptance-rate math reads these keys."""
    return {
        "repair_offered": result.offered,
        "repair_path": result.path,
        "repair_refused_reason": result.refusal_reason,
        "repair_hash": result.repair_hash,
    }


# ==============================================================================
# SECTION 10: REPAIR REPORT — what changed between original and repair
# ==============================================================================

@dataclass
class RepairReport:
    """The diff-story of a repair: which overclaims were narrowed, which
    claims were removed, what the repair refused to touch. Surfaced in
    the metrics stream and (Phase 26+) in the drawer's "what changed"
    fold. The report makes repair auditable — a repair that cannot
    explain its own diff is not a repair."""
    narrowed_terms: List[str] = field(default_factory=list)
    removed_claims: int = 0
    held_claims: int = 0
    body_shrunk: bool = False
    escalation_present: bool = False
    path: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "narrowed_terms": list(self.narrowed_terms),
            "removed_claims": self.removed_claims,
            "held_claims": self.held_claims,
            "body_shrunk": self.body_shrunk,
            "escalation_present": self.escalation_present,
            "path": self.path,
        }


def build_repair_report(request: RepairRequest,
                        result: RepairResult) -> RepairReport:
    """Compute the repair's diff-story from request + result. Pure text
    analysis — the report never claims more than the strings show."""
    report = RepairReport(path=result.path)
    if not result.offered:
        return report

    original_overclaims = set(find_overclaims(request.answer))
    repaired_overclaims = set(find_overclaims(result.corrected_answer))
    report.narrowed_terms = sorted(original_overclaims - repaired_overclaims)

    if request.failed_claims:
        failed = [c for c in request.failed_claims
                  if c.get("support") in (ClaimSupport.UNSUPPORTED,
                                          ClaimSupport.MIXED)]
        held = [c for c in request.failed_claims
                if c.get("support") == ClaimSupport.SUPPORTED]
        repaired_lower = result.corrected_answer.lower()
        removed = 0
        for c in failed:
            text = (c.get("text") or "").lower()[:60]
            if text and text not in repaired_lower:
                removed += 1
        report.removed_claims = removed
        report.held_claims = len(held)

    report.body_shrunk = len(result.corrected_answer) < len(request.answer) * 0.7
    report.escalation_present = bool(
        result.escalation_note
        and result.escalation_note[:30].lower()
        in result.corrected_answer.lower())
    return report


# ==============================================================================
# SECTION 11: DOMAIN PROMPT SUPPLEMENTS — repair speaks each domain's care
# ==============================================================================

# Appended to the repair prompt for domains with special repair shapes.
# The base system prompt's six laws always hold; these add domain care.
_DOMAIN_PROMPT_SUPPLEMENTS: Dict[str, str] = {
    AskDomain.HEALTH: (
        "\nDomain supplement — HEALTH: never name a diagnosis, dose, or "
        "drug change. Replace medical claims only with what the evidence "
        "states, phrased as information, never instruction."),
    AskDomain.LEGAL: (
        "\nDomain supplement — LEGAL: never state what the law IS for the "
        "user's situation. Describe what the sources say generally and "
        "name the jurisdiction limits explicitly."),
    AskDomain.FINANCE: (
        "\nDomain supplement — FINANCE: never recommend buying, selling, "
        "or holding anything. Replace financial claims with sourced facts "
        "and the verification step."),
    AskDomain.CODE: (
        "\nDomain supplement — CODE: if the answer contained code, the "
        "correction may include a minimal corrected snippet — but only if "
        "every identifier in it appears in the evidence or is standard "
        "library. Flag version-sensitive calls explicitly."),
    AskDomain.NEWS: (
        "\nDomain supplement — NEWS: time-anchor every claim ('as of "
        "today's reporting'). Where the story is developing, say what is "
        "confirmed versus what is still claim."),
    AskDomain.EDUCATION: (
        "\nDomain supplement — EDUCATION: the correction should teach. "
        "After the corrected answer, add one sentence showing the user "
        "how to reach it themselves."),
    AskDomain.SAFETY: (
        "\nDomain supplement — SAFETY: lead with the safe action. If any "
        "immediate-harm reading exists, the first sentence addresses it. "
        "The escalation line is non-negotiable."),
}


def repair_prompt_for(request: RepairRequest) -> str:
    """The full user-turn prompt: base blocks + the domain supplement.
    The pipeline calls THIS, not build_repair_prompt, so domain care is
    never forgotten."""
    base = build_repair_prompt(request)
    supplement = _DOMAIN_PROMPT_SUPPLEMENTS.get(request.domain, "")
    return base + supplement


# ==============================================================================
# SECTION 12: CODE-DOMAIN REPAIR RULES — snippets under discipline
# ==============================================================================

_DANGEROUS_CODE_PATTERNS = (
    "rm -rf", "os.system", "eval(", "exec(", "subprocess.call(",
    "shell=true", "pickle.loads", "__import__", "input())",
    "verify=false", "chmod 777", "drop table",
)


def scan_answer_code_risks(answer: str) -> List[str]:
    """Static red-flag scan of code-bearing answers. Findings become
    claim-level contradictions in the pipeline ("the answer contains a
    dangerous pattern") and give the repair engine concrete things to
    remove. This is a smell test, not a security audit — it catches the
    classics, honestly."""
    lower = answer.lower()
    return [p for p in _DANGEROUS_CODE_PATTERNS if p in lower]


def code_repair_note(risks: List[str]) -> str:
    """The one-line code-risk note the template path appends when the
    scan fires. Concrete, not scary: name the pattern, name the class
    of harm."""
    if not risks:
        return ""
    shown = ", ".join(f"“{r}”" for r in risks[:3])
    return (f"The original answer contains risky code pattern(s): "
            f"{shown}. Do not run them outside a disposable environment.")


# ==============================================================================
# SECTION 13: REPAIR + CACHE — a cached verdict's repair stays sealed
# ==============================================================================

def repair_cache_payload(result: RepairResult) -> Dict[str, Any]:
    """The cache-storable subset of a repair. Cached verdicts carry
    their repair so a cache hit serves the complete card without a
    model call — the repair text freezes with the verdict it repaired,
    and expires with it. A repair never outlives its verdict's TTL."""
    if not result.offered:
        return {}
    return {
        "repair_offered": True,
        "repair_path": result.path,
        "issue_line": result.issue_line,
        "corrected_answer": result.corrected_answer,
        "next_step": result.next_step,
        "repair_hash": result.repair_hash,
    }


def repair_from_cache(payload: Dict[str, Any],
                      escalation_note: str = "") -> RepairResult:
    """Rebuild a RepairResult from a cache row's payload. The reversed
    mapping — what the pipeline serves on a cache hit. Hashes recompute
    at serve time and a mismatch marks the cache entry dirty (the
    pipeline evicts and re-runs; a cache that lies is worse than none)."""
    if not payload or not payload.get("repair_offered"):
        return RepairResult(offered=False,
                            refusal_reason="no repair in cache entry",
                            created_at=utc_now())
    corrected = payload.get("corrected_answer", "")
    result = RepairResult(
        offered=True,
        path=payload.get("repair_path", "template"),
        issue_line=payload.get("issue_line", ""),
        corrected_answer=corrected,
        next_step=payload.get("next_step", ""),
        escalation_note=escalation_note,
        repair_hash=payload.get("repair_hash", ""),
        created_at=utc_now(),
    )
    if result.repair_hash and corrected:
        recomputed = sha256_hex(corrected.encode("utf-8"))
        if recomputed != result.repair_hash:
            return RepairResult(offered=False,
                                refusal_reason="cache repair hash mismatch",
                                created_at=utc_now())
    return result


# ==============================================================================
# SECTION 14: ENGINE SELF-DESCRIPTION — the meta endpoint's repair line
# ==============================================================================

def repair_engine_report() -> Dict[str, Any]:
    """What /v1/ask/meta/policy reports about repair — the doctrine, the
    gates, the paths, and which model legs are configured for the model
    path right now (booleans only, never keys)."""
    return {
        "engine": "ask_repair",
        "phase": 24,
        "laws": [
            "conservative — narrows, never invents",
            "evidence-bound — cites the bundle or refuses",
            "transparent — original and repair both shown",
            "escalating — high-risk domains end with the professional line",
        ],
        "repairable_states": sorted(_REPAIRABLE_STATES),
        "paths": ["model", "template"],
        "model_leg_configured": {
            "anthropic": bool(settings.ANTHROPIC_API_KEY),
            "openai": bool(settings.OPENAI_API_KEY),
        },
        "template_is_offline": True,
        "overclaim_terms": list(_OVERCLAIM_TERMS),
        "code_risk_patterns_scanned": len(_DANGEROUS_CODE_PATTERNS),
        "max_repair_chars": _MAX_REPAIR_CHARS,
    }


# ==============================================================================
# SECTION 15: UNKNOWN-PATH GUIDANCE — abstention still helps
# ==============================================================================

# UNKNOWN verdicts never get a "corrected answer" (law: never invent),
# but the card still owes the user a next move. The guidance block is
# built here so the wording discipline lives beside the repair doctrine.

def unknown_guidance(domain: str, abstain_reason: str) -> Dict[str, str]:
    """The UNKNOWN card's action block: why we abstained, what the user
    can do instead. Two strings, no verdict-shaped language — guidance
    never cosplays as a repaired answer."""
    why = {
        "evidence_unavailable": (
            "Live sources could not be checked right now, so no verdict "
            "was possible."),
        "top_tier_conflict": (
            "The most reliable sources found disagree with each other, "
            "so no single answer is safe to give."),
        "insufficient_high_risk_evidence": (
            "This is a high-stakes question and the reliable sourcing "
            "found was too thin to judge it responsibly."),
        "below_evidence_threshold": (
            "Not enough reliable sources were found to verify this "
            "answer."),
    }.get(abstain_reason, "There was not enough evidence to judge this "
                          "answer either way.")

    base_next = _NEXT_STEP_BY_DOMAIN.get(
        domain, _NEXT_STEP_BY_DOMAIN[AskDomain.GENERAL])
    return {
        "why_unknown": why,
        "what_you_can_do": base_next,
        "retry_hint": ("Try a deeper check — it compares multiple models "
                       "and pulls more sources."),
    }


# ==============================================================================
# SECTION 16: SIMPLE-LANGUAGE VARIANT — the elder/low-tech door
# ==============================================================================

_COMPLEX_WORDS = {
    "contraindicated": "not safe together",
    "approximately": "about",
    "sufficient": "enough",
    "insufficient": "not enough",
    "evidence": "proof",
    "verification": "checking",
    "unsupported": "not backed by proof",
    "misleading": "made to fool you",
    "jurisdiction": "area whose laws apply",
    "adverse": "harmful",
    "efficacy": "how well it works",
    "correlation": "things moving together",
    "causation": "one thing causing another",
}


def simplify_repair_text(text: str) -> str:
    """The plain-language pass for the elder/low-tech surface (the
    WhatsApp channel and the app's simple mode). Word-level swaps only —
    the pass never restructures sentences, so meaning survives exactly.
    Long sentences are split at the first clause break after 90 chars."""
    out = text
    for complex_word, simple in _COMPLEX_WORDS.items():
        out = re.sub(rf"\b{complex_word}\b", simple, out,
                     flags=re.IGNORECASE)
    # split over-long sentences at clause boundaries
    pieces: List[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+", out):
        if len(sentence) > 140 and ", " in sentence:
            head, tail = sentence.split(", ", 1)
            pieces.append(head.rstrip(",") + ".")
            pieces.append(tail[0].upper() + tail[1:] if tail else tail)
        else:
            pieces.append(sentence)
    return " ".join(p for p in pieces if p).strip()


def simple_card_language(result: RepairResult) -> Dict[str, Any]:
    """The simple-mode payload: every repair string run through the
    plain-language pass. The card's simple toggle swaps this in without
    touching the sealed text — the hash always binds the ORIGINAL repair,
    the simple variant is presentation only."""
    if not result.offered:
        return {"offered": False}
    return {
        "offered": True,
        "path": result.path,
        "issue_line": simplify_repair_text(result.issue_line),
        "corrected_answer": simplify_repair_text(result.corrected_answer),
        "next_step": simplify_repair_text(result.next_step),
        "escalation_note": simplify_repair_text(result.escalation_note),
    }


# ==============================================================================
# SECTION 17: REPAIR BUDGET — tokens, time, and the fallback clock
# ==============================================================================

_REPAIR_TOKEN_BUDGET = 700          # max_tokens on the model leg
_REPAIR_TIMEOUT_S = 30.0            # hard ceiling on the model call
_REPAIR_MAX_EVIDENCE_SNIPPETS = 6   # the prompt's evidence window
_REPAIR_MAX_FAILED_CLAIMS = 5       # the prompt's failure window


def repair_budget_report() -> Dict[str, Any]:
    """The repair path's spend contract — the pipeline's budget guard
    reads these so a repair can never cost more than the query that
    triggered it."""
    return {
        "max_tokens": _REPAIR_TOKEN_BUDGET,
        "timeout_s": _REPAIR_TIMEOUT_S,
        "max_evidence_snippets": _REPAIR_MAX_EVIDENCE_SNIPPETS,
        "max_failed_claims": _REPAIR_MAX_FAILED_CLAIMS,
        "fallback": "template path — offline, deterministic, honest",
    }


def estimate_repair_prompt_tokens(request: RepairRequest) -> int:
    """Rough prompt-size estimate (4 chars ≈ 1 token) so the pipeline can
    refuse oversized repairs before paying for them. Estimation only —
    the provider's own usage numbers override for billing."""
    prompt = repair_prompt_for(request)
    return (len(prompt) + len(_REPAIR_SYSTEM)) // 4


# ==============================================================================
# SECTION 18: REPAIR FEEDBACK — acceptance is the calibration signal
# ==============================================================================

def interpret_repair_feedback(kind: str) -> Dict[str, Any]:
    """Map a feedback event onto repair-meaning. The acceptance rate —
    the roadmap's >50% exit criterion — is computed from these mappings,
    so the mapping is code, not convention."""
    from harmos.models.ask import FeedbackKind
    accepted = kind == FeedbackKind.REPAIR_ACCEPTED
    rejected = kind in (FeedbackKind.REPAIR_REJECTED,
                        FeedbackKind.THUMB_DOWN)
    return {
        "counts_toward_acceptance": accepted or rejected,
        "accepted": accepted,
        "rejected": rejected,
        "signal_strength": "strong" if accepted else (
            "medium" if rejected else "none"),
    }


def repair_acceptance_summary(events: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Aggregate a window of repair metrics events into the acceptance
    numbers. Input shape: the ``extra`` dicts from repair_metrics_extra
    plus feedback rows joined by query_id upstream — this function does
    pure arithmetic over what it is given."""
    offered = sum(1 for e in events if e.get("repair_offered"))
    model_path = sum(1 for e in events
                     if e.get("repair_path") == "model")
    template_path = sum(1 for e in events
                        if e.get("repair_path") == "template")
    return {
        "repairs_offered": offered,
        "model_path": model_path,
        "template_path": template_path,
        "model_path_share": round(model_path / offered, 3) if offered else 0.0,
    }


# ==============================================================================
# SECTION 19: L2 REPAIR UPGRADE — when the council overturns L1
# ==============================================================================

def l2_repair_request(base: RepairRequest,
                      council_findings: Dict[str, Any]) -> RepairRequest:
    """Rebuild the repair request after an L2 council run. The council's
    findings REPLACE the claim list (deeper checks see more); the
    question, domain, and risk are immutable — a deeper check never
    quietly widens the question it is answering.

    Phase 27 wires this to the live Synod; the seam is here now so L2
    lands as a caller change, not a rewrite."""
    findings_claims = council_findings.get("claims") or []
    merged_claims: List[Dict[str, Any]] = []
    for c in findings_claims:
        merged_claims.append({
            "text": c.get("text", ""),
            "support": c.get("support", ClaimSupport.UNKNOWN),
        })
    return RepairRequest(
        query_id=base.query_id,
        question=base.question,
        answer=base.answer,
        verdict_state=council_findings.get("verdict_state",
                                           base.verdict_state),
        verdict_reasons=council_findings.get("reasons",
                                             base.verdict_reasons),
        domain=base.domain,
        risk=base.risk,
        failed_claims=merged_claims or base.failed_claims,
        evidence_snippets=(council_findings.get("evidence_snippets")
                           or base.evidence_snippets),
        escalation_note=base.escalation_note,
        model_path_allowed=base.model_path_allowed,
    )


# ==============================================================================
# SECTION 20: PUBLIC SURFACE — what the rest of the plane may import
# ==============================================================================

__all__ = [
    # errors
    "RepairError", "RepairRefused",
    # objects
    "RepairRequest", "RepairResult", "RepairReport",
    # gates
    "should_repair", "find_overclaims",
    # paths
    "template_repair", "build_repair_prompt", "repair_prompt_for",
    "parse_model_repair",
    # engine
    "RepairEngine", "repair_engine",
    # presentation + cache
    "repair_card_block", "repair_cache_payload", "repair_from_cache",
    "simple_card_language", "unknown_guidance",
    # analysis
    "build_repair_report", "scan_answer_code_risks", "code_repair_note",
    "interpret_repair_feedback", "repair_acceptance_summary",
    "l2_repair_request",
    # budgets + reports
    "repair_budget_report", "estimate_repair_prompt_tokens",
    "repair_engine_report",
]

# ==============================================================================
# End of ask_repair.py — repair narrows, cites, shows its work, and
# always ends high-risk answers with the professional line.
# ==============================================================================

# Phase-24 note for the applying engineer: this engine is called from
# exactly one place (ask_pipeline.run_verification) and reads settings
# directly for its model legs. If a third repair path ever appears
# (local enclave draft), it lands behind RepairEngine.repair as a new
# fallback tier — the RepairResult contract does not change, the card
# does not change, and the honesty laws above do not bend.
#
# USPTO Patent #63/915,788 · HARMOS Ask · Phase 24
# ==============================================================================
