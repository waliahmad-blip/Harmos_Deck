# -*- coding: utf-8 -*-
"""Harmos Bazar — Moderation Flags Plane (Drop 4, service half)
USPTO Patent Pending #63/915,788

Drop 4 wires the ward layer: the Synod deliberates (bazar_synod.py) and
THIS module gives the wards' observations somewhere permanent to land.
Until now the sentinel console answered moderation questions honestly
with a 404 — "flags are raised by the ward layer, which wires in with
the Synod". That layer is here.

    FlagService — raise / list / inspect / act / observe / stats

WHAT A FLAG IS
──────────────
A flag is NOT a punishment. It is a durable, deduplicated observation
about a herald, raised by a machine (ward, engine, court hook) or by
the sentinel, that a human sovereign can act on exactly once. Flags
carry:

    · category   — what pattern was observed (controlled vocabulary)
    · severity   — how hot the pattern is (low → critical ladder)
    · evidence   — structured refs (deal ids, dispute ids, ruling ids,
                   counters) — never free-text accusations
    · dedupe     — one OPEN file per pattern per herald; repeats merge
                   into the open file instead of spamming the console

THE ONE HUMAN HAMMER
────────────────────
Acting on a flag is the sentinel's exclusive privilege, and every
action routes through REAL mechanics that already exist:

    dismiss         → flag closed, nothing else happens (on record)
    note            → flag closed as acted, resolution text recorded
    suspend_herald  → herald.status = SUSPENDED — bazar_auth already
                      refuses suspended passports at authenticate()
    reinstate_herald→ herald.status = ACTIVE again (never un-BURNs)
    remove_member   → the realm roster row closes (access only)
    remove_listing  → listing.status = REMOVED, target from the file's
                      evidence refs (the plane never guesses)
    suspend_realm   → realm.status = SUSPENDED — members and sealed
                      chains untouched (access only)

The p23 request schema admits exactly the four registry actions
(dismiss / suspend_herald / remove_listing / suspend_realm); the rest
are service-side, waiting for the surfaces later drops add.

None of these touches a Verdict. The Phase-0 lock, restated as code:
moderation is ACCESS control, reputation is chain-derived, and never
the twain shall meet.

WHERE FLAGS COME FROM (Drop 4)
──────────────────────────────
    observe_ruling() — the court calls this INSIDE the ruling
    transaction after every sealed ruling. Patterns that only become
    visible across rulings (repeat losses, contested-mark accumulation,
    appeal overturns) are evaluated here, against counters that
    _apply_ruling just finished moving. Compute-then-add: every read
    and decision happens BEFORE any row is staged, so a failure mid-
    observation can never leave half a flag inside the court's commit.

    The court wraps the call in try/except — flags never sink a ruling.
    This module holds its end of that bargain by being deterministic,
    side-effect-contained, and free of network I/O.

DOCTRINE CARRIED FORWARD
────────────────────────
· _OwnedSession everywhere: injected session = caller commits; none =
  the service opens (and commits) its own.
· Pilot honesty: counters are computed from real rows. A console that
  shows zero open flags because nobody misbehaved is a feature.
· SQLite single-writer respected: observe_ruling rides the court's
  session instead of opening a competing write transaction.
"""
from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.lib.seal import ActorContext, SealWriter
from harmos.models.bazar import (
    BazarDisputeModel,
    BazarDisputeRulingModel,
    BazarHeraldModel,
    BazarListingModel,
    BazarModerationFlagModel,
    BazarRealmMemberModel,
    BazarRealmModel,
    HeraldStatus,
    ListingStatus,
    RealmStatus,
    utc_now,
)
from harmos.services.bazar_auth import _OwnedSession
from harmos.services.bazar_reputation import ModerationError
from harmos.services.bazar_realm import (
    FlagNotFoundError,
    NotSentinelError,
)

logger = logging.getLogger("harmos.bazar.flags")

GENESIS_REALM_ID = "rlm_bazar_genesis"
SECONDS_30D = 30 * 24 * 3600

# Minimum reason length for a resolution — mirrors ModerationActionIn's
# floor. A one-word reason is a whim; a recorded action needs a sentence.
MIN_REASON_LEN = 10

# Hard caps so a runaway observer can never write an unbounded row.
MAX_EVIDENCE_ITEMS = 32        # per flag, merged inclusive
MAX_EVIDENCE_NOTE_LEN = 280    # per evidence item
MAX_SUMMARY_LEN = 500
MAX_RAISED_BY_LEN = 40


# ==============================================================================
# SECTION 1: CONTROLLED VOCABULARIES
# ==============================================================================
# Flags are machine-raised first: the vocabularies below are closed sets
# so the console can filter, the API can validate, and no ward can invent
# a category at runtime. String storage (not enum columns) keeps the
# schema portable across SQLite and PostgreSQL — the same choice the
# rest of the bazar plane made in migration 0002.

_SEAL_ACTOR = ActorContext(
    actor_type="system",
    actor_id="bazar-flags",
    actor_assertion_digest="0" * 128,
)


async def _seal_bazar(session, obj, event_type: str, **extra) -> None:
    """Seal a bazar transition. Caller owns the transaction.

    Arms obj explicitly + every dirty sealed entity before flushing.
    """
    from harmos.lib.seal.guard import TARGETS_KEY
    from harmos.lib.seal.mixin import SealedEntityMixin
    session.info.setdefault(TARGETS_KEY, set()).add(obj.seal_key())
    for instance in list(session.dirty):
        if isinstance(instance, SealedEntityMixin):
            session.info.setdefault(TARGETS_KEY, set()).add(instance.seal_key())
    payload = {"object_id": obj.seal_object_id()}
    for k, v in extra.items():
        payload[k] = v if isinstance(v, str) else str(v)
    await SealWriter(session).append(
        obj, event_type=event_type, actor=_SEAL_ACTOR, payload=payload)


class FlagCategory:
    """What pattern was observed. Closed vocabulary — wards may choose,
    never invent."""
    REPEAT_DISPUTE_LOSS = "repeat_dispute_loss"   # losses accumulate
    CONTESTED_PATTERN = "contested_pattern"       # fog marks accumulate
    APPEAL_OVERTURN = "appeal_overturn"           # carried a bad ruling
    MANUAL = "manual"                             # sentinel-raised (future)


FLAG_CATEGORIES = (
    FlagCategory.REPEAT_DISPUTE_LOSS,
    FlagCategory.CONTESTED_PATTERN,
    FlagCategory.APPEAL_OVERTURN,
    FlagCategory.MANUAL,
)


class FlagSeverity:
    """How hot the pattern is. Ordered — rank() is the escalation
    arithmetic used when a merge brings hotter evidence to an open
    file."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


FLAG_SEVERITIES = (
    FlagSeverity.LOW,
    FlagSeverity.MEDIUM,
    FlagSeverity.HIGH,
    FlagSeverity.CRITICAL,
)

_SEVERITY_RANK = {
    FlagSeverity.LOW: 1,
    FlagSeverity.MEDIUM: 2,
    FlagSeverity.HIGH: 3,
    FlagSeverity.CRITICAL: 4,
}


def severity_rank(severity: str) -> int:
    """Numeric rank for comparisons; unknown names rank below LOW so a
    bad string can never masquerade as urgent."""
    return _SEVERITY_RANK.get(severity, 0)


def hotter_severity(a: str, b: str) -> str:
    """The more urgent of two severities — merge arithmetic."""
    return a if severity_rank(a) >= severity_rank(b) else b


class FlagStatus:
    """Lifecycle. A flag is acted on EXACTLY once: open → dismissed |
    acted. There is no reopen — a resolved pattern that recurs opens a
    NEW file, which is exactly the audit trail the console wants."""
    OPEN = "open"
    DISMISSED = "dismissed"
    ACTED = "acted"


FLAG_STATUSES = (
    FlagStatus.OPEN,
    FlagStatus.DISMISSED,
    FlagStatus.ACTED,
)


class FlagAction:
    """The sentinel's resolution vocabulary — what acting on a flag can
    mean. Every entry maps to a real mechanic (see the module docstring);
    there is no action that merely pretends.

    The four registry actions (dismiss / suspend_herald /
    remove_listing / suspend_realm) are exactly the p23 request
    schema's Literal — the API contract is the master. The remaining
    three (note / reinstate_herald / remove_member) are service-side
    actions for surfaces later drops add; the flags plane speaks its
    full vocabulary today so those surfaces need no service change."""
    DISMISS = "dismiss"
    NOTE = "note"
    SUSPEND_HERALD = "suspend_herald"
    REINSTATE_HERALD = "reinstate_herald"
    REMOVE_MEMBER = "remove_member"
    REMOVE_LISTING = "remove_listing"
    SUSPEND_REALM = "suspend_realm"


FLAG_ACTIONS = (
    FlagAction.DISMISS,
    FlagAction.NOTE,
    FlagAction.SUSPEND_HERALD,
    FlagAction.REINSTATE_HERALD,
    FlagAction.REMOVE_MEMBER,
    FlagAction.REMOVE_LISTING,
    FlagAction.SUSPEND_REALM,
)


# ==============================================================================
# SECTION 2: AUTO-RAISE LADDERS — the ward layer's thresholds, as data
# ==============================================================================
# Each ladder maps an accumulating herald counter to a severity. The
# ladder is read top-down; the first rung the counter reaches decides.
# Keeping this as module-level DATA (not buried if-chains) means the
# console documentation, the tests, and the rules engine all read the
# same table — and tuning a threshold is a one-line change with a diff
# that review can actually see.
#
# Doctrinal note: the ladders are deliberately gentle. A herald at 3
# dispute losses gets a MEDIUM file — a human looks. CRITICAL is
# reserved for patterns no honest trader accumulates by accident.

# disputes_lost → severity
REPEAT_LOSS_LADDER: Tuple[Tuple[int, str], ...] = (
    (8, FlagSeverity.CRITICAL),
    (5, FlagSeverity.HIGH),
    (3, FlagSeverity.MEDIUM),
)

# contested_marks → severity (Tier-3 fog marks — BOTH parties take one
# when the system can't rule cleanly, so the floor is higher)
CONTESTED_LADDER: Tuple[Tuple[int, str], ...] = (
    (6, FlagSeverity.CRITICAL),
    (4, FlagSeverity.HIGH),
    (2, FlagSeverity.MEDIUM),
)


def ladder_severity(ladder: Tuple[Tuple[int, str], ...],
                    counter: int) -> Optional[str]:
    """First rung the counter reaches, or None below the floor."""
    for threshold, severity in ladder:
        if counter >= threshold:
            return severity
    return None


# ==============================================================================
# SECTION 3: ERRORS — same shape as the realm plane: .code/.http_status
# ==============================================================================

class BazarFlagError(Exception):
    """Base for the flags plane. Carries the Drop 2/3 error contract so
    the API layer's _http() mapping works unchanged."""
    code = "flag_error"
    http_status = 400

    def __init__(self, message: str, **ctx: Any) -> None:
        super().__init__(message)
        self.message = message
        self.ctx = ctx

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {"error": self.code, "message": self.message}
        out.update(self.ctx)
        return out


class FlagAlreadyResolvedError(BazarFlagError):
    """Acting twice on one file is forbidden — resolutions are final so
    the audit trail stays single-entry."""
    code = "flag_already_resolved"
    http_status = 409


class InvalidFlagActionError(BazarFlagError):
    code = "invalid_flag_action"
    http_status = 422


class InvalidFlagReasonError(BazarFlagError):
    code = "invalid_flag_reason"
    http_status = 422


class FlagNotRealmScopedError(BazarFlagError):
    """remove_member / suspend_realm need a realm; a platform-wide flag
    has no roster row to close nor realm row to suspend."""
    code = "flag_not_realm_scoped"
    http_status = 409


class FlagNoListingRefError(BazarFlagError):
    """remove_listing needs to know WHICH listing. The flags plane is
    evidence-driven: the target comes from the file's evidence refs
    (kind="listing"), never from a guess."""
    code = "flag_no_listing_ref"
    http_status = 409


class ListingNotFoundError(BazarFlagError):
    code = "listing_not_found"
    http_status = 404


class RealmRowNotFoundError(BazarFlagError):
    code = "realm_not_found"
    http_status = 404


class HeraldNotFoundError(BazarFlagError):
    code = "herald_not_found"
    http_status = 404


class HeraldBurnedError(BazarFlagError):
    """A burned passport is erased by owner request — moderation does
    not resurrect it, not even to ACTIVE."""
    code = "herald_burned"
    http_status = 409


class MembershipNotFoundError(BazarFlagError):
    code = "membership_not_found"
    http_status = 404


class InvalidFlagCategoryError(BazarFlagError):
    code = "invalid_flag_category"
    http_status = 422


class InvalidFlagSeverityError(BazarFlagError):
    code = "invalid_flag_severity"
    http_status = 422


# ==============================================================================
# SECTION 4: PURE HELPERS — validation, evidence shaping, dedupe keys
# ==============================================================================

def _require_category(category: str) -> str:
    if category not in FLAG_CATEGORIES:
        raise InvalidFlagCategoryError(
            "unknown flag category", allowed=list(FLAG_CATEGORIES))
    return category


def _require_severity(severity: str) -> str:
    if severity not in FLAG_SEVERITIES:
        raise InvalidFlagSeverityError(
            "unknown flag severity", allowed=list(FLAG_SEVERITIES))
    return severity


def _require_action(action: str) -> str:
    if action not in FLAG_ACTIONS:
        raise InvalidFlagActionError(
            "unknown flag action", allowed=list(FLAG_ACTIONS))
    return action


def _require_reason(reason: str) -> str:
    """The floor from ModerationActionIn, enforced service-side too: a
    recorded resolution needs a sentence, not a whim."""
    text = (reason or "").strip()
    if len(text) < MIN_REASON_LEN:
        raise InvalidFlagReasonError(
            f"resolution reason needs at least {MIN_REASON_LEN} "
            f"characters — this goes on the permanent record")
    return text


def _clip(text: str, limit: int) -> str:
    """Length cap that never raises — evidence and summaries are
    recorded, not validated to death."""
    text = text or ""
    return text if len(text) <= limit else text[: limit - 1] + "…"


def normalize_evidence(raw: Optional[List[Dict[str, Any]]]
                       ) -> List[Dict[str, Any]]:
    """Shape evidence into the stored form: a list of small dicts, each
    with a kind and a ref, optionally a note. Deterministic and total —
    bad items are dropped, not errored, because evidence shaping must
    never be the reason a flag fails to land."""
    out: List[Dict[str, Any]] = []
    for item in (raw or [])[:MAX_EVIDENCE_ITEMS]:
        if not isinstance(item, dict):
            continue
        kind = str(item.get("kind") or "").strip()[:32]
        ref = str(item.get("ref") or "").strip()[:64]
        if not kind or not ref:
            continue
        entry: Dict[str, Any] = {"kind": kind, "ref": ref}
        note = item.get("note")
        if note:
            entry["note"] = _clip(str(note), MAX_EVIDENCE_NOTE_LEN)
        out.append(entry)
    return out


def merge_evidence(existing: Optional[List[Dict[str, Any]]],
                   incoming: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Append refs the file doesn't already carry, oldest first, capped.
    Dedupe is on (kind, ref) pairs — two wards citing the same leaf is
    one citation, not two."""
    merged: List[Dict[str, Any]] = list(existing or [])
    seen = {(str(e.get("kind")), str(e.get("ref")))
            for e in merged if isinstance(e, dict)}
    for item in incoming:
        key = (str(item.get("kind")), str(item.get("ref")))
        if key in seen:
            continue
        if len(merged) >= MAX_EVIDENCE_ITEMS:
            break
        merged.append(item)
        seen.add(key)
    return merged


def dedupe_key_for(category: str, herald_id: str,
                   scope: Optional[str] = None) -> str:
    """The dedupe contract:

        pattern categories → f"{category}:{herald_id}"
            One OPEN file per pattern per herald. Repeats while the file
            is open MERGE into it (the console sees one hot file, not
            twenty cold ones). Once resolved, a recurrence opens fresh —
            the resolution history is the audit trail.

        scoped categories (appeal_overturn) → f"{category}:{herald}:{scope}"
            One file per reversed ruling, forever — the same overturn
            can never double-count even after resolution.
    """
    base = f"{category}:{herald_id}"
    if scope:
        base = f"{base}:{scope}"
    return base[:160]


def evidence_ref(kind: str, ref: str,
                 note: Optional[str] = None) -> Dict[str, Any]:
    """Small constructor so every raise-site builds the same shape."""
    item: Dict[str, Any] = {"kind": kind, "ref": ref}
    if note:
        item["note"] = _clip(note, MAX_EVIDENCE_NOTE_LEN)
    return item


# ==============================================================================
# SECTION 5: THE SENTINEL GATE
# ==============================================================================
# The same gate the realm plane's SentinelService uses, restated locally
# so this module never reaches into another service's private method.
# Two ways to hold the hammer: the explicit env pin (operator override)
# or ownership of the genesis realm (the bootstrap default). The check
# runs on EVERY read and EVERY action — flags are a sovereign surface,
# not a realm-owner one. Realm owners moderate their roster through the
# member endpoints; this console belongs to the platform operator.

async def require_sentinel(herald: BazarHeraldModel,
                           db: Optional[AsyncSession] = None) -> None:
    """Raise NotSentinelError unless the herald holds the platform
    hammer. Env pin first (cheap, explicit), genesis owner second."""
    pinned = os.getenv("BAZAR_SENTINEL_HERALD", "").strip()
    if pinned and herald.herald_id == pinned:
        return
    async with _OwnedSession(db) as (s, _):
        realm = await s.get(BazarRealmModel, GENESIS_REALM_ID)
    if realm is None or realm.owner_herald_id != herald.herald_id:
        raise NotSentinelError(
            "the moderation console is the operator's surface")


# ==============================================================================
# SECTION 6: FLAG SERVICE
# ==============================================================================

class FlagService:
    """The moderation flags plane. Raise (machine + manual), list and
    inspect (sentinel), act exactly once (sentinel), observe rulings
    (court hook), and stats (console cards).

    The service is deliberately small around three guarantees:

        1. DEDUPE   — one open file per pattern per herald
        2. FINALITY — a resolution is permanent; recurrence opens fresh
        3. SAFETY   — observe_ruling never stages a partial row and
                      never performs network I/O
    """

    # ── Raising ─────────────────────────────────────────────────────────

    async def raise_flag(
            self, herald_id: str, category: str, severity: str,
            summary: str,
            evidence: Optional[List[Dict[str, Any]]] = None,
            raised_by: str = "engine",
            realm_id: Optional[str] = None,
            dedupe_scope: Optional[str] = None,
            db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """Raise a flag, or merge into the open file if one exists.

        Returns {"flag": {...}, "merged": bool}. The merge path is the
        common one for a running system: a pattern that keeps firing
        while its file is open makes the file HOTTER (severity ratchets
        up, evidence accumulates, raise_count climbs) — never louder in
        count. The console's signal-to-noise ratio is a feature.

        raised_by is attribution, not auth: "ward:noorix", "engine",
        "court", "sentinel". It is recorded verbatim (clipped) so the
        audit trail shows which eye saw the pattern.
        """
        _require_category(category)
        _require_severity(severity)
        shaped = normalize_evidence(evidence)
        key = dedupe_key_for(category, herald_id, scope=dedupe_scope)
        summary = _clip(summary, MAX_SUMMARY_LEN)
        raised_by = _clip(raised_by or "engine", MAX_RAISED_BY_LEN)

        async with _OwnedSession(db) as (s, owned):
            existing = (await s.execute(
                select(BazarModerationFlagModel).where(
                    BazarModerationFlagModel.dedupe_key == key,
                    BazarModerationFlagModel.status == FlagStatus.OPEN)
            )).scalar_one_or_none()

            if existing is not None:
                existing.evidence = merge_evidence(existing.evidence,
                                                   shaped)
                existing.severity = hotter_severity(existing.severity,
                                                    severity)
                existing.raise_count = int(existing.raise_count or 1) + 1
                existing.summary = summary
                existing.raised_by = raised_by
                if realm_id and not existing.realm_id:
                    existing.realm_id = realm_id
                existing.updated_at = utc_now()
                await _seal_bazar(s, existing, "BAZAR_MODERATION_FLAG_MERGED",
                                  flag_id=existing.flag_id, raise_count=existing.raise_count)
                if owned:
                    await s.flush()
                logger.info("flag %s merged (raise #%d, %s/%s)",
                            existing.flag_id, existing.raise_count,
                            existing.category, existing.severity)
                return {"flag": existing.to_dict(), "merged": True}

            flag = BazarModerationFlagModel(
                realm_id=realm_id,
                herald_id=herald_id,
                raised_by=raised_by,
                category=category,
                severity=severity,
                status=FlagStatus.OPEN,
                summary=summary,
                evidence=shaped,
                dedupe_key=key,
                raise_count=1,
            )
            s.add(flag)
            # The caller is handed a projection, so the id (a column
            # default) must exist before to_dict() reads it. A flush is
            # not a commit — the caller still owns the transaction.
            await s.flush()
            await _seal_bazar(s, flag, "BAZAR_MODERATION_FLAG_RAISED",
                              flag_id=flag.flag_id, category=category, severity=severity)
            logger.info("flag %s raised (%s/%s on %s by %s)",
                        flag.flag_id, category, severity, herald_id,
                        raised_by)
            return {"flag": flag.to_dict(), "merged": False}

    # ── Reading (sentinel-gated) ────────────────────────────────────────

    async def list_flags(self, herald: BazarHeraldModel,
                         status: Optional[str] = None,
                         category: Optional[str] = None,
                         severity: Optional[str] = None,
                         herald_id: Optional[str] = None,
                         page: int = 1, per_page: int = 20,
                         db: Optional[AsyncSession] = None
                         ) -> Dict[str, Any]:
        """The console's file cabinet. Newest first — the operator's
        queue is a stack, not an archive. Filters compose; the default
        (no filters) is the full cabinet, paged."""
        await require_sentinel(herald, db=db)
        if status is not None:
            # FlagStatus is a plain class with string constants, not an Enum.
            valid = {
                v for k, v in vars(FlagStatus).items()
                if not k.startswith("_") and isinstance(v, str)
            }
            if status not in valid:
                raise ModerationError(
                    f"invalid status '{status}' — must be one of {sorted(valid)}")
        page = max(1, int(page or 1))
        per_page = max(1, min(100, int(per_page or 20)))

        async with _OwnedSession(db) as (s, _):
            q = select(BazarModerationFlagModel)
            count_q = select(func.count(BazarModerationFlagModel.flag_id))
            if status:
                q = q.where(BazarModerationFlagModel.status == status)
                count_q = count_q.where(
                    BazarModerationFlagModel.status == status)
            if category:
                q = q.where(BazarModerationFlagModel.category == category)
                count_q = count_q.where(
                    BazarModerationFlagModel.category == category)
            if severity:
                q = q.where(BazarModerationFlagModel.severity == severity)
                count_q = count_q.where(
                    BazarModerationFlagModel.severity == severity)
            if herald_id:
                q = q.where(
                    BazarModerationFlagModel.herald_id == herald_id)
                count_q = count_q.where(
                    BazarModerationFlagModel.herald_id == herald_id)

            total = int((await s.execute(count_q)).scalar_one())
            rows = (await s.execute(
                q.order_by(desc(BazarModerationFlagModel.updated_at))
                 .offset((page - 1) * per_page).limit(per_page)
            )).scalars().all()
            return {
                "items": [row.to_dict() for row in rows],
                "total": total,
                "page": page,
                "per_page": per_page,
                "has_more": page * per_page < total,
            }

    async def get_flag(self, flag_id: str, herald: BazarHeraldModel,
                       db: Optional[AsyncSession] = None
                       ) -> Dict[str, Any]:
        """One file, full detail. 404 when it genuinely doesn't exist —
        the honest answer that used to be the whole endpoint."""
        await require_sentinel(herald, db=db)
        async with _OwnedSession(db) as (s, _):
            flag = await self._get_open_or_any(s, flag_id)
            return {"flag": flag.to_dict()}

    async def _get_open_or_any(self, s: AsyncSession, flag_id: str
                               ) -> BazarModerationFlagModel:
        flag = (await s.execute(
            select(BazarModerationFlagModel).where(
                BazarModerationFlagModel.flag_id == flag_id)
        )).scalar_one_or_none()
        if flag is None:
            raise FlagNotFoundError(
                f"no moderation flag '{flag_id}'")
        return flag

    # ── Acting (sentinel-gated, exactly once) ───────────────────────────

    async def act_on_flag(self, flag_id: str, herald: BazarHeraldModel,
                          action: str, reason: str,
                          db: Optional[AsyncSession] = None
                          ) -> Dict[str, Any]:
        """The one human hammer, wired to real mechanics.

        Contract:
            · sentinel-only (double-gated: the realm plane's endpoint
              checks, and so does this service — a check that lives in
              only one layer is a check that one refactor removes)
            · the flag must exist (404) and be OPEN (409 otherwise —
              resolutions are final)
            · the reason must be a sentence (422 under the floor)
            · the effect runs in the SAME transaction as the resolution
              record — the hammer and its paper trail are atomic

        Returns {"flag": {...}, "effect": {...}} where effect describes
        what actually changed in the world, for the console's receipt.
        """
        await require_sentinel(herald, db=db)
        _require_action(action)
        reason = _require_reason(reason)

        async with _OwnedSession(db) as (s, owned):
            flag = (await s.execute(
                select(BazarModerationFlagModel).where(
                    BazarModerationFlagModel.flag_id == flag_id)
                .with_for_update()
            )).scalars().first()
            if flag is None:
                raise FlagNotFoundError(f"flag '{flag_id}' not found")
            if flag.status != FlagStatus.OPEN:
                raise FlagAlreadyResolvedError(
                    f"flag '{flag_id}' was already resolved "
                    f"({flag.status}) — a resolved pattern that recurs "
                    f"opens a new file",
                    resolution_action=flag.resolution_action,
                    resolved_at=flag.resolved_at)

            effect = await self._apply_action(
                s, flag, action, reason, herald)

            flag.status = (FlagStatus.DISMISSED
                           if action == FlagAction.DISMISS
                           else FlagStatus.ACTED)
            flag.resolution_action = action
            flag.resolution_reason = reason
            flag.resolved_by = herald.herald_id
            flag.resolved_at = utc_now()
            flag.updated_at = flag.resolved_at
            await _seal_bazar(s, flag, "BAZAR_MODERATION_FLAG_ACTED",
                              flag_id=flag.flag_id, action=action)
            if owned:
                await s.flush()

            logger.info("flag %s resolved: %s by %s (%s)",
                        flag.flag_id, action, herald.herald_id,
                        effect.get("summary", "recorded"))
            return {"flag": flag.to_dict(), "effect": effect}

    async def _apply_action(self, s: AsyncSession,
                            flag: BazarModerationFlagModel,
                            action: str, reason: str,
                            actor: BazarHeraldModel) -> Dict[str, Any]:
        """Route the hammer to its mechanic. Each branch returns the
        receipt the console shows; each branch touches ACCESS state
        only — no branch is capable of moving a Verdict."""
        if action == FlagAction.DISMISS:
            return {
                "kind": "dismiss",
                "summary": "flag dismissed without action",
                "herald_id": flag.herald_id,
            }

        if action == FlagAction.NOTE:
            return {
                "kind": "note",
                "summary": "recorded on the file; no access change",
                "herald_id": flag.herald_id,
            }

        if action == FlagAction.SUSPEND_HERALD:
            return await self._effect_suspend_herald(s, flag, reason,
                                                     actor)

        if action == FlagAction.REINSTATE_HERALD:
            return await self._effect_reinstate_herald(s, flag, reason,
                                                       actor)

        if action == FlagAction.REMOVE_MEMBER:
            return await self._effect_remove_member(s, flag, reason,
                                                    actor)

        if action == FlagAction.REMOVE_LISTING:
            return await self._effect_remove_listing(s, flag, reason,
                                                     actor)

        if action == FlagAction.SUSPEND_REALM:
            return await self._effect_suspend_realm(s, flag, reason,
                                                    actor)

        # Unreachable — _require_action ran first — but a service that
        # routes hammers states its exhaustiveness explicitly.
        raise InvalidFlagActionError(
            "unknown flag action", allowed=list(FLAG_ACTIONS))

    # ── Effect handlers ─────────────────────────────────────────────────

    async def _effect_suspend_herald(self, s: AsyncSession,
                                     flag: BazarModerationFlagModel,
                                     reason: str,
                                     actor: BazarHeraldModel
                                     ) -> Dict[str, Any]:
        """herald.status → SUSPENDED. bazar_auth already enforces this:
        authenticate() refuses a suspended passport with 403
        herald_suspended, so this single column flip is a REAL lock —
        not a label the UI is trusted to respect."""
        target = (await s.execute(
            select(BazarHeraldModel).where(
                BazarHeraldModel.herald_id == flag.herald_id)
            .with_for_update()
        )).scalars().first()
        if target is None:
            raise HeraldNotFoundError(
                f"herald '{flag.herald_id}' not found")
        if target.status == HeraldStatus.BURNED:
            raise HeraldBurnedError(
                "a burned passport is erased by owner request — "
                "moderation does not touch it")
        previous = target.status
        target.status = HeraldStatus.SUSPENDED
        target.updated_at = utc_now()
        await _seal_bazar(s, target, "BAZAR_HERALD_SUSPENDED_BY_FLAG",
                          status=target.status,
                          previous_status=previous,
                          flag_id=flag.flag_id)
        return {
            "kind": "suspend_herald",
            "herald_id": target.herald_id,
            "previous_status": previous,
            "new_status": HeraldStatus.SUSPENDED,
            "summary": (f"passport suspended (was {previous}) — login "
                        f"now refused at authenticate()"),
        }

    async def _effect_reinstate_herald(self, s: AsyncSession,
                                       flag: BazarModerationFlagModel,
                                       reason: str,
                                       actor: BazarHeraldModel
                                       ) -> Dict[str, Any]:
        """herald.status → ACTIVE. Only from SUSPENDED — reinstating an
        already-active passport is a no-op receipt (idempotent is kind
        to an operator clicking twice), and a BURNED passport is never
        resurrected."""
        target = (await s.execute(
            select(BazarHeraldModel).where(
                BazarHeraldModel.herald_id == flag.herald_id)
            .with_for_update()
        )).scalars().first()
        if target is None:
            raise HeraldNotFoundError(
                f"herald '{flag.herald_id}' not found")
        if target.status == HeraldStatus.BURNED:
            raise HeraldBurnedError(
                "a burned passport is erased by owner request — "
                "reinstatement does not apply")
        previous = target.status
        if previous != HeraldStatus.ACTIVE:
            target.status = HeraldStatus.ACTIVE
            target.updated_at = utc_now()
            await _seal_bazar(s, target, "BAZAR_HERALD_REINSTATED_BY_FLAG",
                              status=target.status,
                              previous_status=previous,
                              flag_id=flag.flag_id)
        return {
            "kind": "reinstate_herald",
            "herald_id": target.herald_id,
            "previous_status": previous,
            "new_status": target.status,
            "summary": ("passport reinstated to active"
                        if previous != HeraldStatus.ACTIVE
                        else "passport was already active — no change"),
        }

    async def _effect_remove_member(self, s: AsyncSession,
                                    flag: BazarModerationFlagModel,
                                    reason: str,
                                    actor: BazarHeraldModel
                                    ) -> Dict[str, Any]:
        """Close the roster row for the flag's realm. Access only: the
        passport (Verdict, seals, vouches) belongs to the trader and is
        never touched. A platform-wide flag (realm_id NULL) has no
        roster row to close — the honest 409 tells the operator to use
        the passport-level hammer instead."""
        if not flag.realm_id:
            raise FlagNotRealmScopedError(
                "this flag is platform-scoped — remove_member needs a "
                "realm; suspend_herald is the passport-level hammer")
        member = (await s.execute(
            select(BazarRealmMemberModel).where(
                BazarRealmMemberModel.realm_id == flag.realm_id,
                BazarRealmMemberModel.herald_id == flag.herald_id)
        )).scalar_one_or_none()
        if member is None:
            raise MembershipNotFoundError(
                f"herald '{flag.herald_id}' has no roster row in realm "
                f"'{flag.realm_id}'")
        was_active = bool(member.is_active)
        if was_active:
            member.is_active = False
            member.removed_at = utc_now()
            member.removed_reason = _clip(reason, 256)
        return {
            "kind": "remove_member",
            "herald_id": flag.herald_id,
            "realm_id": flag.realm_id,
            "was_active": was_active,
            "summary": ("roster access revoked; passport untouched"
                        if was_active
                        else "roster row was already closed — no change"),
        }

    async def _effect_remove_listing(self, s: AsyncSession,
                                     flag: BazarModerationFlagModel,
                                     reason: str,
                                     actor: BazarHeraldModel
                                     ) -> Dict[str, Any]:
        """listing.status → REMOVED. The target comes from the file's
        evidence (kind="listing") — the flags plane never guesses which
        listing the operator means. REMOVED preserves the row and its
        sealed deal history; the item simply leaves the shelf."""
        listing_id = None
        for item in (flag.evidence or []):
            if isinstance(item, dict) and item.get("kind") == "listing":
                listing_id = str(item.get("ref") or "") or None
                break
        if not listing_id:
            raise FlagNoListingRefError(
                "this flag's evidence carries no listing ref — "
                "remove_listing needs one (kind='listing')")
        listing = (await s.execute(
            select(BazarListingModel).where(
                BazarListingModel.listing_id == listing_id)
        )).scalar_one_or_none()
        if listing is None:
            raise ListingNotFoundError(
                f"listing '{listing_id}' not found")
        previous = listing.status
        if previous != ListingStatus.REMOVED:
            listing.status = ListingStatus.REMOVED
            listing.updated_at = utc_now()
            await _seal_bazar(s, listing, "BAZAR_LISTING_REMOVED_BY_FLAG",
                              status=listing.status,
                              previous_status=previous)
        return {
            "kind": "remove_listing",
            "listing_id": listing.listing_id,
            "previous_status": previous,
            "new_status": listing.status,
            "summary": ("listing removed from the shelf; sealed history "
                        "preserved"
                        if previous != ListingStatus.REMOVED
                        else "listing was already removed — no change"),
        }

    async def _effect_suspend_realm(self, s: AsyncSession,
                                    flag: BazarModerationFlagModel,
                                    reason: str,
                                    actor: BazarHeraldModel
                                    ) -> Dict[str, Any]:
        """realm.status → SUSPENDED. Access only: members keep their
        passports, sealed deals keep their chains; the realm stops
        admitting new activity until a human reverses it. Needs a
        realm-scoped flag — a platform-wide file has no realm row."""
        if not flag.realm_id:
            raise FlagNotRealmScopedError(
                "this flag is platform-scoped — suspend_realm needs a "
                "realm-scoped file")
        realm = await s.get(BazarRealmModel, flag.realm_id)
        if realm is None:
            raise RealmRowNotFoundError(
                f"realm '{flag.realm_id}' not found")
        previous = realm.status
        if previous != RealmStatus.SUSPENDED:
            realm.status = RealmStatus.SUSPENDED
            realm.updated_at = utc_now()
            await _seal_bazar(s, realm, "BAZAR_REALM_SUSPENDED",
                              status=realm.status, previous_status=previous)
        return {
            "kind": "suspend_realm",
            "realm_id": realm.realm_id,
            "slug": realm.slug,
            "previous_status": previous,
            "new_status": realm.status,
            "summary": ("realm suspended — members and chains untouched"
                        if previous != RealmStatus.SUSPENDED
                        else "realm was already suspended — no change"),
        }

    # ── The court hook ──────────────────────────────────────────────────

    async def observe_ruling(self, s: AsyncSession,
                             dispute: BazarDisputeModel,
                             deal: Any,
                             ruling: BazarDisputeRulingModel
                             ) -> List[Dict[str, Any]]:
        """Evaluate every sealed ruling for patterns worth a human eye.

        THE COURT'S BARGAIN, THIS SIDE OF IT
        ────────────────────────────────────
        The court calls this INSIDE its ruling transaction, after
        _apply_ruling has moved the counters (disputes_won/lost,
        contested_marks) but before commit. Three obligations follow:

        1. SAME SESSION — we ride the court's ``s``. Opening a second
           session here would either read pre-ruling state (wrong) or
           deadlock SQLite's single writer (worse).
        2. COMPUTE-THEN-ADD — every read and every decision happens
           FIRST; rows are staged in one final batch. A failure mid-
           observation leaves NOTHING half-staged in the court's commit.
        3. NO NETWORK, NO CLOCK SURPRISES — deterministic given the
           rows. The court wraps us in try/except as a safety net; this
           method is written so the net is never needed.

        Ordering note: _apply_ruling increments the herald counters
        BEFORE this runs, so the ladders below evaluate the world as it
        WILL be committed — a herald tipping over a threshold with this
        ruling is flagged by this ruling, not the next one.
        """
        observations: List[Tuple[str, str, str, str,
                                 List[Dict[str, Any]], Optional[str],
                                 Optional[str]]] = []
        # (herald_id, category, severity, summary, evidence, realm_id,
        #  dedupe_scope) — staged as data first (obligation 2).

        buyer = await s.get(BazarHeraldModel, deal.buyer_herald_id)
        seller = await s.get(BazarHeraldModel, deal.seller_herald_id)

        parties: List[Tuple[str, Optional[BazarHeraldModel]]] = [
            ("buyer", buyer), ("seller", seller)]
        for role, party in parties:
            if party is None:
                continue
            staged = self._evaluate_party(party, role, dispute, deal,
                                          ruling)
            observations.extend(staged)

        overturn = await self._evaluate_overturn(s, ruling, deal,
                                                 buyer, seller)
        if overturn is not None:
            observations.append(overturn)

        raised: List[Dict[str, Any]] = []
        for (herald_id, category, severity, summary, evidence,
             realm_id, scope) in observations:
            result = await self.raise_flag(
                herald_id=herald_id, category=category,
                severity=severity, summary=summary, evidence=evidence,
                raised_by="court", realm_id=realm_id,
                dedupe_scope=scope, db=s)
            raised.append(result["flag"])
        return raised

    def _evaluate_party(
            self, party: BazarHeraldModel, role: str,
            dispute: BazarDisputeModel, deal: Any,
            ruling: BazarDisputeRulingModel
            ) -> List[Tuple[str, str, str, str, List[Dict[str, Any]],
                            Optional[str], Optional[str]]]:
        """The two accumulating-counter ladders against one herald.

        Both ladders read counters that _apply_ruling JUST moved, in
        this same uncommitted transaction — so each stage includes the
        counter value as evidence, making the file self-explaining to
        the operator who opens it a month later.
        """
        staged: List[Tuple[str, str, str, str, List[Dict[str, Any]],
                           Optional[str], Optional[str]]] = []
        realm_id = deal.realm_id

        losses = int(party.disputes_lost or 0)
        severity = ladder_severity(REPEAT_LOSS_LADDER, losses)
        if severity is not None:
            staged.append((
                party.herald_id,
                FlagCategory.REPEAT_DISPUTE_LOSS,
                severity,
                (f"{party.display_name} has lost {losses} disputes "
                 f"(latest: ruling {ruling.ruling_id}, "
                 f"{ruling.outcome}). Repeat losses are a pattern a "
                 f"human should weigh, not a number a machine should "
                 f"punish."),
                [
                    evidence_ref("ruling", ruling.ruling_id,
                                 note=f"outcome {ruling.outcome}, "
                                      f"tier {ruling.tier}"),
                    evidence_ref("dispute", dispute.dispute_id),
                    evidence_ref("deal", deal.deal_id,
                                 note=f"{role} side"),
                    evidence_ref("counter", "disputes_lost",
                                 note=str(losses)),
                ],
                realm_id,
                None,   # pattern dedupe: one open file per herald
            ))

        marks = int(party.contested_marks or 0)
        severity = ladder_severity(CONTESTED_LADDER, marks)
        if severity is not None:
            staged.append((
                party.herald_id,
                FlagCategory.CONTESTED_PATTERN,
                severity,
                (f"{party.display_name} carries {marks} contested "
                 f"marks. The fog path marks BOTH parties, so a high "
                 f"count means this herald keeps landing in disputes "
                 f"the system cannot rule cleanly — worth a human's "
                 f"judgement about why."),
                [
                    evidence_ref("ruling", ruling.ruling_id,
                                 note=f"tier {ruling.tier}"),
                    evidence_ref("dispute", dispute.dispute_id),
                    evidence_ref("deal", deal.deal_id,
                                 note=f"{role} side"),
                    evidence_ref("counter", "contested_marks",
                                 note=str(marks)),
                ],
                realm_id,
                None,
            ))
        return staged

    async def _evaluate_overturn(
            self, s: AsyncSession, ruling: BazarDisputeRulingModel,
            deal: Any, buyer: Optional[BazarHeraldModel],
            seller: Optional[BazarHeraldModel]
            ) -> Optional[Tuple[str, str, str, str,
                                List[Dict[str, Any]], Optional[str],
                                Optional[str]]]:
        """An appeal that FLIPS the original outcome is a signal about
        the herald the original ruling favored: they carried a ruling
        that could not stand. Low severity, one file per reversed
        ruling (scoped dedupe), always worth a line in the record.

        We flag only on a genuine flip — an appeal that confirms the
        original outcome says nothing about either party that the
        original ruling didn't already say. The prior ruling is read
        through the court's own session, so a never-committed or
        missing original simply yields no observation (the appeal path
        seals rulings in order, so this is defensive, not expected).
        """
        if not ruling.appeal_of:
            return None
        # ruling_id is a UNIQUE string column — the table's PK is an
        # autoincrement int, so this must be a WHERE, never a s.get().
        prior = (await s.execute(
            select(BazarDisputeRulingModel).where(
                BazarDisputeRulingModel.ruling_id == ruling.appeal_of)
        )).scalar_one_or_none()
        if prior is None:
            return None
        original_outcome = str(prior.outcome or "")
        if not original_outcome or original_outcome == ruling.outcome:
            return None

        favored = self._favored_party(original_outcome, buyer, seller)
        if favored is None:
            return None
        herald_id, display_name = favored

        # Scoped dedupe is forever, not open-only: the same reversal can
        # never file twice, even after its file is resolved. (The pattern
        # ladders above are open-only on purpose — a recurrence of a
        # pattern is a new event; a recurrence of one ruling is not.)
        key = dedupe_key_for(FlagCategory.APPEAL_OVERTURN, herald_id,
                             scope=str(ruling.appeal_of))
        already = (await s.execute(
            select(BazarModerationFlagModel.flag_id)
            .where(BazarModerationFlagModel.dedupe_key == key)
            .limit(1)
        )).scalar_one_or_none()
        if already is not None:
            return None
        return (
            herald_id,
            FlagCategory.APPEAL_OVERTURN,
            FlagSeverity.LOW,
            (f"{display_name} was favored by ruling "
             f"{ruling.appeal_of} ({original_outcome}), which appeal "
             f"ruling {ruling.ruling_id} overturned to "
             f"{ruling.outcome}. Carrying a ruling that could not "
             f"stand is recorded once, at low heat."),
            [
                evidence_ref("ruling", ruling.ruling_id,
                             note=f"appeal outcome {ruling.outcome}"),
                evidence_ref("ruling", str(ruling.appeal_of),
                             note=f"original {original_outcome}, "
                                  f"overturned"),
                evidence_ref("deal", deal.deal_id),
            ],
            deal.realm_id,
            str(ruling.appeal_of),   # scoped: one file per reversal
        )

    @staticmethod
    def _favored_party(outcome: str,
                       buyer: Optional[BazarHeraldModel],
                       seller: Optional[BazarHeraldModel]
                       ) -> Optional[Tuple[str, str]]:
        """Who an outcome favored, as (herald_id, display_name) — or
        None for cancel/contested, which favor nobody."""
        if outcome == "buyer_favored" and buyer is not None:
            return buyer.herald_id, buyer.display_name
        if outcome == "seller_favored" and seller is not None:
            return seller.herald_id, seller.display_name
        return None

    # ── Stats (console cards) ───────────────────────────────────────────

    async def flag_stats(self, herald: BazarHeraldModel,
                         db: Optional[AsyncSession] = None
                         ) -> Dict[str, Any]:
        """The console's moderation card: open load by severity and
        category, resolution throughput for the last 30 days, and the
        most-flagged open files. Every number is a COUNT over real
        rows — an empty cabinet reads as honest zeros."""
        await require_sentinel(herald, db=db)
        ago_30d = utc_now() - SECONDS_30D

        async with _OwnedSession(db) as (s, _):
            open_by_severity: Dict[str, int] = {
                sev: 0 for sev in FLAG_SEVERITIES}
            rows = (await s.execute(
                select(BazarModerationFlagModel.severity,
                       func.count(BazarModerationFlagModel.flag_id))
                .where(BazarModerationFlagModel.status
                       == FlagStatus.OPEN)
                .group_by(BazarModerationFlagModel.severity)
            )).all()
            for severity, count in rows:
                open_by_severity[str(severity)] = int(count)

            open_by_category: Dict[str, int] = {
                cat: 0 for cat in FLAG_CATEGORIES}
            rows = (await s.execute(
                select(BazarModerationFlagModel.category,
                       func.count(BazarModerationFlagModel.flag_id))
                .where(BazarModerationFlagModel.status
                       == FlagStatus.OPEN)
                .group_by(BazarModerationFlagModel.category)
            )).all()
            for category, count in rows:
                open_by_category[str(category)] = int(count)

            open_total = sum(open_by_severity.values())

            resolved_30d = int((await s.execute(
                select(func.count(BazarModerationFlagModel.flag_id))
                .where(BazarModerationFlagModel.status.in_(
                    [FlagStatus.DISMISSED, FlagStatus.ACTED]),
                    BazarModerationFlagModel.resolved_at >= ago_30d)
            )).scalar_one())

            hottest = (await s.execute(
                select(BazarModerationFlagModel)
                .where(BazarModerationFlagModel.status
                       == FlagStatus.OPEN)
                .order_by(desc(BazarModerationFlagModel.raise_count))
                .limit(5)
            )).scalars().all()

            return {
                "open_total": open_total,
                "open_by_severity": open_by_severity,
                "open_by_category": open_by_category,
                "resolved_30d": resolved_30d,
                "hottest": [
                    {"flag_id": f.flag_id,
                     "herald_id": f.herald_id,
                     "category": f.category,
                     "severity": f.severity,
                     "raise_count": f.raise_count,
                     "summary": f.summary}
                    for f in hottest
                ],
            }


# ==============================================================================
# SECTION 7: SINGLETON
# ==============================================================================

flag_service = FlagService()


__all__ = [
    # vocabularies
    "FlagCategory", "FLAG_CATEGORIES",
    "FlagSeverity", "FLAG_SEVERITIES", "severity_rank", "hotter_severity",
    "FlagStatus", "FLAG_STATUSES",
    "FlagAction", "FLAG_ACTIONS",
    # ladders (data, exported so console docs and tests read one table)
    "REPEAT_LOSS_LADDER", "CONTESTED_LADDER", "ladder_severity",
    # errors
    "BazarFlagError", "FlagAlreadyResolvedError",
    "InvalidFlagActionError", "InvalidFlagReasonError",
    "FlagNotRealmScopedError", "FlagNoListingRefError",
    "HeraldNotFoundError", "HeraldBurnedError",
    "ListingNotFoundError", "RealmRowNotFoundError",
    "MembershipNotFoundError",
    "InvalidFlagCategoryError", "InvalidFlagSeverityError",
    # helpers (exported for tests)
    "normalize_evidence", "merge_evidence", "dedupe_key_for",
    "evidence_ref", "require_sentinel",
    # service
    "FlagService", "flag_service",
]
