# -*- coding: utf-8 -*-
"""Custody core — exact arithmetic, locked mutations, anti-fork ledger.

Stage 7 rebuild (founder-approved 2026-11-18). One money core; the service
layer calls into it. Doctrine:

- EXACT ARITHMETIC: all internal money is int64 minor units (10^6 per HCR).
  Conversion from wire values goes through Decimal(str(value)) — never
  binary-float multiplication. A value that cannot be represented exactly
  in 6 decimal places is REFUSED, not rounded.
- LOCKING: every mutation begins by locking the wallet row(s) with
  SELECT ... FOR UPDATE (Postgres). Multi-wallet operations lock in sorted
  wallet_id order — a total order prevents deadlocks. On SQLite the lock
  is a no-op; SQLite serializes writers already.
- ANTI-FORK: the ledger append runs inside the locked transaction, and a
  UNIQUE(wallet_id, prev_entry_hash) constraint makes the database itself
  refuse a forked chain even if a future caller forgets the lock.
- TRANSCRIPT V2: domain-tagged, length-prefixed, integers only. V1
  (float-era) rows verify under the legacy formula and are labelled
  LEGACY_FLOAT_TRANSCRIPT — never re-labelled as v2.
"""
from __future__ import annotations

import hashlib
from decimal import Decimal, InvalidOperation
from typing import Final, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.models.economy import CustodyLedgerEntry, CustodyWallet

__all__ = [
    "MINOR_SCALE",
    "MAX_MINOR",
    "LEDGER_V2_DOMAIN",
    "CustodyArithmeticError",
    "CustodyLockError",
    "to_minor",
    "from_minor",
    "minor_mul_bps",
    "ledger_v2_hash",
    "ledger_v1_hash",
    "genesis_tip",
    "lock_wallets",
    "append_ledger_v2",
]

#: Minor units per whole HCR. 6 decimals, matching the legacy precision.
MINOR_SCALE: Final[int] = 1_000_000

#: int64 ceiling. A balance beyond this is refused, never wrapped.
MAX_MINOR: Final[int] = (1 << 63) - 1

#: Versioned, NUL-terminated domain tag for the v2 ledger transcript.
LEDGER_V2_DOMAIN: Final[bytes] = b"HARMOS:CUSTODY:LEDGER:v2-sha512\x00"


class CustodyArithmeticError(ValueError):
    """A money value cannot be represented exactly. Refused, never rounded."""


class CustodyLockError(RuntimeError):
    """A required wallet row is missing or could not be locked. Fail closed."""


def to_minor(value: object) -> int:
    """Convert a wire amount to int64 minor units, exactly.

    Accepts int, str, Decimal, or float — but floats are stringified first
    (Decimal(str(x))) so the conversion sees the decimal the caller wrote,
    not binary expansion artifacts. More than 6 decimal places is refused.
    """
    if isinstance(value, bool):
        raise CustodyArithmeticError("boolean is not an amount")
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise CustodyArithmeticError(f"not a decimal amount: {value!r}") from exc
    if not dec.is_finite():
        raise CustodyArithmeticError("amount must be finite")
    scaled = dec * MINOR_SCALE
    if scaled != scaled.to_integral_value():
        raise CustodyArithmeticError(
            f"amount {value!r} exceeds 6-decimal precision — refused, not rounded")
    minor = int(scaled)
    if minor < -MAX_MINOR or minor > MAX_MINOR:
        raise CustodyArithmeticError("amount overflows int64 minor units")
    return minor


def from_minor(minor: int) -> str:
    """Render minor units as an exact decimal string (wire display)."""
    if isinstance(minor, bool) or not isinstance(minor, int):
        raise CustodyArithmeticError("minor units must be int")
    sign = "-" if minor < 0 else ""
    whole, frac = divmod(abs(minor), MINOR_SCALE)
    return f"{sign}{whole}.{frac:06d}"


def minor_mul_bps(minor: int, bps: int) -> int:
    """Fee math in integer basis points, rounded HALF-UP at the minor unit.

    The only rounding anywhere in the core: a fee may not divide evenly;
    the rule is explicit, deterministic, and integer-only.
    """
    if minor < 0 or bps < 0:
        raise CustodyArithmeticError("fee inputs must be non-negative")
    num = minor * bps
    return (num + 5_000) // 10_000


def _lp(value: bytes) -> bytes:
    return len(value).to_bytes(8, "big") + value


def ledger_v2_hash(*, prev: str, wallet_id: str, kind: str,
                   amount_minor: int, balance_minor: int, ts: str) -> str:
    """SHA-512 over the domain-tagged, length-prefixed v2 transcript.

    Integers are canonical decimal strings — no floats anywhere.
    """
    payload = b"".join(_lp(v.encode("utf-8")) for v in (
        prev, wallet_id, kind, str(amount_minor), str(balance_minor), ts))
    return hashlib.sha512(LEDGER_V2_DOMAIN + payload).hexdigest()


def ledger_v1_hash(*, prev: str, wallet_id: str, kind: str,
                   amount: float, balance_after: float, ts: str) -> str:
    """The legacy float-era formula. Verification of v1 rows ONLY.

    Never used to write new entries. Kept byte-exact so historical chains
    still verify; labelled LEGACY_FLOAT_TRANSCRIPT wherever reported.
    """
    return hashlib.sha512(
        f"{prev}|{wallet_id}|{kind}|{round(amount, 6)}|{round(balance_after, 6)}|{ts}"
        .encode("utf-8")).hexdigest()


def genesis_tip(wallet_id: str) -> str:
    """The v1 genesis tip. Kept identical so existing chains continue."""
    return hashlib.sha512(
        f"harmos:custody:genesis:{wallet_id}".encode("utf-8")).hexdigest()


async def lock_wallets(db: AsyncSession, wallet_ids: Sequence[str]) -> dict[str, CustodyWallet]:
    """Lock wallet rows in sorted order and return them by id.

    Sorted total order prevents deadlocks between concurrent multi-wallet
    operations. Missing row = CustodyLockError, never a silent skip.
    FOR UPDATE is a no-op on SQLite (single-writer); real on Postgres.
    """
    unique_ids = sorted(set(wallet_ids))
    if not unique_ids:
        raise CustodyLockError("no wallet ids to lock")
    locked: dict[str, CustodyWallet] = {}
    for wid in unique_ids:
        row = (await db.execute(
            select(CustodyWallet)
            .where(CustodyWallet.wallet_id == wid)
            .with_for_update()
        )).scalars().first()
        if row is None:
            raise CustodyLockError(f"wallet {wid} does not exist — refusing mutation")
        locked[wid] = row
    return locked


async def append_ledger_v2(
    db: AsyncSession, wallet: CustodyWallet, *, kind: str,
    amount_minor: int, balance_minor: int, reference: str | None,
    note: str, ts: str, entry_id: str,
) -> CustodyLedgerEntry:
    """Append a v2 ledger entry inside the caller's locked transaction.

    The caller MUST hold the wallet row lock (lock_wallets). The tip is
    read here, inside the lock, so concurrent appends serialize; the
    UNIQUE(wallet_id, prev_entry_hash) constraint is the second ratchet.

    Legacy Float columns are written as exact decimal-derived floats for
    display continuity ONLY; all verification reads the minor columns.
    """
    if amount_minor < 0:
        raise CustodyArithmeticError("ledger amounts are unsigned; kind carries direction")
    tip_row = (await db.execute(
        select(CustodyLedgerEntry.entry_hash)
        .where(CustodyLedgerEntry.wallet_id == wallet.wallet_id)
        .order_by(CustodyLedgerEntry.ts.desc(), CustodyLedgerEntry.entry_id.desc())
        .limit(1)
    )).scalars().first()
    prev = tip_row if tip_row else genesis_tip(wallet.wallet_id)
    entry_hash = ledger_v2_hash(
        prev=prev, wallet_id=wallet.wallet_id, kind=kind,
        amount_minor=amount_minor, balance_minor=balance_minor, ts=ts)
    entry = CustodyLedgerEntry(
        entry_id=entry_id,
        wallet_id=wallet.wallet_id,
        tenant_id=wallet.tenant_id,
        ts=ts,
        kind=kind,
        amount=float(Decimal(amount_minor) / MINOR_SCALE),
        balance_after=float(Decimal(balance_minor) / MINOR_SCALE),
        amount_minor=amount_minor,
        balance_minor=balance_minor,
        transcript_version=2,
        reference=reference,
        note=note[:256],
        prev_entry_hash=prev,
        entry_hash=entry_hash,
    )
    db.add(entry)
    return entry
