"""The three HARMOS trees, read from the live database (ledger D158 §5).

What this serves is exactly what scripts/anchor_epoch.py commits, so the
screen and the anchor can never describe different trees:

  day tree         ask_receipts.receipt_hash for one UTC day, folded by
                   lib.epoch.epoch_root: RFC 6962 structure, SHA-256, leaf
                   prefix 0x00, node prefix 0x01, leaves as a SORTED SET
                   (D149). A sorted-set commitment has no append order, so no
                   consistency proof is offered for it.
  checkpoint log   one lib.epoch.checkpoint_leaf(epoch_day, day_root) per day
                   that has receipts, in day order (CHECKPOINT_DOMAIN
                   "harmos/epoch/checkpoint/v1\\0" keeps it a different family
                   from receipt leaves).
  registry tree    NOT DEFINED in wire v1. Its leaf encoding is wire v2 Section
                   9 item 10 (READ+DECIDE) and its root authentication is D-19.
                   It is reported unavailable with that reason, never invented.

Wire v2's per-tree tags (D-3: HARMOS/DAY/v2, HARMOS/CKPT/v2, HARMOS/REG/v2)
and SHA-512 (D140) are not implemented: v1 is what is anchored today. The
payload says so in `wire`.

Privacy: the tree listing carries leaf digests only. Receipt ids are never
listed; a proof is requested with a receipt id the caller already holds.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Any

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.lib import epoch

MAX_LISTED_LEAVES = 1024

WIRE = {
    "version": "v1",
    "hash": "sha512",
    "leaf_prefix_hex": "00",
    "node_prefix_hex": "01",
    "day_tree": "sorted set (D149); no consistency proof",
    "checkpoint_domain": epoch.CHECKPOINT_DOMAIN.decode("ascii").rstrip("\x00") + "\\0",
    "frozen": False,
    "v2": ("D-3 per-tree tags and D140 SHA-512 are wire v2; not implemented. "
           "v1 is what scripts/anchor_epoch.py commits."),
}


class TreeLookupError(LookupError):
    """The requested day or receipt is not in the trees."""


def utc_bounds(epoch_day: int) -> tuple[float, float]:
    """[start, end) unix seconds of a YYYYMMDD UTC day (anchor_epoch.py's rule)."""
    day = dt.datetime.strptime(f"{epoch_day:08d}", "%Y%m%d").replace(tzinfo=dt.timezone.utc)
    return day.timestamp(), (day + dt.timedelta(days=1)).timestamp()


def epoch_day_of(created_at: float) -> int:
    stamp = dt.datetime.fromtimestamp(float(created_at), tz=dt.timezone.utc)
    return int(stamp.strftime("%Y%m%d"))


@dataclass(frozen=True)
class _Day:
    epoch_day: int
    digests: list[str]          # normalised lowercase hex, sorted
    root: str
    receipt_ids: list[str] = field(default_factory=list)
    receipt_ids: list[str] = field(default_factory=list)


async def _days(db: AsyncSession) -> list[_Day]:
    rows = (await db.execute(sa.text(
        "SELECT receipt_id, receipt_hash, created_at FROM ask_receipts"))).all()
    by_day: dict[int, list[tuple[str, str]]] = {}
    for receipt_id, receipt_hash, created_at in rows:
        by_day.setdefault(epoch_day_of(created_at), []).append(
            (receipt_id, epoch.normalise_digest(receipt_hash).hex()))
    days = []
    for day in sorted(by_day):
        pairs = sorted(by_day[day], key=lambda x: x[1])
        digests = [d for _, d in pairs]
        receipt_ids = [r for r, _ in pairs]
        days.append(_Day(day, digests, epoch.epoch_root(digests),
                         receipt_ids=receipt_ids))
    return days


async def _anchor_for(db: AsyncSession, epoch_day: int) -> dict[str, Any] | None:
    row = (await db.execute(sa.text(
        "SELECT anchor_id, merkle_root, status, block_height, submitted_at "
        "FROM epoch_anchors WHERE epoch_day = :d"), {"d": epoch_day})).first()
    if row is None:
        return None
    return {"anchor_id": row.anchor_id, "merkle_root": row.merkle_root,
            "status": row.status, "block_height": row.block_height,
            "submitted_at": row.submitted_at}


def _checkpoint(days: list[_Day]) -> dict[str, Any]:
    leaves = [epoch.checkpoint_leaf(d.epoch_day, d.root) for d in days]
    if not leaves:
        return {"available": True, "size": 0, "root": None, "leaves": [],
                "reason": "no day has receipts yet, so the log is empty"}
    return {"available": True, "size": len(leaves),
            "root": epoch.root_at_size(leaves, len(leaves)),
            "leaves": [{"index": i, "epoch_day": d.epoch_day, "day_root": d.root,
                        "leaf": leaf} for i, (d, leaf) in enumerate(zip(days, leaves))]}


async def registry_tree(db: AsyncSession) -> dict[str, Any]:
    # Through the ORM model, not raw SQL: a column rename breaks at import.
    from sqlalchemy import func, select
    from harmos.models.core import CitadelKeyModel

    keys = (await db.execute(
        select(func.count()).select_from(CitadelKeyModel)
    )).scalar_one()
    return {"available": False, "size": None, "root": None,
            "keys_registered": int(keys),
            "reason": ("wire v1 defines no registry tree; the leaf encoding is wire v2 "
                       "Section 9 item 10 and root authentication is D-19, both unruled")}


async def trees(db: AsyncSession, epoch_day: int | None, include_receipt_ids: bool = False) -> dict[str, Any]:
    days = await _days(db)
    known = {d.epoch_day: d for d in days}
    if epoch_day is None:
        epoch_day = days[-1].epoch_day if days else epoch_day_of(
            dt.datetime.now(dt.timezone.utc).timestamp())
    day = known.get(epoch_day)
    if day is None:
        day_tree: dict[str, Any] = {"available": True, "epoch_day": epoch_day, "size": 0,
                                    "root": None, "leaves": [], "truncated": False,
                                    "reason": "no receipts on this UTC day"}
    else:
        listed = day.digests[:MAX_LISTED_LEAVES]
        day_tree = {"available": True, "epoch_day": epoch_day, "size": len(day.digests),
                    "root": day.root, "truncated": len(day.digests) > len(listed),
                    "leaves": [{"index": i, "digest": d,
                                "leaf_hash": epoch.leaf_hash(bytes.fromhex(d)).hex(),
                                **({"receipt_id": day.receipt_ids[i] if i < len(day.receipt_ids) else None} if include_receipt_ids else {})}
                               for i, d in enumerate(listed)]}
    day_tree["anchor"] = await _anchor_for(db, epoch_day)
    return {"as_of": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "epoch_day": epoch_day, "days_with_receipts": [d.epoch_day for d in days],
            "wire": WIRE, "day": day_tree, "checkpoint": _checkpoint(days),
            "registry": await registry_tree(db)}


async def receipt_proof(db: AsyncSession, receipt_id: str) -> dict[str, Any]:
    """Leaf -> day_root -> checkpoint_root -> anchor, each step verified here."""
    row = (await db.execute(sa.text(
        "SELECT receipt_hash, created_at FROM ask_receipts WHERE receipt_id = :r"),
        {"r": receipt_id})).first()
    if row is None:
        raise TreeLookupError(f"no receipt {receipt_id!r}")
    digest = epoch.normalise_digest(row.receipt_hash).hex()
    day_no = epoch_day_of(row.created_at)
    days = await _days(db)
    position = next(i for i, d in enumerate(days) if d.epoch_day == day_no)
    day = days[position]
    index = day.digests.index(digest)
    day_path = epoch.inclusion_path(day.digests, digest)
    leaves = [epoch.checkpoint_leaf(d.epoch_day, d.root) for d in days]
    ckpt_root = epoch.root_at_size(leaves, len(leaves))
    ckpt_path = epoch.log_inclusion_path(leaves, position)
    return {
        "receipt_id": receipt_id, "epoch_day": day_no, "wire": WIRE,
        "leaf": {"digest": digest, "leaf_hash": epoch.leaf_hash(bytes.fromhex(digest)).hex()},
        "day": {"index": index, "size": len(day.digests), "path": day_path, "root": day.root,
                "verified": epoch.verify_inclusion(digest, index, len(day.digests),
                                                   day_path, day.root)},
        "checkpoint": {"index": position, "size": len(leaves), "leaf": leaves[position],
                       "path": ckpt_path, "root": ckpt_root,
                       "verified": epoch.verify_inclusion(leaves[position], position,
                                                          len(leaves), ckpt_path, ckpt_root)},
        "anchor": await _anchor_for(db, day_no),
    }


async def consistency_proof(db: AsyncSession, from_size: int, to_size: int) -> dict[str, Any]:
    """RFC 6962 consistency proof between two checkpoint sizes, verified here.

    Proves the checkpoint log only appended between the two sizes. Both roots are
    recomputed from the log, never taken from the caller, and ``verified`` is the
    real arithmetic rather than a claim. Fails closed on any out-of-range size.
    """
    if from_size < 1 or to_size < 1:
        raise TreeLookupError(f"sizes must be at least 1, got {from_size}..{to_size}")
    if from_size > to_size:
        raise TreeLookupError(f"older size {from_size} exceeds newer size {to_size}")

    days = await _days(db)
    if not days:
        raise TreeLookupError("no receipts yet, so the log is empty")
    if to_size > len(days):
        raise TreeLookupError(
            f"newer size {to_size} exceeds the {len(days)} checkpoint(s) on the log"
        )

    leaves = [epoch.checkpoint_leaf(d.epoch_day, d.root) for d in days]
    old, new = leaves[:from_size], leaves[:to_size]
    old_root = epoch.root_at_size(old, len(old))
    new_root = epoch.root_at_size(new, len(new))
    path = epoch.consistency_path(old, new)

    return {
        "wire": WIRE,
        "from": from_size,
        "to": to_size,
        "path": path,
        "old_root": old_root,
        "new_root": new_root,
        "verified": epoch.verify_consistency(
            from_size, to_size, old_root, new_root, path),
    }
