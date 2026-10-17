# -*- coding: utf-8 -*-
"""
Harmos BAZAR Trust Vocabulary — the shared trust-block plane (Phase 22)
========================================================================
USPTO Patent Application #63/915,788

Every public surface that shows a herald now speaks ONE trust language:
the listing card on the square, the m04 listing page, the m03 passport,
the leaderboard, and the self-view. This module is that language.

Why a standalone module (the import-graph note):
    bazar_reputation imports bazar_deals (deal observers); bazar_deals
    must NOT import bazar_reputation back. Trust tags are needed by BOTH
    (search cards in deals, passport in reputation). The vocabulary
    therefore lives here — it imports only models and the shared session
    helper, so any service may import it and none can cycle.

Doctrine:
    * Tags are DERIVED, never stored. They are recomputed at read time
      from the same sealed fields the Verdict is read from — a tag can
      never drift from the ledger because it IS the ledger, projected.
    * The Verdict still moves only via apply_verdict_delta. Tags move
      nothing; they READ.
    * Three tags, fixed thresholds, public rules. A buyer should be able
      to predict a seller's tags before opening the card — trust that
      requires an explanation page is not trust.
    * Honest absence: a brand-new herald carries VERIFY BEFORE PAY, not
      a blank. Silence would look like endorsement.

The three tags (the whole vocabulary — there is no fourth):

    SCAM ALERT        ≥1 OPEN moderation flag on the herald. The flag
                      cabinet is the sentinel's file; an open file means
                      a human has been asked to look and hasn't cleared
                      it. Overrides everything — a high Verdict with an
                      open flag is STILL a scam alert, because access
                      moderation and chain reputation are different axes
                      and the buyer deserves the darker one.

    HARMOS VERIFIED   verdict ≥ 70 AND sealed_deals ≥ 3 AND
                      disputes_lost = 0 AND zero open flags. Earned,
                      never granted: three clean sealed deals and a
                      ledger-lifted Verdict is the floor.

    VERIFY BEFORE PAY verdict < 60 OR sealed_deals < 3 (when neither of
                      the above applies). The default state of the
                      unproven — the honest "this passport is young or
                      middling; use the room, seal the proof, don't
                      freelance the payment."

A herald between the rails (verdict 60-69, ≥3 deals, no losses, no
flags) carries NO tag — the ledger speaks well enough on its own.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Iterable, List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.models.bazar import (
    BazarHeraldModel,
    BazarModerationFlagModel,
)
from harmos.services.bazar_auth import _OwnedSession

logger = logging.getLogger("harmos.bazar.trust")

# ==============================================================================
# SECTION 0: THE TAG IDS + THRESHOLDS — public law, changed by deed
# ==============================================================================

TAG_SCAM_ALERT = "scam_alert"
TAG_HARMOS_VERIFIED = "harmos_verified"
TAG_VERIFY_BEFORE_PAY = "verify_before_pay"

#: Ordered worst-first — the frontend renders in exactly this order.
TAG_ORDER = (TAG_SCAM_ALERT, TAG_HARMOS_VERIFIED, TAG_VERIFY_BEFORE_PAY)

TRUST_VERIFIED_MIN_VERDICT = 70   # ledger-lifted well past the 50 birth
TRUST_VERIFIED_MIN_DEALS = 3      # three clean seals — the vouch window
TRUST_WARM_VERDICT = 60           # below this, caution is the honest tag
TRUST_WARM_MIN_DEALS = 3          # below this, the passport is young


# ==============================================================================
# SECTION 1: THE PURE PROJECTION — fields in, tags out
# ==============================================================================

def compute_trust_tags(verdict: int, sealed_deals: int,
                       disputes_lost: int, flags_open: int) -> List[str]:
    """The tag rule, pure and total. Every caller — search cards, public
    cards, passports, leaderboards, the self-view — gets its tags from
    THIS function, so two surfaces can never disagree about one herald.

    Worst-first ordering: a herald who somehow earns both a flag and a
    verified record shows SCAM ALERT first — the darker axis always
    leads."""
    tags: List[str] = []

    if flags_open >= 1:
        tags.append(TAG_SCAM_ALERT)

    if (verdict >= TRUST_VERIFIED_MIN_VERDICT
            and sealed_deals >= TRUST_VERIFIED_MIN_DEALS
            and disputes_lost == 0
            and flags_open == 0):
        tags.append(TAG_HARMOS_VERIFIED)
    elif flags_open == 0 and (
            verdict < TRUST_WARM_VERDICT
            or sealed_deals < TRUST_WARM_MIN_DEALS):
        # The caution tag never shares the card with an open flag —
        # SCAM ALERT already said the darker thing.
        tags.append(TAG_VERIFY_BEFORE_PAY)

    return tags


def trust_block(verdict: int, sealed_deals: int, disputes_lost: int,
                kept_word_pct: float, flags_open: int) -> Dict[str, Any]:
    """The wire block every surface embeds. Self-describing: the raw
    numbers ride alongside the tags so any client can audit the rule
    against the ledger fields without re-deriving anything in secret."""
    tags = compute_trust_tags(verdict, sealed_deals, disputes_lost,
                              flags_open)
    return {
        "verdict": verdict,
        "sealed_deals": sealed_deals,
        "disputes_lost": disputes_lost,
        "kept_word_pct": kept_word_pct,
        "flags_open": flags_open,
        "verified": TAG_HARMOS_VERIFIED in tags,
        "tags": tags,
        # The rules, published with the block — a client never has to
        # guess which law produced the tag.
        "rules": {
            "verified": {
                "verdict_gte": TRUST_VERIFIED_MIN_VERDICT,
                "sealed_deals_gte": TRUST_VERIFIED_MIN_DEALS,
                "disputes_lost_eq": 0,
                "flags_open_eq": 0,
            },
            "verify_before_pay": {
                "verdict_lt": TRUST_WARM_VERDICT,
                "sealed_deals_lt": TRUST_WARM_MIN_DEALS,
            },
            "scam_alert": {"flags_open_gte": 1},
        },
    }


def herald_trust_block(herald: BazarHeraldModel,
                       flags_open: int) -> Dict[str, Any]:
    """trust_block() read straight off a herald row — the shape every
    service call sites actually holds."""
    return trust_block(
        verdict=int(herald.verdict or 0),
        sealed_deals=int(herald.sealed_deals or 0),
        disputes_lost=int(herald.disputes_lost or 0),
        kept_word_pct=float(herald.kept_word_pct),
        flags_open=int(flags_open),
    )


# ==============================================================================
# SECTION 2: THE FLAG COUNTER — the one query the tags need
# ==============================================================================
#
# Tags read exactly one thing outside the herald row: how many OPEN
# moderation flags the herald carries. Two shapes — one herald (passport,
# card, self-view) and a batch (search pages, leaderboards) so a 24-card
# shelf costs ONE extra query, not twenty-four.

async def open_flag_count(herald_id: str,
                          db: Optional[AsyncSession] = None) -> int:
    """Open moderation files against one herald. 0 is the common case;
    the query is an indexed COUNT on (herald_id, status)."""
    async with _OwnedSession(db) as (s, _):
        return int((await s.execute(
            select(func.count(BazarModerationFlagModel.flag_id)).where(
                BazarModerationFlagModel.herald_id == herald_id,
                BazarModerationFlagModel.status == "open")
        )).scalar_one())


async def open_flag_counts(herald_ids: Iterable[str],
                           db: Optional[AsyncSession] = None
                           ) -> Dict[str, int]:
    """Batch form: herald_id → open flag count for every id asked.
    Ids with no open flags appear with 0 — callers never handle None."""
    ids = [h for h in dict.fromkeys(herald_ids) if h]
    counts: Dict[str, int] = {h: 0 for h in ids}
    if not ids:
        return counts
    async with _OwnedSession(db) as (s, _):
        rows = (await s.execute(
            select(
                BazarModerationFlagModel.herald_id,
                func.count(BazarModerationFlagModel.flag_id),
            ).where(
                BazarModerationFlagModel.herald_id.in_(ids),
                BazarModerationFlagModel.status == "open",
            ).group_by(BazarModerationFlagModel.herald_id)
        )).all()
        for herald_id, n in rows:
            counts[str(herald_id)] = int(n)
    return counts


async def herald_trust(herald: BazarHeraldModel,
                       db: Optional[AsyncSession] = None
                       ) -> Dict[str, Any]:
    """The one-call convenience: flag count + block for a single herald
    (passport, listing card seller, self-view)."""
    flags = await open_flag_count(herald.herald_id, db=db)
    return herald_trust_block(herald, flags)


async def herald_trust_map(heralds: Iterable[BazarHeraldModel],
                           db: Optional[AsyncSession] = None
                           ) -> Dict[str, Dict[str, Any]]:
    """The batch convenience: herald_id → trust block for a page of
    sellers (search) or a leaderboard, one flag query total."""
    herald_list = list(heralds)
    counts = await open_flag_counts(
        [h.herald_id for h in herald_list], db=db)
    return {
        h.herald_id: herald_trust_block(h, counts.get(h.herald_id, 0))
        for h in herald_list
    }


__all__ = [
    # Tag ids + ordering
    "TAG_SCAM_ALERT", "TAG_HARMOS_VERIFIED", "TAG_VERIFY_BEFORE_PAY",
    "TAG_ORDER",
    # Thresholds (public law)
    "TRUST_VERIFIED_MIN_VERDICT", "TRUST_VERIFIED_MIN_DEALS",
    "TRUST_WARM_VERDICT", "TRUST_WARM_MIN_DEALS",
    # Pure projection
    "compute_trust_tags", "trust_block", "herald_trust_block",
    # Flag queries
    "open_flag_count", "open_flag_counts",
    # Conveniences
    "herald_trust", "herald_trust_map",
]
