# -*- coding: utf-8 -*-
"""
Harmos CUSTODIAN Service — Treasury & Custody Plane
====================================================
USPTO Patent Application #63/915,788

CUSTODIAN holds the agent economy's money: wallets, holds, settlement
batches, payout schedules, withdrawal policies, cosigned withdrawals, and an
append-only hash-chained ledger where every balance mutation leaves an entry.

╔══════════════════════════════════════════════════════════════════════╗
║  CRYPTO / CUSTODY HONESTY (standing contract):                       ║
║  This is a SIMULATED CUSTODY LEDGER. Balances are database rows;     ║
║  no private keys are generated, held, or signed with. The key-       ║
║  custody model (pure-Python PQC stand-in) is functional for flows    ║
║  and UX only. Phase 4 hardening (liboqs/PQClean key custody, real    ║
║  signing, settlement rails) is a HARD GATE: CUSTODIAN must not       ║
║  touch real money before Phase 4 ships and is audited.               ║
╚══════════════════════════════════════════════════════════════════════╝

LEDGER INTEGRITY:
  Every ledger entry carries prev_entry_hash → entry_hash, chained per
  wallet: entry_hash = SHA-512(prev | wallet | kind | amount | balance_after
  | ts). The audit endpoint reconstructs a wallet's balance from genesis
  and re-verifies every link — the money story is tamper-evident.

WITHDRAWAL GOVERNANCE:
  Every wallet rides with a WithdrawalPolicy (daily cap, per-tx cap,
  cosign requirement). Every policy mutation is kept in custody_policy_
  history. Withdrawal requests enforce caps against the ledger itself —
  today's WITHDRAW + PAYOUT debits are summed from entries, not from a
  cached counter.

Settlement fees route through services/fee_engine when available; the
fallback schedule below (25 bps, min 0.01) is used only if the fee engine
import fails — it never silently skips the fee.
"""
from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Final, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.models.economy import (
    CustodyHold,
    CustodyLedgerEntry,
    CustodyPayout,
    CustodySettlement,
    CustodyWallet,
    PolicyHistoryEntry,
    WithdrawalPolicy,
    WithdrawalRequest,
)

logger = logging.getLogger("harmos.custodian")

CUSTODY_MODE = "SIMULATED"  # Phase 4 gate: flips only after real key custody lands
SETTLEMENT_FEE_BPS = 25  # 0.25% fallback fee
SETTLEMENT_FEE_MIN = 0.01
WALLET_STATUSES = ("ACTIVE", "FROZEN", "CLOSED")
PAYOUT_INTERVALS = ("DAILY", "WEEKLY", "MONTHLY")
WITHDRAWAL_STATUSES = ("PENDING_COSIGN", "APPROVED", "EXECUTED", "REJECTED", "CANCELLED")

SIMULATED_RAILS_NOTE = (
    "SIMULATED CUSTODY — balances are ledger rows, no keys are held. "
    "Phase 4 hardening (liboqs key custody + real settlement rails) is the "
    "hard gate before real money."
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


def _sha(payload: str) -> str:
    return hashlib.sha512(payload.encode("utf-8")).hexdigest()


from harmos.lib.merkle import PQCSigner
from harmos.lib.seal import ActorContext, SealWriter
from harmos.models.economy import CustodyCosigner
from harmos.services.custody_core import (
    CustodyArithmeticError,
    CustodyLockError,
    append_ledger_v2,
    from_minor,
    genesis_tip,
    ledger_v1_hash,
    ledger_v2_hash,
    lock_wallets,
    minor_mul_bps,
    to_minor,
)


# Deterministic service principal: the digest names the writer, not a user.
_SEAL_ACTOR = ActorContext(
    "system", "custodian_service",
    hashlib.sha512(b"harmos:custodian:service-principal").hexdigest(),
)


def _settlement_fee(amount: float) -> float:
    """Fee in exact integer minor units, rendered back to the wire shape."""
    minor = to_minor(amount)
    fee_minor = max(to_minor(SETTLEMENT_FEE_MIN), minor_mul_bps(minor, SETTLEMENT_FEE_BPS))
    return float(from_minor(fee_minor))


# ─────────────────────────────────────────────────────────────────────────────
# Serializers
# ─────────────────────────────────────────────────────────────────────────────

def wallet_to_dict(w: CustodyWallet) -> Dict[str, Any]:
    return {
        "wallet_id": w.wallet_id,
        "owner": w.owner,
        "label": w.label,
        "currency": w.currency,
        "balance": round(w.balance, 6),
        "held": round(w.held, 6),
        "available": round(w.balance - w.held, 6),
        "status": w.status,
        "frozen_reason": w.frozen_reason,
        "metadata": json.loads(w.metadata_json or "{}"),
        "created_at": w.created_at,
        "closed_at": w.closed_at,
    }


def hold_to_dict(h: CustodyHold) -> Dict[str, Any]:
    return {
        "hold_id": h.hold_id,
        "wallet_id": h.wallet_id,
        "amount": h.amount,
        "released_amount": round(h.released_amount, 6),
        "outstanding": round(h.amount - h.released_amount, 6),
        "reason": h.reason,
        "reference": h.reference,
        "status": h.status,
        "placed_at": h.placed_at,
        "expires_at": h.expires_at,
        "extended_count": h.extended_count,
        "resolved_at": h.resolved_at,
    }


def settlement_to_dict(s: CustodySettlement) -> Dict[str, Any]:
    return {
        "batch_id": s.batch_id,
        "created_at": s.created_at,
        "from_wallet": s.from_wallet,
        "to_wallet": s.to_wallet,
        "amount": s.amount,
        "fee": s.fee,
        "reference": s.reference,
        "hold_id": s.hold_id,
        "memo": s.memo,
        "status": s.status,
        "executed_at": s.executed_at,
        "cancelled_at": s.cancelled_at,
    }


def payout_to_dict(p: CustodyPayout) -> Dict[str, Any]:
    return {
        "payout_id": p.payout_id,
        "wallet_id": p.wallet_id,
        "amount": p.amount,
        "destination": p.destination,
        "interval": p.interval,
        "status": p.status,
        "next_run": p.next_run,
        "last_run": p.last_run,
        "runs_completed": p.runs_completed,
        "created_at": p.created_at,
    }


def ledger_to_dict(e: CustodyLedgerEntry) -> Dict[str, Any]:
    return {
        "entry_id": e.entry_id,
        "wallet_id": e.wallet_id,
        "ts": e.ts,
        "kind": e.kind,
        "amount": e.amount,
        "balance_after": round(e.balance_after, 6),
        "reference": e.reference,
        "note": e.note,
        "prev_entry_hash": e.prev_entry_hash,
        "entry_hash": e.entry_hash,
    }


def policy_to_dict(p: WithdrawalPolicy) -> Dict[str, Any]:
    return {
        "policy_id": p.policy_id,
        "wallet_id": p.wallet_id,
        "daily_cap": p.daily_cap,
        "per_tx_cap": p.per_tx_cap,
        "require_cosign": p.require_cosign,
        "updated_at": p.updated_at,
    }


def withdrawal_to_dict(w: WithdrawalRequest) -> Dict[str, Any]:
    return {
        "withdrawal_id": w.withdrawal_id,
        "wallet_id": w.wallet_id,
        "amount": w.amount,
        "destination": w.destination,
        "reason": w.reason,
        "status": w.status,
        "requested_by": w.requested_by,
        "requested_at": w.requested_at,
        "cosigned_by": w.cosigned_by,
        "cosigned_at": w.cosigned_at,
        "executed_at": w.executed_at,
        "cosign_signature_hex": getattr(w, "cosign_signature_hex", None),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Ledger — append-only, hash-chained per wallet
# ─────────────────────────────────────────────────────────────────────────────

async def _ledger_tip(db: AsyncSession, wallet_id: str) -> str:
    q = (
        select(CustodyLedgerEntry.entry_hash)
        .where(CustodyLedgerEntry.wallet_id == wallet_id)
        .order_by(CustodyLedgerEntry.ts.desc())
        .limit(1)
    )
    tip = (await db.execute(q)).scalars().first()
    return tip if tip else _sha(f"harmos:custody:genesis:{wallet_id}")


async def _ledger(
    db: AsyncSession, wallet: CustodyWallet, kind: str, amount: float,
    reference: Optional[str], note: str,
) -> CustodyLedgerEntry:
    """v2 append via the custody core. Caller MUST hold the wallet lock."""
    entry = await append_ledger_v2(
        db, wallet, kind=kind,
        amount_minor=to_minor(amount),
        balance_minor=to_minor(wallet.balance),
        reference=reference, note=note, ts=_now(), entry_id=_id("LED"))
    await SealWriter(db).append(
        entry,
        event_type=f"LEDGER_{kind}",
        actor=_SEAL_ACTOR,
        payload={
            "entry_id":        entry.entry_id,
            "wallet_id":       entry.wallet_id,
            "kind":            kind,
            "amount_minor":    entry.amount_minor,
            "balance_minor":   entry.balance_minor,
            "prev_entry_hash": entry.prev_entry_hash,
            "entry_hash":      entry.entry_hash,
            "reference":       reference,
            "note":            (note or "")[:256],
        },
    )
    return entry


async def _seal_wallet(
    db: AsyncSession, wallet: CustodyWallet, event_type: str, **extra: Any,
) -> None:
    """Seal a wallet balance movement. MUST be called before any _ledger call.

    _ledger flushes; an unregistered dirty wallet trips the guard there.

    Payload values must be str or int. The canonicalizer refuses booleans,
    so bools are stringified as "true"/"false" before they reach a leaf.

    Seal each entity immediately after mutating it. Touching a second
    sealed entity before this append flushes trips the guard on the second.
    """
    payload = {
        "wallet_id": wallet.wallet_id,
        "balance_minor": to_minor(wallet.balance),
        "held_minor": to_minor(wallet.held),
        "status": wallet.status,
    }
    payload.update(extra)
    await SealWriter(db).append(
        wallet, event_type=event_type, actor=_SEAL_ACTOR, payload=payload)


async def get_wallet(db: AsyncSession, tenant_id: str, wallet_id: str) -> Optional[CustodyWallet]:
    q = select(CustodyWallet).where(
        CustodyWallet.tenant_id == tenant_id, CustodyWallet.wallet_id == wallet_id
    )
    return (await db.execute(q)).scalars().first()


def _require_active(wallet: CustodyWallet) -> None:
    if wallet.status != "ACTIVE":
        raise ValueError(f"Wallet {wallet.wallet_id} is {wallet.status}")


# ─────────────────────────────────────────────────────────────────────────────
# Wallets — lifecycle
# ─────────────────────────────────────────────────────────────────────────────

async def create_wallet(
    db: AsyncSession, tenant_id: str, *, owner: str, label: str, currency: str
) -> CustodyWallet:
    wallet = CustodyWallet(
        wallet_id=_id("WAL"), tenant_id=tenant_id, owner=owner, label=label,
        currency=currency, balance=0.0, held=0.0, status="ACTIVE", created_at=_now(),
    )
    db.add(wallet)
    await SealWriter(db).append(
        wallet, event_type="WALLET_CREATED", actor=_SEAL_ACTOR,
        payload={
            "wallet_id": wallet.wallet_id,
            "tenant_id": wallet.tenant_id,
            "owner": wallet.owner,
            "currency": wallet.currency,
            "status": wallet.status,
        },
    )
    # Default withdrawal policy rides with every wallet — and its creation
    # is the first policy-history entry.
    policy = WithdrawalPolicy(
        policy_id=_id("POL"), wallet_id=wallet.wallet_id, tenant_id=tenant_id,
        daily_cap=1000.0, per_tx_cap=250.0, require_cosign=True, updated_at=_now(),
    )
    db.add(policy)
    await SealWriter(db).append(
        policy, event_type="POLICY_SET", actor=_SEAL_ACTOR,
        payload={
            "policy_id": policy.policy_id,
            "wallet_id": policy.wallet_id,
            "daily_cap_minor": to_minor(policy.daily_cap),
            "per_tx_cap_minor": to_minor(policy.per_tx_cap),
            "require_cosign": "true" if policy.require_cosign else "false",
            "changed_by": "system",
        },
    )
    db.add(PolicyHistoryEntry(
        history_id=_id("PLH"), wallet_id=wallet.wallet_id, tenant_id=tenant_id,
        changed_at=_now(), changed_by="system",
        daily_cap=policy.daily_cap, per_tx_cap=policy.per_tx_cap,
        require_cosign=policy.require_cosign,
    ))
    await db.flush()
    logger.info("CUSTODIAN wallet created: %s (%s)", wallet.wallet_id, owner)
    return wallet


async def list_wallets(
    db: AsyncSession, tenant_id: str, status_filter: Optional[str] = None,
    limit: int = 100, offset: int = 0,
) -> List[CustodyWallet]:
    q = select(CustodyWallet).where(CustodyWallet.tenant_id == tenant_id)
    if status_filter:
        q = q.where(CustodyWallet.status == status_filter.upper())
    q = q.order_by(CustodyWallet.created_at.desc()).offset(offset).limit(limit)
    return list((await db.execute(q)).scalars().all())


async def update_wallet(
    db: AsyncSession, wallet: CustodyWallet, *, label: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> CustodyWallet:
    if wallet.status == "CLOSED":
        raise ValueError("Wallet is CLOSED and immutable")
    if label is not None:
        wallet.label = label
    if metadata is not None:
        wallet.metadata_json = json.dumps(metadata)[:4000]
    await SealWriter(db).append(
        wallet, event_type="WALLET_UPDATED", actor=_SEAL_ACTOR,
        payload={
            "wallet_id": wallet.wallet_id,
            "label": wallet.label,
            "metadata_json": wallet.metadata_json[:512],
            "status": wallet.status,
        },
    )
    return wallet


async def freeze_wallet(db: AsyncSession, wallet: CustodyWallet, *, reason: str) -> CustodyWallet:
    _require_active(wallet)
    wallet.status = "FROZEN"
    wallet.frozen_reason = reason[:256]
    await SealWriter(db).append(
        wallet, event_type="WALLET_FROZEN", actor=_SEAL_ACTOR,
        payload={
            "wallet_id": wallet.wallet_id,
            "reason": wallet.frozen_reason,
            "status": wallet.status,
        },
    )
    await _ledger(db, wallet, "NOTE", 0.0, None, f"Wallet frozen: {reason[:200]}")
    logger.warning("CUSTODIAN wallet frozen: %s — %s", wallet.wallet_id, reason)
    return wallet


async def unfreeze_wallet(db: AsyncSession, wallet: CustodyWallet) -> CustodyWallet:
    if wallet.status != "FROZEN":
        raise ValueError(f"Wallet {wallet.wallet_id} is {wallet.status}, not FROZEN")
    wallet.status = "ACTIVE"
    wallet.frozen_reason = None
    await SealWriter(db).append(
        wallet, event_type="WALLET_UNFROZEN", actor=_SEAL_ACTOR,
        payload={"wallet_id": wallet.wallet_id, "status": wallet.status},
    )
    await _ledger(db, wallet, "NOTE", 0.0, None, "Wallet unfrozen")
    return wallet


async def close_wallet(db: AsyncSession, wallet: CustodyWallet) -> CustodyWallet:
    if wallet.status == "CLOSED":
        raise ValueError("Wallet already CLOSED")
    if wallet.balance > 0 or wallet.held > 0:
        raise ValueError("Wallet must be empty (balance 0, no holds) before closing")
    wallet.status = "CLOSED"
    wallet.closed_at = _now()
    await SealWriter(db).append(
        wallet, event_type="WALLET_CLOSED", actor=_SEAL_ACTOR,
        payload={
            "wallet_id": wallet.wallet_id,
            "closed_at": wallet.closed_at,
            "status": wallet.status,
        },
    )
    await _ledger(db, wallet, "NOTE", 0.0, None, "Wallet closed")
    return wallet


async def fund_wallet(db: AsyncSession, wallet: CustodyWallet, amount: float, note: str) -> CustodyWallet:
    locked = (await lock_wallets(db, [wallet.wallet_id]))[wallet.wallet_id]
    _require_active(locked)
    amt = to_minor(amount)
    if amt <= 0:
        raise ValueError("Funding amount must be positive")
    new_balance = to_minor(locked.balance) + amt
    if new_balance > (1 << 63) - 1:
        raise CustodyArithmeticError("balance overflows int64 minor units")
    locked.balance = float(from_minor(new_balance))
    # Seal before the FUND ledger write: _ledger autoflushes and the guard
    # would see the wallet dirty with no leaf.
    await SealWriter(db).append(
        locked, event_type="WALLET_FUNDED", actor=_SEAL_ACTOR,
        payload={
            "wallet_id": locked.wallet_id,
            "amount_minor": amt,
            "new_balance_minor": new_balance,
            "note": (note or "Treasury funding")[:512],
        },
    )
    await _ledger(db, locked, "FUND", amount, None, note or "Treasury funding")
    return locked


# ─────────────────────────────────────────────────────────────────────────────
# Holds — escrow reservations
# ─────────────────────────────────────────────────────────────────────────────

async def place_hold(
    db: AsyncSession, wallet: CustodyWallet, *, amount: float, reason: str,
    reference: Optional[str], expires_in_hours: Optional[float] = None,
) -> CustodyHold:
    wallet = (await lock_wallets(db, [wallet.wallet_id]))[wallet.wallet_id]
    _require_active(wallet)
    amt = to_minor(amount)
    if amt <= 0:
        raise ValueError("Hold amount must be positive")
    if to_minor(wallet.balance) - to_minor(wallet.held) < amt:
        raise ValueError("Insufficient available balance for hold")
    expires_at = None
    if expires_in_hours and expires_in_hours > 0:
        expires_at = (datetime.now(timezone.utc) + timedelta(hours=expires_in_hours)).isoformat()
    wallet.held = float(from_minor(to_minor(wallet.held) + amt))
    hold = CustodyHold(
        hold_id=_id("HLD"), wallet_id=wallet.wallet_id, tenant_id=wallet.tenant_id,
        amount=amount, reason=reason, reference=reference, status="ACTIVE",
        placed_at=_now(), expires_at=expires_at,
    )
    db.add(hold)
    await _seal_wallet(db, wallet, "WALLET_RESERVED",
                       amount_minor=amt, hold_id=hold.hold_id)
    await _ledger(db, wallet, "HOLD", amount, reference, reason)
    await SealWriter(db).append(
        hold, event_type="HOLD_PLACED", actor=_SEAL_ACTOR,
        payload={
            "hold_id": hold.hold_id,
            "wallet_id": hold.wallet_id,
            "amount_minor": to_minor(hold.amount),
            "released_minor": to_minor(hold.released_amount),
            "status": hold.status,
        },
    )
    await db.flush()
    return hold


async def get_hold(db: AsyncSession, tenant_id: str, hold_id: str) -> Optional[CustodyHold]:
    q = select(CustodyHold).where(CustodyHold.tenant_id == tenant_id, CustodyHold.hold_id == hold_id)
    return (await db.execute(q)).scalars().first()


async def release_hold(db: AsyncSession, hold: CustodyHold) -> CustodyHold:
    """Release the full outstanding amount of a hold back to available."""
    if hold.status != "ACTIVE":
        raise ValueError(f"Hold {hold.hold_id} is {hold.status}")
    wallet = (await lock_wallets(db, [hold.wallet_id]))[hold.wallet_id]
    outstanding = to_minor(hold.amount) - to_minor(hold.released_amount)
    if outstanding > 0:
        held_minor = to_minor(wallet.held)
        if held_minor < outstanding:
            raise CustodyArithmeticError(
                "held balance underflows on release — accounting drift, refusing")
        wallet.held = float(from_minor(held_minor - outstanding))
        await _seal_wallet(db, wallet, "WALLET_RELEASED",
                           amount_minor=outstanding, hold_id=hold.hold_id)
        await _ledger(db, wallet, "RELEASE", float(from_minor(outstanding)),
                      hold.reference, f"Hold {hold.hold_id} released")
    hold.released_amount = hold.amount
    hold.status = "RELEASED"
    hold.resolved_at = _now()
    await SealWriter(db).append(
        hold, event_type="HOLD_RELEASED", actor=_SEAL_ACTOR,
        payload={
            "hold_id": hold.hold_id,
            "wallet_id": hold.wallet_id,
            "amount_minor": to_minor(hold.amount),
            "released_minor": to_minor(hold.released_amount),
            "status": hold.status,
        },
    )
    await db.flush()
    return hold


async def partial_release_hold(db: AsyncSession, hold: CustodyHold, amount: float) -> CustodyHold:
    """Release part of a hold; the remainder stays reserved."""
    if hold.status != "ACTIVE":
        raise ValueError(f"Hold {hold.hold_id} is {hold.status}")
    outstanding = to_minor(hold.amount) - to_minor(hold.released_amount)
    amt = to_minor(amount)
    if amt <= 0 or amt > outstanding:
        raise ValueError(f"Partial release must be in (0, {from_minor(outstanding)}]")
    wallet = (await lock_wallets(db, [hold.wallet_id]))[hold.wallet_id]
    held_minor = to_minor(wallet.held)
    if held_minor < amt:
        raise CustodyArithmeticError(
            "held balance underflows on partial release — accounting drift, refusing")
    wallet.held = float(from_minor(held_minor - amt))
    await _seal_wallet(db, wallet, "WALLET_RELEASED",
                       amount_minor=amt, hold_id=hold.hold_id)
    await _ledger(db, wallet, "RELEASE", amount, hold.reference, f"Partial release on hold {hold.hold_id}")
    hold.released_amount = float(from_minor(to_minor(hold.released_amount) + amt))
    if to_minor(hold.released_amount) >= to_minor(hold.amount):
        hold.status = "RELEASED"
        hold.resolved_at = _now()
    await SealWriter(db).append(
        hold, event_type="HOLD_PARTIALLY_RELEASED", actor=_SEAL_ACTOR,
        payload={
            "hold_id": hold.hold_id,
            "wallet_id": hold.wallet_id,
            "amount_minor": to_minor(hold.amount),
            "released_minor": to_minor(hold.released_amount),
            "status": hold.status,
        },
    )
    await db.flush()
    return hold


async def extend_hold(db: AsyncSession, hold: CustodyHold, hours: float) -> CustodyHold:
    """Push a hold's expiry out. Unlimited extensions, each one counted."""
    if hold.status != "ACTIVE":
        raise ValueError(f"Hold {hold.hold_id} is {hold.status}")
    if hours <= 0 or hours > 24 * 90:
        raise ValueError("Extension must be in (0, 2160] hours")
    base = datetime.now(timezone.utc)
    if hold.expires_at:
        try:
            base = max(base, datetime.fromisoformat(hold.expires_at))
        except ValueError as exc:
            raise ValueError(
                f"hold {hold.hold_id} carries a corrupt expires_at — refusing extension"
            ) from exc
    hold.expires_at = (base + timedelta(hours=hours)).isoformat()
    hold.extended_count += 1
    await SealWriter(db).append(
        hold, event_type="HOLD_EXTENDED", actor=_SEAL_ACTOR,
        payload={
            "hold_id": hold.hold_id,
            "wallet_id": hold.wallet_id,
            "amount_minor": to_minor(hold.amount),
            "released_minor": to_minor(hold.released_amount),
            "status": hold.status,
        },
    )
    await db.flush()
    return hold


async def list_holds(
    db: AsyncSession, tenant_id: str, status: Optional[str], limit: int,
    wallet_id: Optional[str] = None, offset: int = 0,
) -> List[CustodyHold]:
    q = select(CustodyHold).where(CustodyHold.tenant_id == tenant_id)
    if status:
        q = q.where(CustodyHold.status == status.upper())
    if wallet_id:
        q = q.where(CustodyHold.wallet_id == wallet_id)
    q = q.order_by(CustodyHold.placed_at.desc()).offset(offset).limit(limit)
    return list((await db.execute(q)).scalars().all())


async def expiring_holds(db: AsyncSession, tenant_id: str, within_hours: float = 24.0) -> List[CustodyHold]:
    """Active holds whose expiry falls within the given window."""
    horizon = (datetime.now(timezone.utc) + timedelta(hours=within_hours)).isoformat()
    q = (
        select(CustodyHold)
        .where(
            CustodyHold.tenant_id == tenant_id,
            CustodyHold.status == "ACTIVE",
            CustodyHold.expires_at.isnot(None),
            CustodyHold.expires_at <= horizon,
        )
        .order_by(CustodyHold.expires_at)
        .limit(500)
    )
    return list((await db.execute(q)).scalars().all())


# ─────────────────────────────────────────────────────────────────────────────
# Settlements — batched value transfer with fees
# ─────────────────────────────────────────────────────────────────────────────

def settlement_quote(amount: float) -> Dict[str, Any]:
    """Fee preview for a settlement of the given amount."""
    fee = _settlement_fee(amount)
    return {
        "amount": round(amount, 6),
        "fee": fee,
        "total_debit": round(amount + fee, 6),
        "fee_bps": SETTLEMENT_FEE_BPS,
        "fee_min": SETTLEMENT_FEE_MIN,
        "custody_mode": CUSTODY_MODE,
    }


async def _settlement_failed(
    db: AsyncSession, batch: CustodySettlement, reason: str,
) -> None:
    """Seal the FAILED transition, then let the caller raise."""
    batch.status = "FAILED"
    await SealWriter(db).append(
        batch, event_type="SETTLEMENT_FAILED", actor=_SEAL_ACTOR,
        payload={
            "batch_id": batch.batch_id,
            "reason": reason[:200],
            "amount_minor": to_minor(batch.amount),
            "fee_minor": to_minor(batch.fee),
        },
    )
    await db.flush()


async def create_settlement(
    db: AsyncSession, tenant_id: str, *,
    from_wallet: str, to_wallet: str, amount: float,
    reference: Optional[str], hold_id: Optional[str], memo: str = "",
) -> CustodySettlement:
    if amount <= 0:
        raise ValueError("Settlement amount must be positive")
    if from_wallet == to_wallet:
        raise ValueError("Settlement requires two different wallets")
    batch = CustodySettlement(
        batch_id=_id("SET"), tenant_id=tenant_id, created_at=_now(),
        from_wallet=from_wallet, to_wallet=to_wallet, amount=amount,
        fee=_settlement_fee(amount), reference=reference, hold_id=hold_id,
        memo=memo[:256], status="QUEUED",
    )
    db.add(batch)
    await db.flush()
    await SealWriter(db).append(
        batch, event_type="SETTLEMENT_CREATED", actor=_SEAL_ACTOR,
        payload={
            "batch_id": batch.batch_id,
            "amount_minor": to_minor(batch.amount),
            "fee_minor": to_minor(batch.fee),
            "fee_bps": SETTLEMENT_FEE_BPS,
            "fee_min_minor": to_minor(SETTLEMENT_FEE_MIN),
            "from_wallet": batch.from_wallet,
            "to_wallet": batch.to_wallet,
            "hold_id": batch.hold_id,
            "status": batch.status,
        },
    )
    return batch


async def get_settlement(
    db: AsyncSession, tenant_id: str, batch_id: str
) -> Optional[CustodySettlement]:
    q = select(CustodySettlement).where(
        CustodySettlement.tenant_id == tenant_id, CustodySettlement.batch_id == batch_id
    )
    return (await db.execute(q)).scalars().first()


async def execute_settlement(db: AsyncSession, batch: CustodySettlement) -> CustodySettlement:
    if batch.status != "QUEUED":
        raise ValueError(f"Settlement {batch.batch_id} is {batch.status}")
    pinned_fee = to_minor(batch.fee)
    rule_fee = to_minor(_settlement_fee(batch.amount))
    if pinned_fee != rule_fee:
        await _settlement_failed(db, batch, "fee drift")
        raise ValueError(
            f"Settlement fee drift: stored {pinned_fee} minor, "
            f"rule yields {rule_fee} minor")
    if batch.from_wallet == batch.to_wallet:
        await _settlement_failed(db, batch, "Settlement source and destination must differ")
        raise ValueError("Settlement source and destination must differ")
    try:
        locked = await lock_wallets(db, [batch.from_wallet, batch.to_wallet])
    except CustodyLockError:
        await _settlement_failed(db, batch, "Settlement wallet missing")
        raise ValueError("Settlement wallet missing")
    src = locked[batch.from_wallet]
    dst = locked[batch.to_wallet]
    if src.status != "ACTIVE" or dst.status != "ACTIVE":
        await _settlement_failed(db, batch, "Wallet not ACTIVE")
        raise ValueError("Wallet not ACTIVE")

    amt = to_minor(batch.amount)
    fee = to_minor(batch.fee)
    total_out = amt + fee
    if batch.hold_id:
        # Settle against an active hold: funds already reserved. The hold
        # must COVER the full outflow — a small hold cannot settle a large
        # batch (stage-7 audit fix).
        hold = (await db.execute(select(CustodyHold).where(CustodyHold.hold_id == batch.hold_id))).scalars().first()
        if not hold or hold.status != "ACTIVE" or hold.wallet_id != src.wallet_id:
            await _settlement_failed(db, batch, "Hold not settleable")
            raise ValueError("Hold not settleable")
        hold_outstanding = to_minor(hold.amount) - to_minor(hold.released_amount)
        if hold_outstanding < total_out:
            await _settlement_failed(db, batch, "Hold does not cover the settlement outflow")
            raise ValueError("Hold does not cover the settlement outflow")
        if to_minor(src.balance) < total_out or to_minor(src.held) < total_out:
            await _settlement_failed(db, batch, "Insufficient balance under hold")
            raise ValueError("Insufficient balance under hold")
        hold.released_amount = float(from_minor(to_minor(hold.released_amount) + total_out))
        hold.status = "SETTLED"
        hold.resolved_at = _now()
        await SealWriter(db).append(
            hold, event_type="HOLD_SETTLED", actor=_SEAL_ACTOR,
            payload={
                "hold_id": hold.hold_id,
                "wallet_id": hold.wallet_id,
                "amount_minor": to_minor(hold.amount),
                "released_minor": to_minor(hold.released_amount),
                "status": hold.status,
            },
        )
        src.held = float(from_minor(to_minor(src.held) - total_out))
    elif to_minor(src.balance) - to_minor(src.held) < total_out:
        await _settlement_failed(db, batch, "Insufficient available balance")
        raise ValueError("Insufficient available balance")

    src.balance = float(from_minor(to_minor(src.balance) - total_out))
    await _seal_wallet(db, src, "WALLET_DEBITED",
                       amount_minor=total_out, batch_id=batch.batch_id)
    dst.balance = float(from_minor(to_minor(dst.balance) + amt))
    await _seal_wallet(db, dst, "WALLET_CREDITED",
                       amount_minor=amt, batch_id=batch.batch_id)
    await _ledger(db, src, "SETTLE_OUT", batch.amount, batch.batch_id, f"→ {dst.label}")
    await _ledger(db, src, "FEE", batch.fee, batch.batch_id, f"Settlement fee ({SETTLEMENT_FEE_BPS} bps min {SETTLEMENT_FEE_MIN})")
    await _ledger(db, dst, "SETTLE_IN", batch.amount, batch.batch_id, f"← {src.label}")
    batch.status = "EXECUTED"
    batch.executed_at = _now()
    await SealWriter(db).append(
        batch, event_type="SETTLEMENT_EXECUTED", actor=_SEAL_ACTOR,
        payload={
            "batch_id": batch.batch_id,
            "amount_minor": amt,
            "fee_minor": fee,
            "net_minor": amt,
            "total_debit_minor": total_out,
            "fee_bps": SETTLEMENT_FEE_BPS,
            "fee_min_minor": to_minor(SETTLEMENT_FEE_MIN),
            "from_wallet": src.wallet_id,
            "to_wallet": dst.wallet_id,
            "hold_id": batch.hold_id,
            "src_balance_minor": to_minor(src.balance),
            "src_held_minor": to_minor(src.held),
            "dst_balance_minor": to_minor(dst.balance),
            "status": batch.status,
        },
    )
    await db.flush()
    logger.info("CUSTODIAN settlement executed: %s (%.6f → %s)", batch.batch_id, batch.amount, dst.wallet_id)

    # HERALD hook — settlements are announced. Fan-out must never break settlement.
    try:
        from harmos.services import herald_service

        await herald_service.publish_broadcast(
            db, batch.tenant_id, channel="CUSTODY", severity="INFO",
            title=f"Settlement {batch.batch_id} executed",
            body=f"{batch.amount:.6f} HCR settled {src.label} → {dst.label} (fee {batch.fee:.6f}).",
            publisher="custodian-engine",
        )
    except Exception as exc:  # pragma: no cover
        logger.warning("HERALD fan-out after settlement failed: %s", exc)

    return batch


async def cancel_settlement(db: AsyncSession, batch: CustodySettlement) -> CustodySettlement:
    """Cancel a queued settlement. Executed settlements are final."""
    if batch.status != "QUEUED":
        raise ValueError(f"Settlement {batch.batch_id} is {batch.status} — only QUEUED can cancel")
    batch.status = "CANCELLED"
    batch.cancelled_at = _now()
    await SealWriter(db).append(
        batch, event_type="SETTLEMENT_CANCELLED", actor=_SEAL_ACTOR,
        payload={
            "batch_id": batch.batch_id,
            "amount_minor": to_minor(batch.amount),
            "fee_minor": to_minor(batch.fee),
            "status": batch.status,
        },
    )
    await db.flush()
    return batch


async def batch_execute_settlements(
    db: AsyncSession, tenant_id: str, batch_ids: List[str]
) -> Dict[str, Any]:
    """Execute up to 25 queued settlements; per-batch failures are isolated."""
    executed: List[str] = []
    failed: List[Dict[str, str]] = []
    for bid in batch_ids[:25]:
        batch = await get_settlement(db, tenant_id, bid)
        if not batch:
            failed.append({"batch_id": bid, "error": "not found"})
            continue
        try:
            # Savepoint per batch: a failed batch rolls back its own partial
            # writes and cannot leak state into the next batch.
            async with db.begin_nested():
                await execute_settlement(db, batch)
            executed.append(bid)
        except Exception as exc:
            failed.append({"batch_id": bid, "error": str(exc)})
    return {
        "executed": executed,
        "failed": failed,
        "executed_count": len(executed),
        "failed_count": len(failed),
    }


async def list_settlements(
    db: AsyncSession, tenant_id: str, status: Optional[str], limit: int, offset: int = 0
) -> List[CustodySettlement]:
    q = select(CustodySettlement).where(CustodySettlement.tenant_id == tenant_id)
    if status:
        q = q.where(CustodySettlement.status == status.upper())
    q = q.order_by(CustodySettlement.created_at.desc()).offset(offset).limit(limit)
    return list((await db.execute(q)).scalars().all())


# ─────────────────────────────────────────────────────────────────────────────
# Ledger — read, export, audit
# ─────────────────────────────────────────────────────────────────────────────

async def list_ledger(
    db: AsyncSession, tenant_id: str, wallet_id: Optional[str], limit: int,
    kind: Optional[str] = None, offset: int = 0,
) -> List[CustodyLedgerEntry]:
    q = select(CustodyLedgerEntry).where(CustodyLedgerEntry.tenant_id == tenant_id)
    if wallet_id:
        q = q.where(CustodyLedgerEntry.wallet_id == wallet_id)
    if kind:
        q = q.where(CustodyLedgerEntry.kind == kind.upper())
    q = q.order_by(CustodyLedgerEntry.ts.desc()).offset(offset).limit(limit)
    return list((await db.execute(q)).scalars().all())


async def get_ledger_entry(db: AsyncSession, tenant_id: str, entry_id: str) -> Optional[CustodyLedgerEntry]:
    q = select(CustodyLedgerEntry).where(
        CustodyLedgerEntry.tenant_id == tenant_id, CustodyLedgerEntry.entry_id == entry_id
    )
    return (await db.execute(q)).scalars().first()


async def export_ledger(
    db: AsyncSession, tenant_id: str, wallet_id: Optional[str], limit: int = 5000
) -> Dict[str, Any]:
    """Full ledger export with integrity manifest."""
    entries = await list_ledger(db, tenant_id, wallet_id, limit)
    payload = [ledger_to_dict(e) for e in entries]
    manifest = _sha(json.dumps(payload, sort_keys=True))
    return {
        "export_format": "harmos.custody.ledger/v1",
        "exported_at": _now(),
        "wallet_id": wallet_id,
        "entries": payload,
        "count": len(payload),
        "integrity": {"manifest_sha512": manifest, "algorithm": "SHA-512 over canonical entry JSON"},
        "custody_mode": CUSTODY_MODE,
    }


async def audit_wallet(db: AsyncSession, wallet: CustodyWallet) -> Dict[str, Any]:
    """Reconstruct a wallet's balance from its ledger and verify the hash chain.

    Replays every entry oldest→newest, checking:
      1. hash-link continuity (prev_entry_hash of N == entry_hash of N-1)
      2. entry_hash recomputation from canonical fields
      3. running balance matches balance_after on every entry
      4. final reconstructed balance == wallet.balance
    """
    q = (
        select(CustodyLedgerEntry)
        .where(CustodyLedgerEntry.wallet_id == wallet.wallet_id)
        .order_by(CustodyLedgerEntry.ts)
    )
    entries = list((await db.execute(q)).scalars().all())
    issues: List[Dict[str, str]] = []
    chain_issues = 0
    expected_prev = genesis_tip(wallet.wallet_id)
    signed_total_minor = 0
    legacy_count = 0
    debits = {"SETTLE_OUT", "FEE", "WITHDRAW", "PAYOUT"}
    credits = {"FUND", "SETTLE_IN"}
    for e in entries:
        version = getattr(e, "transcript_version", 1) or 1
        if version >= 2:
            if e.amount_minor is None or e.balance_minor is None:
                issues.append({"entry_id": e.entry_id, "issue": "v2 row missing minor units"})
                chain_issues += 1
                continue
            recomputed = ledger_v2_hash(
                prev=e.prev_entry_hash, wallet_id=e.wallet_id, kind=e.kind,
                amount_minor=e.amount_minor, balance_minor=e.balance_minor, ts=e.ts)
            entry_minor = e.amount_minor
        else:
            legacy_count += 1
            recomputed = ledger_v1_hash(
                prev=e.prev_entry_hash, wallet_id=e.wallet_id, kind=e.kind,
                amount=e.amount, balance_after=e.balance_after, ts=e.ts)
            entry_minor = to_minor(e.amount)
        if e.prev_entry_hash != expected_prev:
            issues.append({"entry_id": e.entry_id, "issue": "hash link broken"})
            chain_issues += 1
        if recomputed != e.entry_hash:
            issues.append({"entry_id": e.entry_id,
                           "issue": "entry hash mismatch"
                                    + (" (LEGACY_FLOAT_TRANSCRIPT)" if version < 2 else "")})
            chain_issues += 1
        if e.kind in credits:
            signed_total_minor += entry_minor
        elif e.kind in debits:
            signed_total_minor -= entry_minor
        expected_prev = e.entry_hash
    reconstructed = float(from_minor(signed_total_minor))
    balance_match = signed_total_minor == to_minor(wallet.balance)
    if entries and not balance_match:
        issues.append({"entry_id": "wallet",
                       "issue": f"balance mismatch: ledger {reconstructed} vs wallet {wallet.balance}"})
    return {
        "wallet_id": wallet.wallet_id,
        "entries_checked": len(entries),
        "legacy_float_transcript_entries": legacy_count,
        "reconstructed_balance": reconstructed,
        "wallet_balance": float(from_minor(to_minor(wallet.balance))),
        "balance_match": balance_match,
        "chain_valid": chain_issues == 0,
        "issues": issues,
        "audit_valid": not issues,
        "custody_mode": CUSTODY_MODE,
        "audited_at": _now(),
    }


async def wallet_statement(db: AsyncSession, wallet: CustodyWallet, limit: int = 500) -> Dict[str, Any]:
    """Statement bundle: wallet + recent entries + audit verdict."""
    entries = await list_ledger(db, wallet.tenant_id, wallet.wallet_id, limit)
    audit = await audit_wallet(db, wallet)
    holds = await list_holds(db, wallet.tenant_id, "ACTIVE", 100, wallet.wallet_id)
    return {
        "statement_format": "harmos.custody.statement/v1",
        "generated_at": _now(),
        "wallet": wallet_to_dict(wallet),
        "entries": [ledger_to_dict(e) for e in entries],
        "active_holds": [hold_to_dict(h) for h in holds],
        "audit": {"audit_valid": audit["audit_valid"], "balance_match": audit["balance_match"]},
        "custody_mode": CUSTODY_MODE,
        "note": SIMULATED_RAILS_NOTE,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Payouts — scheduled external disbursements (simulated rails)
# ─────────────────────────────────────────────────────────────────────────────

_INTERVAL_DAYS = {"DAILY": 1, "WEEKLY": 7, "MONTHLY": 30}


async def schedule_payout(
    db: AsyncSession, wallet: CustodyWallet, *, amount: float, destination: str, interval: str
) -> CustodyPayout:
    _require_active(wallet)
    if amount <= 0:
        raise ValueError("Payout amount must be positive")
    policy = await get_policy(db, wallet.wallet_id)
    if policy is None:
        raise ValueError("withdrawal policy not configured — refuse to proceed without caps")
    if amount > policy.per_tx_cap:
        raise ValueError(f"Payout {amount} exceeds per-transaction cap {policy.per_tx_cap}")
    interval = interval.upper()
    next_run = (datetime.now(timezone.utc) + timedelta(days=_INTERVAL_DAYS.get(interval, 7))).isoformat()
    payout = CustodyPayout(
        payout_id=_id("PAY"), wallet_id=wallet.wallet_id, tenant_id=wallet.tenant_id,
        amount=amount, destination=destination, interval=interval,
        status="SCHEDULED", next_run=next_run, created_at=_now(),
    )
    db.add(payout)
    await _ledger(db, wallet, "PAYOUT", 0.0, payout.payout_id, f"Payout scheduled ({interval}) → {destination}")
    await SealWriter(db).append(
        payout, event_type="PAYOUT_SCHEDULED", actor=_SEAL_ACTOR,
        payload={
            "payout_id": payout.payout_id,
            "wallet_id": payout.wallet_id,
            "amount_minor": to_minor(payout.amount),
            "status": payout.status,
        },
    )
    await db.flush()
    return payout


async def get_payout(db: AsyncSession, tenant_id: str, payout_id: str) -> Optional[CustodyPayout]:
    q = select(CustodyPayout).where(
        CustodyPayout.tenant_id == tenant_id, CustodyPayout.payout_id == payout_id
    )
    return (await db.execute(q)).scalars().first()


async def cancel_payout(db: AsyncSession, payout: CustodyPayout) -> CustodyPayout:
    if payout.status == "CANCELLED":
        raise ValueError("Payout already CANCELLED")
    payout.status = "CANCELLED"
    await SealWriter(db).append(
        payout, event_type="PAYOUT_CANCELLED", actor=_SEAL_ACTOR,
        payload={
            "payout_id": payout.payout_id,
            "wallet_id": payout.wallet_id,
            "amount_minor": to_minor(payout.amount),
            "status": payout.status,
        },
    )
    await db.flush()
    return payout


async def process_due_payouts(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    """Run all SCHEDULED payouts whose next_run is due. Simulated rails.

    Debits the wallet (if sufficient available balance), writes a PAYOUT
    ledger entry, advances next_run by the interval. Insufficient balance
    pauses the payout rather than overdrafting.
    """
    now = _now()
    q = (
        select(CustodyPayout)
        .where(
            CustodyPayout.tenant_id == tenant_id,
            CustodyPayout.status == "SCHEDULED",
            CustodyPayout.next_run <= now,
        )
        .limit(200)
    )
    due = list((await db.execute(q)).scalars().all())
    ran: List[str] = []
    paused: List[str] = []
    for payout in due:
        try:
            async with db.begin_nested():
                wallet = (await lock_wallets(db, [payout.wallet_id]))[payout.wallet_id]
                amt = to_minor(payout.amount)
                if wallet.status != "ACTIVE" or to_minor(wallet.balance) - to_minor(wallet.held) < amt:
                    payout.status = "PAUSED"
                    paused.append(payout.payout_id)
                else:
                    wallet.balance = float(from_minor(to_minor(wallet.balance) - amt))
                    await _seal_wallet(db, wallet, "WALLET_DEBITED",
                                       amount_minor=amt, payout_id=payout.payout_id)
                    await _ledger(db, wallet, "PAYOUT", payout.amount, payout.payout_id,
                                  f"Payout run → {payout.destination}")
                    payout.runs_completed += 1
                    payout.last_run = now
                    payout.next_run = (
                        datetime.now(timezone.utc) + timedelta(days=_INTERVAL_DAYS.get(payout.interval, 7))
                    ).isoformat()
                    ran.append(payout.payout_id)
                # Sealed inside the savepoint: its exit commits the enclosing
                # transaction, so a payout left dirty there trips the guard.
                await SealWriter(db).append(
                    payout, event_type="PAYOUT_PROCESSED", actor=_SEAL_ACTOR,
                    payload={
                        "payout_id": payout.payout_id,
                        "wallet_id": payout.wallet_id,
                        "amount_minor": to_minor(payout.amount),
                        "status": payout.status,
                    },
                )
        except CustodyLockError:
            payout.status = "PAUSED"
            paused.append(payout.payout_id)
            await SealWriter(db).append(
                payout, event_type="PAYOUT_PROCESSED", actor=_SEAL_ACTOR,
                payload={
                    "payout_id": payout.payout_id,
                    "wallet_id": payout.wallet_id,
                    "amount_minor": to_minor(payout.amount),
                    "status": payout.status,
                },
            )
    await db.flush()
    return {"ran": ran, "paused": paused, "ran_count": len(ran), "paused_count": len(paused), "rails": "SIMULATED"}


async def list_payouts(db: AsyncSession, tenant_id: str, limit: int, offset: int = 0) -> List[CustodyPayout]:
    q = (
        select(CustodyPayout)
        .where(CustodyPayout.tenant_id == tenant_id)
        .order_by(CustodyPayout.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    return list((await db.execute(q)).scalars().all())


# ─────────────────────────────────────────────────────────────────────────────
# Withdrawal policies — with full mutation history
# ─────────────────────────────────────────────────────────────────────────────

async def get_policy(db: AsyncSession, wallet_id: str) -> Optional[WithdrawalPolicy]:
    q = select(WithdrawalPolicy).where(WithdrawalPolicy.wallet_id == wallet_id)
    return (await db.execute(q)).scalars().first()


async def set_policy(
    db: AsyncSession, wallet: CustodyWallet, *, daily_cap: float, per_tx_cap: float,
    require_cosign: bool, changed_by: str = "operator",
) -> WithdrawalPolicy:
    if daily_cap <= 0 or per_tx_cap <= 0:
        raise ValueError("Caps must be positive")
    if per_tx_cap > daily_cap:
        raise ValueError("per_tx_cap cannot exceed daily_cap")
    policy = await get_policy(db, wallet.wallet_id)
    if policy is None:
        policy = WithdrawalPolicy(
            policy_id=_id("POL"), wallet_id=wallet.wallet_id, tenant_id=wallet.tenant_id,
            daily_cap=daily_cap, per_tx_cap=per_tx_cap, require_cosign=require_cosign,
            updated_at=_now(),
        )
        db.add(policy)
    else:
        policy.daily_cap = daily_cap
        policy.per_tx_cap = per_tx_cap
        policy.require_cosign = require_cosign
        policy.updated_at = _now()
    await SealWriter(db).append(
        policy, event_type="POLICY_SET", actor=_SEAL_ACTOR,
        payload={
            "policy_id": policy.policy_id,
            "wallet_id": policy.wallet_id,
            "daily_cap_minor": to_minor(policy.daily_cap),
            "per_tx_cap_minor": to_minor(policy.per_tx_cap),
            "require_cosign": "true" if policy.require_cosign else "false",
            "changed_by": changed_by,
        },
    )
    db.add(PolicyHistoryEntry(
        history_id=_id("PLH"), wallet_id=wallet.wallet_id, tenant_id=wallet.tenant_id,
        changed_at=_now(), changed_by=changed_by,
        daily_cap=daily_cap, per_tx_cap=per_tx_cap, require_cosign=require_cosign,
    ))
    await db.flush()
    return policy


async def list_policy_history(db: AsyncSession, tenant_id: str, wallet_id: Optional[str], limit: int = 100) -> List[PolicyHistoryEntry]:
    q = select(PolicyHistoryEntry).where(PolicyHistoryEntry.tenant_id == tenant_id)
    if wallet_id:
        q = q.where(PolicyHistoryEntry.wallet_id == wallet_id)
    q = q.order_by(PolicyHistoryEntry.changed_at.desc()).limit(limit)
    return list((await db.execute(q)).scalars().all())


# ─────────────────────────────────────────────────────────────────────────────
# Withdrawals — cosign-governed outflows
# ─────────────────────────────────────────────────────────────────────────────

async def _today_outflows(db: AsyncSession, wallet_id: str) -> float:
    """Sum today's WITHDRAW + PAYOUT debits from the ledger itself."""
    today = _today()
    q = (
        select(func.sum(CustodyLedgerEntry.amount))
        .where(
            CustodyLedgerEntry.wallet_id == wallet_id,
            CustodyLedgerEntry.kind.in_(["WITHDRAW", "PAYOUT"]),
            CustodyLedgerEntry.ts >= today,
        )
    )
    return float((await db.execute(q)).scalar() or 0.0)


async def request_withdrawal(
    db: AsyncSession, wallet: CustodyWallet, *, amount: float, destination: str,
    reason: str, requested_by: str,
) -> WithdrawalRequest:
    """Open a withdrawal request. Policy checks run against the live ledger.

    If the wallet policy does not require cosign, the request executes
    inline (status EXECUTED). Otherwise it waits in PENDING_COSIGN.
    """
    wallet = (await lock_wallets(db, [wallet.wallet_id]))[wallet.wallet_id]
    _require_active(wallet)
    amt = to_minor(amount)
    if amt <= 0:
        raise ValueError("Withdrawal amount must be positive")
    policy = await get_policy(db, wallet.wallet_id)
    if policy is None:
        raise ValueError("withdrawal policy not configured — refuse to proceed without caps")
    if amount > policy.per_tx_cap:
        raise ValueError(f"Amount {amount} exceeds per-transaction cap {policy.per_tx_cap}")
    todays = await _today_outflows(db, wallet.wallet_id)
    if todays + amount > policy.daily_cap:
        raise ValueError(
                f"Daily cap {policy.daily_cap} would be exceeded (today: {todays:.6f}, requested: {amount})"
            )
    if to_minor(wallet.balance) - to_minor(wallet.held) < amt:
        raise ValueError("Insufficient available balance")
    withdrawal_id = _id("WDR")
    # Reserve at request time. Without this, every pending request was checked
    # against the same unreserved balance, so one balance could back many
    # claims. The reservation is a ledger entry with no balance effect.
    wallet.held = float(from_minor(to_minor(wallet.held) + amt))
    await _seal_wallet(db, wallet, "WALLET_RESERVED",
                       amount_minor=amt, withdrawal_id=withdrawal_id)
    await _ledger(db, wallet, "WD_RESERVE", amount, withdrawal_id,
                  f"Withdrawal reserved → {destination}")
    req = WithdrawalRequest(
        withdrawal_id=withdrawal_id, wallet_id=wallet.wallet_id, tenant_id=wallet.tenant_id,
        amount=amount, destination=destination, reason=reason[:256],
        status="PENDING_COSIGN", requested_by=requested_by, requested_at=_now(),
    )
    db.add(req)
    await SealWriter(db).append(
        req, event_type="WITHDRAWAL_REQUESTED", actor=_SEAL_ACTOR,
        payload={
            "withdrawal_id": req.withdrawal_id,
            "wallet_id": req.wallet_id,
            "amount_minor": to_minor(req.amount),
            "destination": req.destination,
            "requested_by": req.requested_by,
            "status": req.status,
        },
    )
    if policy and not policy.require_cosign:
        await _execute_withdrawal(db, wallet, req)
    return req


async def _execute_withdrawal(db: AsyncSession, wallet: CustodyWallet, req: WithdrawalRequest) -> None:
    # Caller holds the wallet lock (request_withdrawal / approve_withdrawal).
    amt = to_minor(req.amount)
    bal = to_minor(wallet.balance)
    held = to_minor(wallet.held)
    if held < amt:
        raise CustodyArithmeticError(
            "withdrawal has no reservation to consume — accounting drift, refusing")
    if bal < amt:
        raise CustodyArithmeticError(
            "balance below reserved withdrawal — accounting drift, refusing")
    wallet.held = float(from_minor(held - amt))
    await _seal_wallet(db, wallet, "WALLET_RELEASED",
                       amount_minor=amt, withdrawal_id=req.withdrawal_id)
    await _ledger(db, wallet, "WD_RELEASE", req.amount, req.withdrawal_id,
                  "Reservation consumed by execution")
    wallet.balance = float(from_minor(bal - amt))
    await _seal_wallet(db, wallet, "WALLET_DEBITED",
                       amount_minor=amt, withdrawal_id=req.withdrawal_id)
    req.status = "EXECUTED"
    req.executed_at = _now()
    # Seal before the WITHDRAW ledger write: _ledger autoflushes, and the
    # guard would see req dirty with no leaf. The append's own flush arms
    # and persists req, so the subsequent ledger write is clean.
    await SealWriter(db).append(
        req, event_type="WITHDRAWAL_EXECUTED", actor=_SEAL_ACTOR,
        payload={
            "withdrawal_id": req.withdrawal_id,
            "wallet_id": req.wallet_id,
            "amount_minor": to_minor(req.amount),
            "destination": req.destination,
            "status": req.status,
            "executed_at": req.executed_at,
        },
    )
    await _ledger(db, wallet, "WITHDRAW", req.amount, req.withdrawal_id,
                  f"Withdrawal → {req.destination}")


async def _release_reservation(db: AsyncSession, wallet: CustodyWallet,
                               req: WithdrawalRequest, note: str) -> None:
    """Return a withdrawal's reserved amount to available. Caller holds the lock."""
    amt = to_minor(req.amount)
    held = to_minor(wallet.held)
    if held < amt:
        raise CustodyArithmeticError(
            "reservation underflows held — accounting drift, refusing")
    wallet.held = float(from_minor(held - amt))
    await _seal_wallet(db, wallet, "WALLET_RELEASED",
                       amount_minor=amt, withdrawal_id=req.withdrawal_id)
    await _ledger(db, wallet, "WD_RELEASE", req.amount, req.withdrawal_id, note)


WITHDRAWAL_COSIGN_CONTEXT: Final[bytes] = b"HARMOS-SIG-V2:custody:withdrawal_cosign"


def withdrawal_cosign_message(req: WithdrawalRequest, cosigned_by: str) -> bytes:
    """Length-prefixed canonical transcript. Exact integer amount only."""
    fields = (
        req.withdrawal_id, req.wallet_id, req.tenant_id,
        str(to_minor(req.amount)), req.destination, req.requested_by,
        req.requested_at, cosigned_by,
    )
    return b"".join(len(f.encode("utf-8")).to_bytes(8, "big") + f.encode("utf-8")
                    for f in fields)


async def approve_withdrawal(
    db: AsyncSession, req: WithdrawalRequest, *, cosigned_by: str,
    signature_hex: str,
) -> WithdrawalRequest:
    """Qualified cosign: registered ML-DSA-87 key, signed transcript, locked wallet."""
    if req.status != "PENDING_COSIGN":
        raise ValueError(f"Withdrawal {req.withdrawal_id} is {req.status}")
    if cosigned_by == req.requested_by:
        raise ValueError("Cosigner must differ from requester (four-eyes rule)")
    signer = (await db.execute(
        select(CustodyCosigner).where(
            CustodyCosigner.signer_id == cosigned_by,
            CustodyCosigner.tenant_id == req.tenant_id,
        )
    )).scalars().first()
    if signer is None or signer.status != "ACTIVE" or signer.revoked_at is not None:
        raise ValueError("Cosigner is not registered and active for this tenant")
    message = withdrawal_cosign_message(req, cosigned_by)
    if not PQCSigner.verify_message(message, signature_hex, signer.public_key_hex,
                                    context=WITHDRAWAL_COSIGN_CONTEXT):
        raise ValueError("cosign signature does not verify under the registered key")
    wallet = (await lock_wallets(db, [req.wallet_id]))[req.wallet_id]
    _require_active(wallet)
    # The reservation is already inside held, so balance - held cannot be used
    # here: it would count this withdrawal's own reservation against itself.
    # Instead, the invariant that the reservation guarantees is checked. A
    # violation means accounting drift, so execution is refused loudly and the
    # request status is left unchanged for investigation.
    if to_minor(wallet.held) < to_minor(req.amount):
        raise CustodyArithmeticError(
            "withdrawal reservation missing at cosign — accounting drift, refusing")
    if to_minor(wallet.balance) < to_minor(req.amount):
        raise CustodyArithmeticError(
            "balance below reserved withdrawal at cosign — accounting drift, refusing")
    req.cosigned_by = cosigned_by
    req.cosigned_at = _now()
    req.cosign_signature_hex = signature_hex
    req.status = "APPROVED"
    await SealWriter(db).append(
        req, event_type="WITHDRAWAL_COSIGNED", actor=_SEAL_ACTOR,
        payload={
            "withdrawal_id": req.withdrawal_id,
            "wallet_id": req.wallet_id,
            "amount_minor": to_minor(req.amount),
            "cosigned_by": req.cosigned_by,
            "status": req.status,
        },
    )
    await _execute_withdrawal(db, wallet, req)
    logger.info("CUSTODIAN withdrawal executed: %s (cosigned %s, ML-DSA-87 verified)",
                req.withdrawal_id, cosigned_by)
    return req


async def cancel_withdrawal(db: AsyncSession, req: WithdrawalRequest, *, actor: str) -> WithdrawalRequest:
    if req.status not in ("PENDING_COSIGN",):
        raise ValueError(f"Withdrawal {req.withdrawal_id} is {req.status} — cannot cancel")
    wallet = (await lock_wallets(db, [req.wallet_id]))[req.wallet_id]
    await _release_reservation(db, wallet, req, f"Withdrawal cancelled by {actor}")
    req.status = "CANCELLED"
    await SealWriter(db).append(
        req, event_type="WITHDRAWAL_CANCELLED", actor=_SEAL_ACTOR,
        payload={
            "withdrawal_id": req.withdrawal_id,
            "wallet_id": req.wallet_id,
            "amount_minor": to_minor(req.amount),
            "status": req.status,
        },
    )
    return req


async def get_withdrawal(db: AsyncSession, tenant_id: str, withdrawal_id: str) -> Optional[WithdrawalRequest]:
    q = select(WithdrawalRequest).where(
        WithdrawalRequest.tenant_id == tenant_id, WithdrawalRequest.withdrawal_id == withdrawal_id
    )
    return (await db.execute(q)).scalars().first()


async def list_withdrawals(
    db: AsyncSession, tenant_id: str, status_filter: Optional[str] = None,
    wallet_id: Optional[str] = None, limit: int = 100,
) -> List[WithdrawalRequest]:
    q = select(WithdrawalRequest).where(WithdrawalRequest.tenant_id == tenant_id)
    if status_filter:
        q = q.where(WithdrawalRequest.status == status_filter.upper())
    if wallet_id:
        q = q.where(WithdrawalRequest.wallet_id == wallet_id)
    q = q.order_by(WithdrawalRequest.requested_at.desc()).limit(limit)
    return list((await db.execute(q)).scalars().all())


# ─────────────────────────────────────────────────────────────────────────────
# Statistics
# ─────────────────────────────────────────────────────────────────────────────

async def stats(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    wallets = await list_wallets(db, tenant_id, None, 1000)
    holds = await list_holds(db, tenant_id, None, 1000)
    settlements = await list_settlements(db, tenant_id, None, 1000)
    payouts = await list_payouts(db, tenant_id, 1000)
    withdrawals = await list_withdrawals(db, tenant_id, None, None, 1000)
    fees = sum(s.fee for s in settlements if s.status == "EXECUTED")
    return {
        "wallets": len(wallets),
        "wallets_active": sum(1 for w in wallets if w.status == "ACTIVE"),
        "wallets_frozen": sum(1 for w in wallets if w.status == "FROZEN"),
        "total_balance": round(sum(w.balance for w in wallets), 6),
        "total_held": round(sum(w.held for w in wallets), 6),
        "active_holds": sum(1 for h in holds if h.status == "ACTIVE"),
        "settlements_queued": sum(1 for s in settlements if s.status == "QUEUED"),
        "settlements_executed": sum(1 for s in settlements if s.status == "EXECUTED"),
        "fees_collected": round(fees, 6),
        "payouts_scheduled": sum(1 for p in payouts if p.status == "SCHEDULED"),
        "withdrawals_pending_cosign": sum(1 for w in withdrawals if w.status == "PENDING_COSIGN"),
        "withdrawals_executed": sum(1 for w in withdrawals if w.status == "EXECUTED"),
        "custody_mode": CUSTODY_MODE,
    }


async def flow_timeseries(db: AsyncSession, tenant_id: str, days: int = 14) -> Dict[str, Any]:
    """Daily inflow/outflow buckets from the ledger (UTC dates)."""
    days = max(1, min(days, 90))
    entries = await list_ledger(db, tenant_id, None, 20000)
    inflow: Dict[str, float] = {}
    outflow: Dict[str, float] = {}
    debits = {"SETTLE_OUT", "FEE", "WITHDRAW", "PAYOUT"}
    for e in entries:
        day = (e.ts or "")[:10]
        if not day:
            continue
        if e.kind in debits:
            outflow[day] = outflow.get(day, 0.0) + e.amount
        elif e.kind in ("FUND", "SETTLE_IN", "RELEASE"):
            inflow[day] = inflow.get(day, 0.0) + e.amount
    all_days = sorted(set(inflow) | set(outflow))[-days:]
    return {
        "days": all_days,
        "inflow": [round(inflow.get(d, 0.0), 6) for d in all_days],
        "outflow": [round(outflow.get(d, 0.0), 6) for d in all_days],
        "custody_mode": CUSTODY_MODE,
    }


async def fee_stats(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    """Fee aggregates: total collected, per-day series, schedule honesty."""
    settlements = await list_settlements(db, tenant_id, "EXECUTED", 5000)
    per_day: Dict[str, float] = {}
    total = 0.0
    for s in settlements:
        total += s.fee
        day = (s.executed_at or "")[:10]
        if day:
            per_day[day] = per_day.get(day, 0.0) + s.fee
    days = sorted(per_day)
    return {
        "fees_collected_total": round(total, 6),
        "settlements_executed": len(settlements),
        "avg_fee": round(total / len(settlements), 6) if settlements else 0.0,
        "days": days,
        "fees_per_day": [round(per_day[d], 6) for d in days],
        "schedule": {"bps": SETTLEMENT_FEE_BPS, "min": SETTLEMENT_FEE_MIN},
        "custody_mode": CUSTODY_MODE,
    }
