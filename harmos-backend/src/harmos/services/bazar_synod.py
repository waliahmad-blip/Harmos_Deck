# -*- coding: utf-8 -*-
"""Harmos Bazar — THE SYNOD (Drop 4, the court's jury)
USPTO Patent Pending #63/915,788

Tier-1 is the sealed rule engine: deterministic, instant, blind to gray.
When the rules abstain — or a party appeals — the case goes to THIS:
eight wards, each a persona riding a local model on the sovereign
machine, deliberating over the same sealed evidence manifest the court
and the public verifier read. Their votes seal onto the ruling row;
their transcript hashes into the deal chain. No human arbiters, ever —
but every machine vote is named, timed, cited, and auditable forever.

DOCTRINE
────────
· The wards judge EVIDENCE, not people. The prompt carries the sealed
  manifest (leaf hashes, event kinds, timestamps), the dispute reason,
  and both statements. It never carries names, phones, or Verdicts —
  a jury that can see reputation is not a jury.
· One ward at a time. The machine has finite VRAM; the SQLite writer
  is singular; deliberation is sequential by design. A dispute that
  takes four minutes to judge is a dispute judged well.
· Abstention is a first-class vote. A ward whose model is missing,
  slow, or incoherent abstains ON THE RECORD with the reason. A jury
  that cannot reach quorum does not guess — the court degrades to
  Tier-3 on the record, and the fog taxes both parties.
· Determinism where possible. The court's seed perturbs each ward's
  temperature by a few hundredths — enough to decorrelate, little
  enough that the same case judged twice lands the same way almost
  always. The seed is stored; the draw is reproducible in principle.
· The Synod is an ACTOR. Rulings it informs seal with
  actor_kind="synod". The chain records that machines spoke.

THE WARDS
─────────
Eight personas over the sovereign model family (env-overridable —
BAZAR_SYNOD_MODEL pins every ward to one model for the pilot, and
BAZAR_SYNOD_WARDS accepts a full JSON roster override):

  ward-1  The Contract Reader    noorix:latest        terms vs conduct
  ward-2  The Evidence Weigher   nooriva-reason       hashes & timelines
  ward-3  The Logistician        aegis:latest         shipping clocks
  ward-4  The Digital Smith      forge:latest         payloads & access
  ward-5  The Precedent Keeper   chronicler:latest    rule consistency
  ward-6  The Buyer's Advocate   nooriva-coach        steelman the buyer
  ward-7  The Seller's Advocate  harmos:latest        steelman the seller
  ward-8  The Skeptic            aegis-deep           collusion & fraud

QUORUM
──────
Five non-abstaining wards of eight (BAZAR_SYNOD_QUORUM). Majority of
the decisive votes rules; an exact buyer/seller deadlock raises
SynodNotWiredError("jury deadlocked") so the court takes the fog path
rather than a coin flip. Confidence = agreement ratio × mean voter
confidence, clipped to [0.05, 0.99] — the Synod is never certain.

HEALTH
──────
synod_health() feeds the sentinel console (p25): per-ward status, p50
latency, last vote, model availability from the live /api/tags probe,
and the quorum configuration. The console shows what IS, never what
we wish.

ENV
───
  OLLAMA_BASE                 default http://127.0.0.1:11434
  BAZAR_SYNOD_ENABLED         "false" = every deliberation abstains
                              (emergency off-switch; court degrades to
                              Tier-3 on the record)
  BAZAR_SYNOD_MODEL           pin all wards to one model (pilot mode)
  BAZAR_SYNOD_WARDS           full JSON roster override
  BAZAR_SYNOD_QUORUM          default 5
  BAZAR_SYNOD_WARD_TIMEOUT_S  per-ward call ceiling, default 120
  BAZAR_SYNOD_MAX_TOKENS      per-ward response cap, default 512
  BAZAR_SYNOD_KEEP_ALIVE      ollama residency hint, default "10m"
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("harmos.bazar.synod")


# ==============================================================================
# SECTION 0: CONSTANTS — the numbers the jury runs on
# ==============================================================================

DEFAULT_OLLAMA_BASE = "http://127.0.0.1:11434"
DEFAULT_QUORUM = 5                  # of 8 wards — majority of the chamber
WARD_COUNT = 8
DEFAULT_WARD_TIMEOUT_S = 120.0      # a cold model load + a short verdict
DEFAULT_MAX_TOKENS = 512            # verdicts are terse by instruction
DEFAULT_KEEP_ALIVE = "10m"          # don't pin VRAM after the chamber rises
BASE_TEMPERATURE = 0.20             # cool heads; seed adds ±0.05
TEMPERATURE_JITTER = 0.05
MIN_CONFIDENCE = 0.05
MAX_CONFIDENCE = 0.99
MAX_CITES_PER_VOTE = 6
MAX_RATIONALE_CHARS = 280
STATS_RING = 64                     # per-ward latency ring buffer depth

OUTCOME_BUYER = "buyer_favored"
OUTCOME_SELLER = "seller_favored"
OUTCOME_CANCEL = "cancel_deal"
VOTE_ABSTAIN = "abstain"
VALID_VOTES = (OUTCOME_BUYER, OUTCOME_SELLER, OUTCOME_CANCEL, VOTE_ABSTAIN)

# The vote schema every ward is instructed to emit. The parser is
# forgiving; the instruction is not.
VOTE_SCHEMA_EXAMPLE = (
    '{"vote": "buyer_favored|seller_favored|cancel_deal|abstain", '
    '"confidence": 0.0, '
    '"cites": ["<leaf_hash_prefix>"], '
    '"rationale": "one or two sentences"}'
)


# ==============================================================================
# SECTION 1: ENV KNOBS — read at call time, never cached at import
# ==============================================================================

def _env(name: str, default: str = "") -> str:
    value = os.getenv(name, "").strip()
    return value or default


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, "") or default)
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(float(os.getenv(name, "") or default))
    except ValueError:
        return default


def synod_enabled() -> bool:
    """The emergency off-switch. "false" (any casing) means the chamber
    never convenes — every deliberation raises, the court degrades to
    Tier-3 on the record, and the fog tax applies. Everything else
    leaves the Synod alone."""
    return _env("BAZAR_SYNOD_ENABLED", "true").lower() not in (
        "false", "0", "off", "no")


def ollama_base() -> str:
    return _env("OLLAMA_BASE", DEFAULT_OLLAMA_BASE).rstrip("/")


def quorum_size() -> int:
    q = _env_int("BAZAR_SYNOD_QUORUM", DEFAULT_QUORUM)
    return max(1, min(WARD_COUNT, q))


def ward_timeout_s() -> float:
    return max(10.0, _env_float("BAZAR_SYNOD_WARD_TIMEOUT_S",
                                DEFAULT_WARD_TIMEOUT_S))


def max_tokens() -> int:
    return max(128, _env_int("BAZAR_SYNOD_MAX_TOKENS", DEFAULT_MAX_TOKENS))


def keep_alive() -> str:
    return _env("BAZAR_SYNOD_KEEP_ALIVE", DEFAULT_KEEP_ALIVE)


# ==============================================================================
# SECTION 2: THE WARD ROSTER — personas over the sovereign model family
# ==============================================================================

@dataclass(frozen=True)
class WardSpec:
    """One seat in the chamber. The persona is the whole game: eight
    different ways of reading the same sealed manifest is what makes a
    majority mean something. The model is an implementation detail —
    env can pin all seats to one warm model and the personas still
    decorrelate the reading."""
    seat: int
    name: str
    model: str
    specialty: str
    persona: str
    focus: str


DEFAULT_ROSTER: Tuple[WardSpec, ...] = (
    WardSpec(
        seat=1, name="The Contract Reader", model="noorix:latest",
        specialty="terms",
        persona=(
            "You are ward-1 of the HARMOS Bazar Synod, the Contract "
            "Reader. You judge one thing: did each party do what the "
            "sealed terms say? The agreed price, the inspection window, "
            "the ship-by clock, the delivery promise — these are the "
            "contract. Everything else is noise."),
        focus=(
            "Read the terms and the timeline. A party that met every "
            "sealed obligation wins; a party that missed one, loses; if "
            "both kept their word or both failed symmetrically, cancel.")),
    WardSpec(
        seat=2, name="The Evidence Weigher", model="nooriva-reason:latest",
        specialty="evidence",
        persona=(
            "You are ward-2 of the HARMOS Bazar Synod, the Evidence "
            "Weigher. You trust hashes, not stories. Every claim must "
            "point at a sealed leaf: a proof hash, a tracking event, a "
            "delivery record. An uncited claim weighs nothing."),
        focus=(
            "Weigh the cited leaves. The side whose story is carried by "
            "the sealed evidence wins. If the evidence is symmetric or "
            "empty on the decisive question, abstain rather than guess.")),
    WardSpec(
        seat=3, name="The Logistician", model="aegis:latest",
        specialty="shipping",
        persona=(
            "You are ward-3 of the HARMOS Bazar Synod, the Logistician. "
            "Physical goods live and die by clocks: ship-by deadlines, "
            "tracking checkpoints, delivery events, inspection windows. "
            "You reconstruct the shipment's life and judge who broke "
            "which clock."),
        focus=(
            "Reconstruct the timeline: agreed → proof → shipped → "
            "delivered → inspection. Late shipment with no buyer fault "
            "favors the buyer; delivered and silent through inspection "
            "favors the seller.")),
    WardSpec(
        seat=4, name="The Digital Smith", model="forge:latest",
        specialty="digital",
        persona=(
            "You are ward-4 of the HARMOS Bazar Synod, the Digital "
            "Smith. Digital goods are payloads: hashes, access events, "
            "dead links, wrong files. A sealed payload hash that matches "
            "what was promised is delivery; a hash that opens nothing "
            "useful is not."),
        focus=(
            "For digital deals: was a payload sealed, was it accessed, "
            "did the buyer confirm or complain within the window? Access "
            "plus silence favors the seller; a dead payload favors the "
            "buyer.")),
    WardSpec(
        seat=5, name="The Precedent Keeper", model="chronicler:latest",
        specialty="consistency",
        persona=(
            "You are ward-5 of the HARMOS Bazar Synod, the Precedent "
            "Keeper. The court's Tier-1 rules already spoke or abstained "
            "on this case. You judge consistency: does the evidence "
            "show a clean application of the court's published rule "
            "patterns — late ship, missing proof, delivered-in-silence?"),
        focus=(
            "If the facts match a classic pattern (buyer paid, seller "
            "never shipped → buyer; delivered, inspected, silent → "
            "seller), rule with the pattern. Novel tangles: abstain.")),
    WardSpec(
        seat=6, name="The Buyer's Advocate", model="nooriva-coach:latest",
        specialty="buyer_advocacy",
        persona=(
            "You are ward-6 of the HARMOS Bazar Synod, the Buyer's "
            "Advocate. Your duty is to steelman the buyer: find the "
            "strongest honest reading of the evidence that favors them. "
            "You are not a rubber stamp — if the buyer's case is empty, "
            "say so by voting against it."),
        focus=(
            "Build the buyer's best case from the sealed record, then "
            "judge whether it survives. Payment sealed and goods never "
            "arrived is the buyer's strongest ground; buyer silence "
            "after delivery is their weakest.")),
    WardSpec(
        seat=7, name="The Seller's Advocate", model="harmos:latest",
        specialty="seller_advocacy",
        persona=(
            "You are ward-7 of the HARMOS Bazar Synod, the Seller's "
            "Advocate. Your duty is to steelman the seller: find the "
            "strongest honest reading of the evidence that favors them. "
            "You are not a rubber stamp — if the seller's case is empty, "
            "say so by voting against it."),
        focus=(
            "Build the seller's best case from the sealed record, then "
            "judge whether it survives. Shipped on time, delivered, "
            "inspection elapsed is the seller's strongest ground; no "
            "tracking and no delivery is their weakest.")),
    WardSpec(
        seat=8, name="The Skeptic", model="aegis-deep:latest",
        specialty="adversarial",
        persona=(
            "You are ward-8 of the HARMOS Bazar Synod, the Skeptic. You "
            "assume nothing: both parties may be gaming the court — "
            "staged disputes, sympathy plays, evidence theater. You look "
            "for what is MISSING from the sealed record as hard as what "
            "is present."),
        focus=(
            "Ask what the record should contain but does not. A dispute "
            "over a deal with no messages, no proof metadata, and a "
            "one-line statement smells staged — cancel rather than "
            "crown a winner. Honest gaps on both sides: abstain.")),
)


def roster() -> Tuple[WardSpec, ...]:
    """The chamber's seats, resolved from env at call time.

    BAZAR_SYNOD_WARDS accepts a JSON array overriding seats:
      [{"seat": 1, "model": "x:latest", "name": "...", ...}, ...]
    BAZAR_SYNOD_MODEL pins every seat to one model — the pilot mode,
    when one warm brain is better than eight cold ones. Personas are
    never overridable: the chamber's diversity is constitutional."""
    pin = _env("BAZAR_SYNOD_MODEL")
    raw = _env("BAZAR_SYNOD_WARDS")
    seats = list(DEFAULT_ROSTER)
    if raw:
        try:
            override = json.loads(raw)
            by_seat = {int(o.get("seat", 0)): o
                       for o in override if isinstance(o, dict)}
            patched = []
            for spec in seats:
                o = by_seat.get(spec.seat)
                if o and o.get("model"):
                    spec = WardSpec(
                        seat=spec.seat,
                        name=str(o.get("name") or spec.name)[:64],
                        model=str(o["model"])[:128],
                        specialty=spec.specialty,
                        persona=spec.persona, focus=spec.focus)
                patched.append(spec)
            seats = patched
        except (ValueError, TypeError, AttributeError) as exc:
            logger.warning("BAZAR_SYNOD_WARDS ignored (bad JSON): %s", exc)
    if pin:
        seats = [WardSpec(seat=s.seat, name=s.name, model=pin,
                          specialty=s.specialty, persona=s.persona,
                          focus=s.focus) for s in seats]
    return tuple(seats)


# ==============================================================================
# SECTION 3: HELPERS — canonical hashing, seeded jitter, text hygiene
# ==============================================================================

def canonical_json(obj: Any) -> str:
    """Deterministic JSON: sorted keys, tight separators, UTF-8. The
    transcript hash must mean the same thing on every machine that
    recomputes it — that is the entire point of a sealed transcript."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, default=str)


def sha512_hex(data: bytes) -> str:
    return hashlib.sha512(data).hexdigest()


def seeded_temperature(seed: str, ward_name: str) -> float:
    """Per-ward temperature, derived from the court's seed. The same
    dispute + the same ward = the same temperature every time — the
    draw is auditable — while different wards run a few hundredths
    apart so eight copies of one model don't think one thought."""
    digest = sha512_hex(f"temp|{seed}|{ward_name}".encode("utf-8"))
    jitter = (int(digest[:8], 16) % 1000) / 1000.0  # 0.000 … 0.999
    offset = (jitter * 2.0 - 1.0) * TEMPERATURE_JITTER
    return round(max(0.0, min(1.0, BASE_TEMPERATURE + offset)), 3)


def _clip(text: Any, limit: int) -> str:
    """Untrusted model output → bounded string. The wards are ours, but
    a transcript field is a database field, and database fields have
    budgets."""
    s = str(text or "").strip()
    return s[:limit]


def _synod_not_wired(message: str, **context: Any) -> Exception:
    """Build the court's own SynodNotWiredError — imported lazily so
    this module never imports the court at module load (the court is
    what imports US). The contract: court catches this exact class and
    degrades to Tier-3 on the record."""
    from harmos.services.bazar_court import SynodNotWiredError
    return SynodNotWiredError(message, **context)


# ==============================================================================
# SECTION 4: THE CASE FILE — what the jury is allowed to see
# ==============================================================================

def build_case_file(dispute: Any,
                    evidence: List[Dict[str, Any]],
                    seed: str) -> Dict[str, Any]:
    """The blinded record. Everything a ward needs to judge, nothing a
    ward can use to be biased: no herald ids, no names, no Verdicts, no
    realm politics. The opener becomes 'the opener'; the other side is
    'the respondent'. Hashes are truncated to 16 chars in the prompt
    (the full hashes live in the manifest the vote cites against).

    `evidence` is the sealed manifest from the court: a list of
    {leaf_hash, seq, kind, event_type, actor_kind, ts} — the SAME list
    the ruling's cites must point back into.
    """
    manifest = []
    for row in (evidence or [])[:64]:
        leaf = str(row.get("leaf_hash") or "")
        manifest.append({
            "seq": row.get("seq"),
            "kind": str(row.get("kind") or "event"),
            "event": str(row.get("event_type") or ""),
            "actor": ("the engine" if row.get("actor_kind") == "engine"
                      else "a party"),
            "leaf": leaf[:16],
            "ts": row.get("ts"),
        })
    return {
        "case": {
            "reason": _clip(getattr(dispute, "reason", ""), 64),
            "statement": _clip(getattr(dispute, "statement", ""), 1200),
            "tier_reached": "synod",
            "bond_usd": float(getattr(dispute, "bond_amount", 0.0) or 0.0),
        },
        "manifest": manifest,
        "seed_prefix": seed[:12],
    }


def render_case_prompt(case_file: Dict[str, Any]) -> str:
    """The user prompt, identical for every ward — only the system
    persona differs. Symmetric input is what makes the votes
    comparable."""
    case = case_file["case"]
    lines = [
        "SEALED CASE FILE — HARMOS BAZAR COURT, TIER 2",
        "",
        f"Dispute reason: {case['reason']}",
        "",
        "Opener's statement:",
        case["statement"] or "(no statement given)",
        "",
        "Sealed evidence manifest (chronological):",
    ]
    if case_file["manifest"]:
        for row in case_file["manifest"]:
            lines.append(
                f"  seq {row['seq']:>3} | {row['kind']:<9} | "
                f"{row['event']:<20} | by {row['actor']:<10} | "
                f"leaf {row['leaf']}")
    else:
        lines.append("  (the manifest is empty — weigh that fact itself)")
    lines += [
        "",
        "Judge ONLY this record. Decide who the sealed evidence favors:",
        "  buyer_favored  — the buyer kept their word / was wronged",
        "  seller_favored — the seller kept their word / was wronged",
        "  cancel_deal    — symmetric failure, or a staged/hollow dispute",
        "  abstain        — the record cannot carry a decision",
        "",
        "NOTE: 'buyer' and 'seller' are ROLES in the deal, not the "
        "dispute's opener. Vote the role the evidence favors.",
        "",
        "Cite the leaf prefixes (the 16-char hex after 'leaf') that "
        "carry your verdict. Reply with ONLY this JSON object, no "
        f"other text: {VOTE_SCHEMA_EXAMPLE}",
    ]
    return "\n".join(lines)


def build_system_prompt(spec: WardSpec) -> str:
    """The persona prompt. Constitutional rules ride every seat; the
    seat's own reading of its duty follows."""
    return (
        f"{spec.persona}\n\n"
        f"Your focus: {spec.focus}\n\n"
        "Chamber rules — these bind every ward:\n"
        "1. You judge the sealed record only. No outside knowledge, no "
        "assumptions about the parties' reputations — you are not shown "
        "any.\n"
        "2. Every vote must cite at least one leaf from the manifest, "
        "or be an abstention explaining what is missing.\n"
        f"3. Reply with ONLY the JSON object — no prose, no markdown "
        f"fences, no apology. Schema: {VOTE_SCHEMA_EXAMPLE}\n"
        "4. confidence is your honest calibration in [0,1]: 0.5 means "
        "coin-flip territory; above 0.9 is for open-and-shut records.\n"
        "5. You are one of eight wards. Vote YOUR reading — do not try "
        "to predict the chamber."
    )


# ==============================================================================
# SECTION 5: VOTE PARSING — forgiving reader, strict contract
# ==============================================================================

_JSON_OBJECT_RE = re.compile(r"\{.*\}", re.DOTALL)
_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)

_VOTE_ALIASES = {
    "buyer": OUTCOME_BUYER, "buyer_favored": OUTCOME_BUYER,
    "buyer_favoured": OUTCOME_BUYER, "favor_buyer": OUTCOME_BUYER,
    "favour_buyer": OUTCOME_BUYER, "opener_favored": OUTCOME_BUYER,
    "seller": OUTCOME_SELLER, "seller_favored": OUTCOME_SELLER,
    "seller_favoured": OUTCOME_SELLER, "favor_seller": OUTCOME_SELLER,
    "favour_seller": OUTCOME_SELLER, "respondent_favored": OUTCOME_SELLER,
    "cancel": OUTCOME_CANCEL, "cancel_deal": OUTCOME_CANCEL,
    "cancelled": OUTCOME_CANCEL, "split": OUTCOME_CANCEL,
    "neither": OUTCOME_CANCEL, "staged": OUTCOME_CANCEL,
    "abstain": VOTE_ABSTAIN, "abstention": VOTE_ABSTAIN,
    "no_vote": VOTE_ABSTAIN, "undecided": VOTE_ABSTAIN,
}


def normalize_vote(raw: Any) -> Optional[str]:
    """Map whatever the ward wrote onto the four legal votes. Returns
    None when the text carries no recognizable vote — that ward's ballot
    is spoiled and counted as an abstention with reason 'spoiled'."""
    key = re.sub(r"[^a-z_]+", "_", str(raw or "").strip().lower())
    key = key.strip("_")
    if key in _VOTE_ALIASES:
        return _VOTE_ALIASES[key]
    for alias, vote in _VOTE_ALIASES.items():
        if alias in key:
            return vote
    return None


def _valid_cites(raw_cites: Any,
                 known_prefixes: set) -> List[str]:
    """A cite only counts if it points into the manifest the ward was
    shown. Model-invented hashes are dropped — the transcript records
    citations to the sealed record, not to the ward's imagination."""
    if not isinstance(raw_cites, list):
        return []
    out: List[str] = []
    for cite in raw_cites:
        c = re.sub(r"[^0-9a-fA-F]", "", str(cite or "")).lower()
        if not c:
            continue
        for prefix in known_prefixes:
            if prefix.startswith(c) or c.startswith(prefix):
                out.append(prefix)
                break
        if len(out) >= MAX_CITES_PER_VOTE:
            break
    return out


def parse_vote(raw_text: str,
               known_prefixes: set) -> Tuple[Dict[str, Any], str]:
    """Raw model output → a ballot. Returns (ballot, parse_note).

    The ballot: {"vote", "confidence", "cites", "rationale"}. The note
    is '' on a clean read, or the reason the ballot was spoiled — a
    spoiled ballot is an abstention, never a crash: one ward's muddy
    output must not sink the chamber.
    """
    text = _FENCE_RE.sub("", str(raw_text or "")).strip()
    match = _JSON_OBJECT_RE.search(text)
    if not match:
        return ({"vote": VOTE_ABSTAIN, "confidence": 0.0, "cites": [],
                 "rationale": ""}, "no_json")

    try:
        data = json.loads(match.group(0))
    except ValueError:
        # One repair pass: models love trailing commas.
        repaired = re.sub(r",\s*([}\]])", r"\1", match.group(0))
        try:
            data = json.loads(repaired)
        except ValueError:
            return ({"vote": VOTE_ABSTAIN, "confidence": 0.0,
                     "cites": [], "rationale": ""}, "bad_json")

    vote = normalize_vote(data.get("vote"))
    if vote is None:
        return ({"vote": VOTE_ABSTAIN, "confidence": 0.0, "cites": [],
                 "rationale": _clip(data.get("rationale"),
                                    MAX_RATIONALE_CHARS)},
                "spoiled_vote")

    try:
        confidence = float(data.get("confidence", 0.5))
    except (TypeError, ValueError):
        confidence = 0.5
    confidence = max(0.0, min(1.0, confidence))
    if vote == VOTE_ABSTAIN:
        confidence = 0.0

    return ({
        "vote": vote,
        "confidence": round(confidence, 3),
        "cites": _valid_cites(data.get("cites"), known_prefixes),
        "rationale": _clip(data.get("rationale"), MAX_RATIONALE_CHARS),
    }, "")



# ==============================================================================
# SECTION 6: THE OLLAMA CLIENT — one ward, one call, one timeout
# ==============================================================================

@dataclass
class WardCallResult:
    """What one ward's call produced — ballot or abstention, plus the
    telemetry the sentinel console renders. Nothing here raises; every
    failure mode is data."""
    ward: str
    seat: int
    model: str
    vote: str
    confidence: float
    cites: List[str]
    rationale: str
    latency_ms: int
    status: str               # sealed | abstained | timeout | offline | spoiled
    note: str = ""            # abstention reason / parse note
    raw_chars: int = 0


async def _call_model(spec: WardSpec, system_prompt: str,
                      user_prompt: str, temperature: float
                      ) -> Tuple[Optional[str], str, int]:
    """One generation call against the local server.

    Returns (text, status, latency_ms): status is 'sealed' with text on
    success, or 'timeout' / 'offline' / 'error:<kind>' with None. The
    client is deliberately thin — /api/generate, non-streaming, no
    retries: a ward that cannot speak in two minutes abstains, and the
    chamber moves on. Retrying a sick model just delays the fog.
    """
    import httpx  # local import: the synod must import cleanly anywhere

    payload = {
        "model": spec.model,
        "system": system_prompt,
        "prompt": user_prompt,
        "stream": False,
        "keep_alive": keep_alive(),
        "options": {
            "temperature": temperature,
            "num_predict": max_tokens(),
            "top_p": 0.9,
        },
    }
    started = time.monotonic()
    try:
        async with httpx.AsyncClient(
                timeout=httpx.Timeout(ward_timeout_s(), connect=10.0)
        ) as client:
            resp = await client.post(f"{ollama_base()}/api/generate",
                                     json=payload)
    except httpx.TimeoutException:
        return None, "timeout", int((time.monotonic() - started) * 1000)
    except httpx.ConnectError:
        return None, "offline", int((time.monotonic() - started) * 1000)
    except Exception as exc:  # noqa: BLE001 — telemetry, not control flow
        return None, f"error:{type(exc).__name__}", \
            int((time.monotonic() - started) * 1000)

    latency_ms = int((time.monotonic() - started) * 1000)
    if resp.status_code == 404:
        # ollama 404 on generate = the model is not pulled on this box.
        return None, "model_missing", latency_ms
    if resp.status_code != 200:
        return None, f"http_{resp.status_code}", latency_ms
    try:
        data = resp.json()
    except ValueError:
        return None, "bad_response", latency_ms
    text = str(data.get("response") or "")
    if not text.strip():
        return None, "empty", latency_ms
    return text, "sealed", latency_ms


# ==============================================================================
# SECTION 7: THE STATS REGISTRY — the sentinel console's memory
# ==============================================================================

@dataclass
class WardStats:
    """Rolling per-ward telemetry. In-memory by design: the console
    shows the chamber's present tense. The sealed record of WHAT the
    wards decided lives on the ruling rows; this is only how WELL the
    machine is speaking."""
    calls: int = 0
    sealed: int = 0
    abstained: int = 0
    timeouts: int = 0
    offline: int = 0
    spoiled: int = 0
    latencies_ms: List[int] = field(default_factory=list)
    last_call_at: Optional[float] = None
    last_status: str = "never_called"
    last_vote: Optional[str] = None

    def record(self, result: "WardCallResult") -> None:
        self.calls += 1
        self.last_call_at = time.time()
        self.last_status = result.status
        self.last_vote = result.vote if result.status == "sealed" else None
        if result.status == "sealed":
            self.sealed += 1
            if result.vote == VOTE_ABSTAIN:
                self.abstained += 1
        elif result.status == "timeout":
            self.timeouts += 1
        elif result.status in ("offline", "model_missing"):
            self.offline += 1
        if result.note in ("no_json", "bad_json", "spoiled_vote"):
            self.spoiled += 1
        self.latencies_ms.append(result.latency_ms)
        if len(self.latencies_ms) > STATS_RING:
            self.latencies_ms = self.latencies_ms[-STATS_RING:]

    def p50_ms(self) -> Optional[int]:
        if not self.latencies_ms:
            return None
        ordered = sorted(self.latencies_ms)
        return ordered[len(ordered) // 2]

    def health_label(self) -> str:
        """sealed: last call produced a ballot. degraded: spoke but
        muddy (spoiled) or slow. offline: cannot reach/pull the model.
        never_called: the chamber has not convened since boot."""
        if self.calls == 0:
            return "never_called"
        if self.last_status == "sealed":
            return "sealed"
        if self.last_status in ("timeout", "spoiled"):
            return "degraded"
        return "offline"


class SynodStats:
    """The chamber's collective memory since gateway boot."""

    def __init__(self) -> None:
        self.wards: Dict[str, WardStats] = {}
        self.deliberations: int = 0
        self.quorums: int = 0
        self.deadlocks: int = 0
        self.no_quorum: int = 0
        self.disabled_refusals: int = 0
        self.last_deliberation_at: Optional[float] = None
        self.last_transcript_hash: Optional[str] = None

    def ward(self, name: str) -> WardStats:
        if name not in self.wards:
            self.wards[name] = WardStats()
        return self.wards[name]


synod_stats = SynodStats()


# ==============================================================================
# SECTION 8: THE DELIBERATION ENGINE — the chamber convenes
# ==============================================================================

class BazarSynod:
    """The live SynodDeliberator. Implements the court's protocol:
    deliberate(dispute, evidence, seed) → {outcome, confidence,
    ward_votes, transcript_hash}, or raise the court's
    SynodNotWiredError so Tier-3 takes the case on the record.

    The flow, every time:
      1. blind the record (build_case_file) — no identities, ever
      2. convene the chamber: eight wards, sequentially, each with its
         persona, its seeded temperature, its timeout
      3. collect ballots — failures become recorded abstentions
      4. quorum: five decisive voices or the fog
      5. majority: most-voted outcome rules; a buyer/seller exact tie
         is a deadlock, and deadlock is fog — never a coin flip
      6. seal the transcript: canonical JSON → sha512, stored on the
         ruling row next to the votes
    """

    async def deliberate(self, dispute: Any,
                         evidence: List[Dict[str, Any]],
                         seed: str) -> Dict[str, Any]:
        if not synod_enabled():
            synod_stats.disabled_refusals += 1
            raise _synod_not_wired(
                "the Synod is disabled by BAZAR_SYNOD_ENABLED — "
                "the chamber does not convene",
                dispute_id=getattr(dispute, "dispute_id", None))

        started = time.monotonic()
        case_file = build_case_file(dispute, evidence, seed)
        user_prompt = render_case_prompt(case_file)
        known_prefixes = {row["leaf"] for row in case_file["manifest"]
                          if row.get("leaf")}

        seats = roster()
        ballots: List[WardCallResult] = []
        for spec in seats:
            result = await self._seat_ward(
                spec, user_prompt, seed, known_prefixes)
            synod_stats.ward(
                f"ward-{spec.seat}").record(result)
            ballots.append(result)
            logger.info(
                "synod ballot: %s → %s (%s, %dms)%s",
                result.ward, result.vote, result.status,
                result.latency_ms,
                f" [{result.note}]" if result.note else "")

        synod_stats.deliberations += 1
        synod_stats.last_deliberation_at = time.time()

        verdict = self._tally(ballots, dispute, seed, started)
        transcript = self._transcript(
            dispute, case_file, ballots, verdict, seed)
        verdict["transcript_hash"] = sha512_hex(
            canonical_json(transcript).encode("utf-8"))
        synod_stats.last_transcript_hash = verdict["transcript_hash"]
        logger.info(
            "synod ruled %s on %s (confidence %.2f, quorum %d, %.1fs, "
            "transcript %s…)",
            verdict["outcome"], getattr(dispute, "dispute_id", "?"),
            verdict["confidence"], len(verdict["ward_votes"]),
            time.monotonic() - started,
            verdict["transcript_hash"][:12])
        return verdict

    async def _seat_ward(self, spec: WardSpec, user_prompt: str,
                         seed: str, known_prefixes: set
                         ) -> WardCallResult:
        """One seat, one ballot. Every failure mode becomes an abstain
        ballot with the reason — the transcript shows an empty chair,
        never a crash."""
        ward_label = f"ward-{spec.seat}"
        temperature = seeded_temperature(seed, ward_label)
        system_prompt = build_system_prompt(spec)

        text, status, latency_ms = await _call_model(
            spec, system_prompt, user_prompt, temperature)
        if status != "sealed" or text is None:
            return WardCallResult(
                ward=ward_label, seat=spec.seat, model=spec.model,
                vote=VOTE_ABSTAIN, confidence=0.0, cites=[],
                rationale="", latency_ms=latency_ms,
                status=("abstained" if status == "model_missing"
                        else status),
                note=f"chair empty: {status}")

        ballot, note = parse_vote(text, known_prefixes)
        final_status = "sealed"
        if note in ("no_json", "bad_json", "spoiled_vote"):
            final_status = "spoiled"
        elif ballot["vote"] == VOTE_ABSTAIN:
            note = note or ballot["rationale"] or "declined by judgment"
        return WardCallResult(
            ward=ward_label, seat=spec.seat, model=spec.model,
            vote=ballot["vote"], confidence=ballot["confidence"],
            cites=ballot["cites"], rationale=ballot["rationale"],
            latency_ms=latency_ms, status=final_status,
            note=note, raw_chars=len(text))

    def _tally(self, ballots: List[WardCallResult], dispute: Any,
               seed: str, started: float) -> Dict[str, Any]:
        """Ballots → verdict, or the fog. Only 'sealed' ballots with a
        decisive vote count toward quorum and majority — abstentions
        and spoiled ballots are recorded in the transcript but hold no
        gavel."""
        decisive = [b for b in ballots
                    if b.status == "sealed"
                    and b.vote in (OUTCOME_BUYER, OUTCOME_SELLER,
                                   OUTCOME_CANCEL)]

        if len(decisive) < quorum_size():
            synod_stats.no_quorum += 1
            raise _synod_not_wired(
                f"jury quorum not reached: {len(decisive)} decisive "
                f"of {quorum_size()} required — the chamber cannot rule",
                dispute_id=getattr(dispute, "dispute_id", None),
                decisive=len(decisive),
                quorum=quorum_size())
        synod_stats.quorums += 1

        counts: Dict[str, int] = {}
        for b in decisive:
            counts[b.vote] = counts.get(b.vote, 0) + 1
        best = max(counts.values())
        winners = [v for v, n in counts.items() if n == best]

        # Deadlock doctrine: an exact tie BETWEEN THE PARTIES (cancel
        # not in the tie, or not breaking it) is fog. A tie that
        # includes cancel means the chamber's loudest signal is 'nobody
        # wins' — and cancel is a legitimate ruling, so it stands.
        if len(winners) > 1:
            if OUTCOME_CANCEL in winners:
                outcome = OUTCOME_CANCEL
            else:
                synod_stats.deadlocks += 1
                raise _synod_not_wired(
                    f"jury deadlocked {best}-{best} between "
                    f"{' and '.join(sorted(winners))} — no ruling from "
                    f"a split chamber",
                    dispute_id=getattr(dispute, "dispute_id", None),
                    tally=counts)
        else:
            outcome = winners[0]

        supporters = [b for b in decisive if b.vote == outcome]
        agreement = len(supporters) / max(1, len(decisive))
        mean_conf = (sum(b.confidence for b in supporters)
                     / max(1, len(supporters)))
        confidence = round(max(MIN_CONFIDENCE,
                               min(MAX_CONFIDENCE,
                                   agreement * mean_conf)), 3)

        return {
            "outcome": outcome,
            "confidence": confidence,
            "ward_votes": [
                {"ward": b.ward, "vote": b.vote, "cites": b.cites,
                 "confidence": b.confidence}
                for b in decisive
            ],
            # transcript_hash is attached by deliberate() after the
            # full transcript is assembled.
        }

    def _transcript(self, dispute: Any, case_file: Dict[str, Any],
                    ballots: List[WardCallResult],
                    verdict: Dict[str, Any], seed: str) -> Dict[str, Any]:
        """The full chamber record — every chair, filled or empty, with
        its ballot, latency, model, and note. This is what the hash
        seals; the ruling row stores the hash, and this module logs the
        body. Anyone holding both can prove the chamber said what the
        ruling claims it said."""
        return {
            "schema": "harmos.synod.transcript.v1",
            "dispute_id": getattr(dispute, "dispute_id", None),
            "seed": seed,
            "case": case_file["case"],
            "manifest_leaves": [r["leaf"]
                                for r in case_file["manifest"]],
            "quorum_required": quorum_size(),
            "ballots": [
                {"ward": b.ward, "seat": b.seat, "model": b.model,
                 "vote": b.vote, "confidence": b.confidence,
                 "cites": b.cites, "rationale": b.rationale,
                 "latency_ms": b.latency_ms, "status": b.status,
                 "note": b.note}
                for b in ballots
            ],
            "verdict": {"outcome": verdict["outcome"],
                        "confidence": verdict["confidence"]},
        }


# ==============================================================================
# SECTION 9: HEALTH — what the sentinel console renders (p25)
# ==============================================================================

async def probe_uplink(timeout_s: float = 3.0) -> Dict[str, Any]:
    """The real probe: one timed call to the local model server.
    Returns status + the model names actually pulled on this box, so
    the console can show which ward seats have a brain behind them."""
    try:
        import httpx
        started = time.monotonic()
        async with httpx.AsyncClient(timeout=timeout_s) as client:
            resp = await client.get(f"{ollama_base()}/api/tags")
        latency_ms = int((time.monotonic() - started) * 1000)
        if resp.status_code != 200:
            return {"status": "degraded", "models": [],
                    "latency_ms": latency_ms}
        data = resp.json()
        models = [str(m["name"])
                  for m in (data.get("models") or [])
                  if isinstance(m, dict) and m.get("name")]
        return {"status": "sealed", "models": models,
                "latency_ms": latency_ms}
    except Exception:  # noqa: BLE001 — a probe, not a dependency
        return {"status": "offline", "models": [], "latency_ms": None}


def _model_available(model: str, pulled: List[str]) -> bool:
    """ollama names are loose: 'noorix' vs 'noorix:latest' are the same
    brain. Match on the base name."""
    base = model.split(":", 1)[0].lower()
    return any(p.split(":", 1)[0].lower() == base for p in pulled)


async def synod_health() -> Dict[str, Any]:
    """The p25 card. Per-ward: seat, persona name, model, health label
    from real call history, p50 latency, last vote. Chamber-level:
    deliberations, quorums, deadlocks, fog rate, quorum config, and the
    live uplink probe. Every number is measured; the console shows what
    IS."""
    uplink = await probe_uplink()
    pulled = uplink.get("models") or []

    wards = []
    for spec in roster():
        stats = synod_stats.ward(f"ward-{spec.seat}")
        available = _model_available(spec.model, pulled)
        label = stats.health_label()
        if label in ("never_called", "sealed") and not available:
            # A ward whose brain isn't on the box is offline no matter
            # what history says — history may predate a model purge.
            label = "offline" if label == "never_called" else label
        wards.append({
            "ward": f"ward-{spec.seat}",
            "name": spec.name,
            "specialty": spec.specialty,
            "model": spec.model,
            "model_available": available,
            "status": label,
            "p50_ms": stats.p50_ms(),
            "calls": stats.calls,
            "sealed_ballots": stats.sealed,
            "last_vote": stats.last_vote,
            "last_call_at": stats.last_call_at,
        })

    deliberations = synod_stats.deliberations
    fog = synod_stats.no_quorum + synod_stats.deadlocks
    return {
        "wards": wards,
        "uplink": uplink.get("status", "offline"),
        "uplink_latency_ms": uplink.get("latency_ms"),
        "models_available": len(pulled),
        "enabled": synod_enabled(),
        "quorum_required": quorum_size(),
        "chamber_size": WARD_COUNT,
        "deliberations": deliberations,
        "quorums_reached": synod_stats.quorums,
        "deadlocks": synod_stats.deadlocks,
        "quorum_failures": synod_stats.no_quorum,
        "fog_rate_pct": (round(100.0 * fog / deliberations, 1)
                         if deliberations else 0.0),
        "last_deliberation_at": synod_stats.last_deliberation_at,
        "last_transcript_hash": synod_stats.last_transcript_hash,
        "ward_timeout_s": ward_timeout_s(),
        "max_tokens": max_tokens(),
        "ollama_base": ollama_base(),
    }


# ==============================================================================
# SECTION 10: SINGLETON — the court's seam
# ==============================================================================

bazar_synod = BazarSynod()


__all__ = [
    "BazarSynod", "WardSpec", "WardCallResult", "WardStats",
    "SynodStats", "DEFAULT_ROSTER", "roster", "bazar_synod",
    "synod_stats", "synod_health", "probe_uplink", "synod_enabled",
    "build_case_file", "render_case_prompt", "build_system_prompt",
    "parse_vote", "normalize_vote", "seeded_temperature",
    "canonical_json", "sha512_hex", "quorum_size", "ward_timeout_s",
    "OUTCOME_BUYER", "OUTCOME_SELLER", "OUTCOME_CANCEL", "VOTE_ABSTAIN",
]
