# -*- coding: utf-8 -*-
"""Harmos API v1 — CUSTODIAN Router (Treasury & Custody Plane)
USPTO Patent #63/915,788

SIMULATED CUSTODY — see services/custodian_service.py for the Phase 4
hard gate. No real money moves through these endpoints today.

Endpoints (42):
  ── Wallets ─────────────────────────────────────────────────────────────
  POST   /custodian/wallets                     create wallet (+ default policy)
  GET    /custodian/wallets                     list (status filter, paginated)
  GET    /custodian/wallets/{id}                wallet detail
  PATCH  /custodian/wallets/{id}                update label/metadata
  POST   /custodian/wallets/{id}/freeze         freeze with reason
  POST   /custodian/wallets/{id}/unfreeze       unfreeze
  POST   /custodian/wallets/{id}/close          close an empty wallet
  POST   /custodian/wallets/{id}/fund           fund (simulated treasury)
  GET    /custodian/wallets/{id}/statement      statement bundle + audit verdict
  GET    /custodian/wallets/{id}/audit          replay ledger, verify hash chain
  ── Holds ───────────────────────────────────────────────────────────────
  POST   /custodian/holds                       place an escrow hold
  GET    /custodian/holds                       list (status/wallet, paginated)
  GET    /custodian/holds/expiring              active holds expiring soon
  GET    /custodian/holds/{id}                  hold detail
  POST   /custodian/holds/{id}/extend           push expiry out
  POST   /custodian/holds/{id}/partial-release  release part of a hold
  POST   /custodian/holds/{id}/release          release the full hold
  ── Settlements ─────────────────────────────────────────────────────────
  POST   /custodian/settlements                 queue a settlement batch
  GET    /custodian/settlements                 list (status, paginated)
  GET    /custodian/settlements/{id}            batch detail
  POST   /custodian/settlements/quote           fee preview (no persistence)
  POST   /custodian/settlements/batch-execute   execute up to 25 batches
  POST   /custodian/settlements/{id}/execute    execute one batch
  POST   /custodian/settlements/{id}/cancel     cancel a queued batch
  ── Ledger ──────────────────────────────────────────────────────────────
  GET    /custodian/ledger                      entries (wallet/kind, paginated)
  GET    /custodian/ledger/export               export bundle + integrity manifest
  GET    /custodian/ledger/{id}                 single entry
  ── Payouts ─────────────────────────────────────────────────────────────
  POST   /custodian/payouts                     schedule a payout
  GET    /custodian/payouts                     list payouts
  GET    /custodian/payouts/{id}                payout detail
  POST   /custodian/payouts/{id}/cancel         cancel a payout
  POST   /custodian/payouts/process-due         run all due payouts (simulated)
  ── Policies ────────────────────────────────────────────────────────────
  PUT    /custodian/policies/withdrawal         set a wallet's policy
  GET    /custodian/policies/withdrawal/{wid}   read a wallet's policy
  GET    /custodian/policies/history            policy mutation audit trail
  ── Withdrawals (cosign flow) ───────────────────────────────────────────
  POST   /custodian/withdrawals                 request a withdrawal
  GET    /custodian/withdrawals                 list (status/wallet)
  GET    /custodian/withdrawals/pending         the cosign queue
  POST   /custodian/withdrawals/{id}/approve    cosign + execute
  POST   /custodian/withdrawals/{id}/cancel     cancel a pending request
  ── Stats ───────────────────────────────────────────────────────────────
  GET    /custodian/stats/summary               custody stats headline
  GET    /custodian/stats/flows                 daily inflow/outflow series
  GET    /custodian/stats/fees                  fee aggregates + schedule
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.deps import get_current_tenant, get_db
from harmos.schemas.custodian import (
    CustodyStatsResponse,
    FundRequest,
    HoldCreateRequest,
    HoldExtendRequest,
    HoldListResponse,
    HoldPartialReleaseRequest,
    HoldResponse,
    LedgerEntryResponse,
    LedgerListResponse,
    PayoutListResponse,
    PayoutResponse,
    PayoutScheduleRequest,
    SettlementBatchExecuteRequest,
    SettlementCreateRequest,
    SettlementListResponse,
    SettlementQuoteRequest,
    SettlementResponse,
    WalletCreateRequest,
    WalletFreezeRequest,
    WalletListResponse,
    WalletResponse,
    WalletUpdateRequest,
    CosignerListResponse,
    CosignerOut,
    CosignTranscriptResponse,
    WithdrawalApproveRequest,
    WithdrawalCreateRequest,
    WithdrawalListResponse,
    WithdrawalPolicyRequest,
    WithdrawalPolicyResponse,
    WithdrawalResponse,
)
from harmos.services import custodian_service

router = APIRouter(prefix="/custodian", tags=["Custodian"])


def _404(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


def _409(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


async def _wallet_or_404(db: AsyncSession, tenant_id: str, wallet_id: str):
    wallet = await custodian_service.get_wallet(db, tenant_id, wallet_id)
    if not wallet:
        raise _404("Wallet not found")
    return wallet


async def _hold_or_404(db: AsyncSession, tenant_id: str, hold_id: str):
    hold = await custodian_service.get_hold(db, tenant_id, hold_id)
    if not hold:
        raise _404("Hold not found")
    return hold


# ─────────────────────────────────────────────────────────────────────────────
# Wallets — lifecycle
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/wallets",
    response_model=WalletResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a custody wallet",
    response_description="The new wallet with its default withdrawal policy attached.",
)
async def create_wallet(
    body: WalletCreateRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Create a wallet for an owner.

    A default WithdrawalPolicy (daily 1000 / per-tx 250 / cosign required)
    rides with every wallet, and its creation is the first entry in the
    wallet's policy-history audit trail.
    """
    wallet = await custodian_service.create_wallet(db, tenant["tenant_id"], **body.model_dump())
    return WalletResponse(**custodian_service.wallet_to_dict(wallet))


@router.get(
    "/wallets",
    response_model=WalletListResponse,
    summary="List wallets",
    response_description="Paginated wallets with balances, held amounts and status.",
)
async def list_wallets(
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """List wallets with optional status filter (ACTIVE/FROZEN/CLOSED)."""
    wallets = await custodian_service.list_wallets(
        db, tenant["tenant_id"], status_filter, limit, offset
    )
    return WalletListResponse(
        wallets=[WalletResponse(**custodian_service.wallet_to_dict(w)) for w in wallets],
        total=len(wallets),
    )


@router.get(
    "/wallets/{wallet_id}",
    response_model=WalletResponse,
    summary="Wallet detail",
    response_description="One wallet with computed available balance.",
)
async def get_wallet(
    wallet_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    wallet = await _wallet_or_404(db, tenant["tenant_id"], wallet_id)
    return WalletResponse(**custodian_service.wallet_to_dict(wallet))


@router.patch(
    "/wallets/{wallet_id}",
    response_model=WalletResponse,
    summary="Update a wallet",
    response_description="The wallet with updated label/metadata.",
)
async def update_wallet(
    wallet_id: str,
    body: WalletUpdateRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Update label and/or free-form metadata. CLOSED wallets are immutable."""
    wallet = await _wallet_or_404(db, tenant["tenant_id"], wallet_id)
    try:
        updated = await custodian_service.update_wallet(
            db, wallet, label=body.label, metadata=body.metadata
        )
    except ValueError as exc:
        raise _409(str(exc))
    return WalletResponse(**custodian_service.wallet_to_dict(updated))


@router.post(
    "/wallets/{wallet_id}/freeze",
    response_model=WalletResponse,
    summary="Freeze a wallet",
    response_description="The frozen wallet; all debit operations now refuse.",
)
async def freeze_wallet(
    wallet_id: str,
    body: WalletFreezeRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Freeze a wallet with a reason. Frozen wallets refuse holds, settlements,
    payouts and withdrawals; the freeze is noted in the ledger."""
    wallet = await _wallet_or_404(db, tenant["tenant_id"], wallet_id)
    try:
        updated = await custodian_service.freeze_wallet(db, wallet, reason=body.reason)
    except ValueError as exc:
        raise _409(str(exc))
    return WalletResponse(**custodian_service.wallet_to_dict(updated))


@router.post(
    "/wallets/{wallet_id}/unfreeze",
    response_model=WalletResponse,
    summary="Unfreeze a wallet",
    response_description="The wallet back in ACTIVE status.",
)
async def unfreeze_wallet(
    wallet_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    wallet = await _wallet_or_404(db, tenant["tenant_id"], wallet_id)
    try:
        updated = await custodian_service.unfreeze_wallet(db, wallet)
    except ValueError as exc:
        raise _409(str(exc))
    return WalletResponse(**custodian_service.wallet_to_dict(updated))


@router.post(
    "/wallets/{wallet_id}/close",
    response_model=WalletResponse,
    summary="Close a wallet",
    response_description="The closed wallet — only empty wallets can close.",
)
async def close_wallet(
    wallet_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Close a wallet. Requires zero balance and zero held — funds must be
    settled out first, so no value can be stranded in a closed wallet."""
    wallet = await _wallet_or_404(db, tenant["tenant_id"], wallet_id)
    try:
        closed = await custodian_service.close_wallet(db, wallet)
    except ValueError as exc:
        raise _409(str(exc))
    return WalletResponse(**custodian_service.wallet_to_dict(closed))


@router.post(
    "/wallets/{wallet_id}/fund",
    response_model=WalletResponse,
    summary="Fund a wallet",
    response_description="The wallet after funding; a FUND ledger entry is written.",
)
async def fund_wallet(
    wallet_id: str,
    body: FundRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Fund a wallet from the simulated treasury. Real rails land in Phase 4."""
    wallet = await _wallet_or_404(db, tenant["tenant_id"], wallet_id)
    try:
        updated = await custodian_service.fund_wallet(db, wallet, body.amount, body.note)
    except ValueError as exc:
        raise _409(str(exc))
    return WalletResponse(**custodian_service.wallet_to_dict(updated))


@router.get(
    "/wallets/{wallet_id}/statement",
    summary="Wallet statement",
    response_description="Wallet + recent ledger entries + active holds + audit verdict.",
)
async def wallet_statement(
    wallet_id: str,
    limit: int = Query(500, ge=1, le=5000),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """One-call statement bundle: the wallet, its recent ledger entries,
    its active holds, and the result of a full ledger audit."""
    wallet = await _wallet_or_404(db, tenant["tenant_id"], wallet_id)
    return await custodian_service.wallet_statement(db, wallet, limit)


@router.get(
    "/wallets/{wallet_id}/audit",
    summary="Audit a wallet",
    response_description="Ledger replay: hash links, recomputed hashes, balance reconstruction.",
)
async def audit_wallet(
    wallet_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Replay the wallet's ledger from genesis: verify every hash link,
    recompute every entry hash, reconstruct the balance, and compare it to
    the wallet row. Any divergence is reported by entry id."""
    wallet = await _wallet_or_404(db, tenant["tenant_id"], wallet_id)
    return await custodian_service.audit_wallet(db, wallet)


# ─────────────────────────────────────────────────────────────────────────────
# Holds — escrow reservations
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/holds",
    response_model=HoldResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Place an escrow hold",
    response_description="The new hold; amount moves from available to held.",
)
async def place_hold(
    body: HoldCreateRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Reserve funds against a wallet. Optionally expires after N hours.
    AGORA order placement calls this automatically when a buyer wallet is
    attached to the order."""
    wallet = await _wallet_or_404(db, tenant["tenant_id"], body.wallet_id)
    try:
        hold = await custodian_service.place_hold(
            db, wallet, amount=body.amount, reason=body.reason,
            reference=body.reference, expires_in_hours=body.expires_in_hours,
        )
    except ValueError as exc:
        raise _409(str(exc))
    return HoldResponse(**custodian_service.hold_to_dict(hold))


@router.get(
    "/holds",
    response_model=HoldListResponse,
    summary="List holds",
    response_description="Paginated holds with outstanding amounts and expiry.",
)
async def list_holds(
    status_filter: Optional[str] = Query(None, alias="status"),
    wallet_id: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    holds = await custodian_service.list_holds(
        db, tenant["tenant_id"], status_filter, limit, wallet_id, offset
    )
    return HoldListResponse(
        holds=[HoldResponse(**custodian_service.hold_to_dict(h)) for h in holds],
        total=len(holds),
    )


@router.get(
    "/holds/expiring",
    summary="Expiring holds",
    response_description="Active holds whose expiry falls within the window.",
)
async def expiring_holds(
    within_hours: float = Query(24.0, gt=0, le=2160),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The expiry watchlist — holds that will lapse soon. Operators extend
    or release from here before value silently unlocks."""
    holds = await custodian_service.expiring_holds(db, tenant["tenant_id"], within_hours)
    return {
        "within_hours": within_hours,
        "holds": [custodian_service.hold_to_dict(h) for h in holds],
        "total": len(holds),
    }


@router.get(
    "/holds/{hold_id}",
    response_model=HoldResponse,
    summary="Hold detail",
    response_description="One hold with outstanding amount and extension count.",
)
async def get_hold(
    hold_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    hold = await _hold_or_404(db, tenant["tenant_id"], hold_id)
    return HoldResponse(**custodian_service.hold_to_dict(hold))


@router.post(
    "/holds/{hold_id}/extend",
    response_model=HoldResponse,
    summary="Extend a hold",
    response_description="The hold with pushed-out expiry and incremented extension count.",
)
async def extend_hold(
    hold_id: str,
    body: HoldExtendRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Push a hold's expiry out by N hours (max 90 days per call)."""
    hold = await _hold_or_404(db, tenant["tenant_id"], hold_id)
    try:
        updated = await custodian_service.extend_hold(db, hold, body.hours)
    except ValueError as exc:
        raise _409(str(exc))
    return HoldResponse(**custodian_service.hold_to_dict(updated))


@router.post(
    "/holds/{hold_id}/partial-release",
    response_model=HoldResponse,
    summary="Partially release a hold",
    response_description="The hold with released_amount increased; RELEASED when fully released.",
)
async def partial_release_hold(
    hold_id: str,
    body: HoldPartialReleaseRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Release part of a hold back to available balance; the remainder
    stays reserved. Auto-closes to RELEASED when fully released."""
    hold = await _hold_or_404(db, tenant["tenant_id"], hold_id)
    try:
        updated = await custodian_service.partial_release_hold(db, hold, body.amount)
    except ValueError as exc:
        raise _409(str(exc))
    return HoldResponse(**custodian_service.hold_to_dict(updated))


@router.post(
    "/holds/{hold_id}/release",
    response_model=HoldResponse,
    summary="Release a hold",
    response_description="The hold fully released back to available balance.",
)
async def release_hold(
    hold_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Release the full outstanding amount of a hold. AGORA calls this on
    order cancellation so buyer funds unlock immediately."""
    hold = await _hold_or_404(db, tenant["tenant_id"], hold_id)
    try:
        released = await custodian_service.release_hold(db, hold)
    except ValueError as exc:
        raise _409(str(exc))
    return HoldResponse(**custodian_service.hold_to_dict(released))


# ─────────────────────────────────────────────────────────────────────────────
# Settlements — batched value transfer with fees
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/settlements",
    response_model=SettlementResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Queue a settlement",
    response_description="The queued batch with its computed fee.",
)
async def create_settlement(
    body: SettlementCreateRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Queue a settlement batch between two wallets. The fee is computed at
    queue time (25 bps, min 0.01) and frozen on the batch — execution never
    re-prices. Attach hold_id to settle against an escrow reservation."""
    try:
        batch = await custodian_service.create_settlement(
            db, tenant["tenant_id"], **body.model_dump()
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    return SettlementResponse(**custodian_service.settlement_to_dict(batch))


@router.get(
    "/settlements",
    response_model=SettlementListResponse,
    summary="List settlements",
    response_description="Paginated settlement batches with status and fees.",
)
async def list_settlements(
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    batches = await custodian_service.list_settlements(
        db, tenant["tenant_id"], status_filter, limit, offset
    )
    return SettlementListResponse(
        settlements=[SettlementResponse(**custodian_service.settlement_to_dict(s)) for s in batches],
        total=len(batches),
    )


@router.get(
    "/settlements/{batch_id}",
    response_model=SettlementResponse,
    summary="Settlement detail",
    response_description="One settlement batch with execution timestamps.",
)
async def get_settlement(
    batch_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    batch = await custodian_service.get_settlement(db, tenant["tenant_id"], batch_id)
    if not batch:
        raise _404("Settlement not found")
    return SettlementResponse(**custodian_service.settlement_to_dict(batch))


@router.post(
    "/settlements/quote",
    summary="Quote a settlement fee",
    response_description="Fee preview: amount, fee, total debit. Nothing is persisted.",
)
async def quote_settlement(
    body: SettlementQuoteRequest,
    tenant: dict = Depends(get_current_tenant),
):
    """Fee preview for a hypothetical settlement — the schedule is public
    (25 bps, min 0.01) and the quote is exact, so UIs can show the true cost
    before the operator queues anything."""
    return custodian_service.settlement_quote(body.amount)


@router.post(
    "/settlements/batch-execute",
    summary="Execute many settlements",
    response_description="Per-batch outcomes — executed ids and isolated failures.",
)
async def batch_execute_settlements(
    body: SettlementBatchExecuteRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Execute up to 25 queued settlements in one call. Each batch runs the
    full execution path (hold resolution, dual ledger entries, fee entry,
    HERALD fan-out); failures are isolated per batch."""
    return await custodian_service.batch_execute_settlements(
        db, tenant["tenant_id"], body.batch_ids
    )


@router.post(
    "/settlements/{batch_id}/execute",
    response_model=SettlementResponse,
    summary="Execute a settlement",
    response_description="The executed batch with ledger trail and HERALD fan-out done.",
)
async def execute_settlement(
    batch_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Execute a queued settlement: debit source (amount + fee), credit
    destination, write three ledger entries (SETTLE_OUT, FEE, SETTLE_IN),
    resolve any attached hold, and announce on the CUSTODY channel."""
    batch = await custodian_service.get_settlement(db, tenant["tenant_id"], batch_id)
    if not batch:
        raise _404("Settlement not found")
    try:
        executed = await custodian_service.execute_settlement(db, batch)
    except ValueError as exc:
        raise _409(str(exc))
    return SettlementResponse(**custodian_service.settlement_to_dict(executed))


@router.post(
    "/settlements/{batch_id}/cancel",
    response_model=SettlementResponse,
    summary="Cancel a settlement",
    response_description="The cancelled batch. Executed settlements are final.",
)
async def cancel_settlement(
    batch_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Cancel a QUEUED settlement. Executed batches are final — money that
    moved stays moved (reverse it with a new settlement the other way)."""
    batch = await custodian_service.get_settlement(db, tenant["tenant_id"], batch_id)
    if not batch:
        raise _404("Settlement not found")
    try:
        cancelled = await custodian_service.cancel_settlement(db, batch)
    except ValueError as exc:
        raise _409(str(exc))
    return SettlementResponse(**custodian_service.settlement_to_dict(cancelled))


# ─────────────────────────────────────────────────────────────────────────────
# Ledger — append-only, hash-chained
# ─────────────────────────────────────────────────────────────────────────────

@router.get(
    "/ledger",
    response_model=LedgerListResponse,
    summary="Read the ledger",
    response_description="Hash-chained entries, newest first, filterable by wallet and kind.",
)
async def list_ledger(
    wallet_id: Optional[str] = Query(None),
    kind: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Append-only ledger entries. Every entry carries prev_entry_hash and
    entry_hash — the per-wallet tamper-evident chain."""
    entries = await custodian_service.list_ledger(
        db, tenant["tenant_id"], wallet_id, limit, kind, offset
    )
    return LedgerListResponse(
        entries=[LedgerEntryResponse(**custodian_service.ledger_to_dict(e)) for e in entries],
        total=len(entries),
    )


@router.get(
    "/ledger/export",
    summary="Export the ledger",
    response_description="Full entry export with a SHA-256 integrity manifest.",
)
async def export_ledger(
    wallet_id: Optional[str] = Query(None),
    limit: int = Query(5000, ge=1, le=50000),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Ledger export bundle with an integrity manifest (SHA-256 over the
    canonical entry JSON) so an exported ledger can be re-verified offline."""
    return await custodian_service.export_ledger(db, tenant["tenant_id"], wallet_id, limit)


@router.get(
    "/ledger/{entry_id}",
    response_model=LedgerEntryResponse,
    summary="Ledger entry detail",
    response_description="One entry with its hash-chain links.",
)
async def get_ledger_entry(
    entry_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    entry = await custodian_service.get_ledger_entry(db, tenant["tenant_id"], entry_id)
    if not entry:
        raise _404("Ledger entry not found")
    return LedgerEntryResponse(**custodian_service.ledger_to_dict(entry))


# ─────────────────────────────────────────────────────────────────────────────
# Payouts — scheduled external disbursements (simulated rails)
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/payouts",
    response_model=PayoutResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Schedule a payout",
    response_description="The scheduled payout; policy caps enforced at schedule time.",
)
async def schedule_payout(
    body: PayoutScheduleRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Schedule a recurring payout to an external destination. The wallet's
    per-transaction cap is enforced here, not at run time."""
    wallet = await _wallet_or_404(db, tenant["tenant_id"], body.wallet_id)
    try:
        payout = await custodian_service.schedule_payout(
            db, wallet, amount=body.amount, destination=body.destination,
            interval=body.interval,
        )
    except ValueError as exc:
        raise _409(str(exc))
    return PayoutResponse(**custodian_service.payout_to_dict(payout))


@router.get(
    "/payouts",
    response_model=PayoutListResponse,
    summary="List payouts",
    response_description="Scheduled, paused and cancelled payouts, newest first.",
)
async def list_payouts(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    payouts = await custodian_service.list_payouts(db, tenant["tenant_id"], limit, offset)
    return PayoutListResponse(
        payouts=[PayoutResponse(**custodian_service.payout_to_dict(p)) for p in payouts],
        total=len(payouts),
    )


@router.get(
    "/payouts/{payout_id}",
    response_model=PayoutResponse,
    summary="Payout detail",
    response_description="One payout with run history counters.",
)
async def get_payout(
    payout_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    payout = await custodian_service.get_payout(db, tenant["tenant_id"], payout_id)
    if not payout:
        raise _404("Payout not found")
    return PayoutResponse(**custodian_service.payout_to_dict(payout))


@router.post(
    "/payouts/{payout_id}/cancel",
    response_model=PayoutResponse,
    summary="Cancel a payout",
    response_description="The cancelled payout schedule.",
)
async def cancel_payout(
    payout_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    payout = await custodian_service.get_payout(db, tenant["tenant_id"], payout_id)
    if not payout:
        raise _404("Payout not found")
    try:
        cancelled = await custodian_service.cancel_payout(db, payout)
    except ValueError as exc:
        raise _409(str(exc))
    return PayoutResponse(**custodian_service.payout_to_dict(cancelled))


@router.post(
    "/payouts/process-due",
    summary="Process due payouts",
    response_description="Which payouts ran and which paused for insufficient funds.",
)
async def process_due_payouts(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Run all SCHEDULED payouts whose next_run is due. Rails are SIMULATED:
    the wallet is debited and a PAYOUT ledger entry written; no external
    transfer occurs. Insufficient balance pauses the payout honestly."""
    return await custodian_service.process_due_payouts(db, tenant["tenant_id"])


# ─────────────────────────────────────────────────────────────────────────────
# Withdrawal policies — with full mutation history
# ─────────────────────────────────────────────────────────────────────────────

@router.put(
    "/policies/withdrawal",
    response_model=WithdrawalPolicyResponse,
    summary="Set a withdrawal policy",
    response_description="The updated policy; the mutation is appended to policy history.",
)
async def set_withdrawal_policy(
    body: WithdrawalPolicyRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Set daily cap / per-tx cap / cosign requirement for a wallet. Every
    mutation is kept in custody_policy_history — governance changes are
    themselves auditable."""
    wallet = await _wallet_or_404(db, tenant["tenant_id"], body.wallet_id)
    try:
        policy = await custodian_service.set_policy(
            db, wallet, daily_cap=body.daily_cap, per_tx_cap=body.per_tx_cap,
            require_cosign=body.require_cosign, changed_by=tenant["tenant_id"],
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    return WithdrawalPolicyResponse(**custodian_service.policy_to_dict(policy))


@router.get(
    "/policies/withdrawal/{wallet_id}",
    response_model=WithdrawalPolicyResponse,
    summary="Read a wallet's policy",
    response_description="The live withdrawal guardrails for one wallet.",
)
async def get_withdrawal_policy(
    wallet_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    await _wallet_or_404(db, tenant["tenant_id"], wallet_id)
    policy = await custodian_service.get_policy(db, wallet_id)
    if not policy:
        raise _404("Policy not found")
    return WithdrawalPolicyResponse(**custodian_service.policy_to_dict(policy))


@router.get(
    "/policies/history",
    summary="Policy mutation history",
    response_description="Every policy change with actor and timestamp.",
)
async def policy_history(
    wallet_id: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The governance audit trail: who changed which wallet's caps, when,
    and to what values."""
    rows = await custodian_service.list_policy_history(db, tenant["tenant_id"], wallet_id, limit)
    return {
        "history": [
            {
                "history_id": h.history_id,
                "wallet_id": h.wallet_id,
                "changed_at": h.changed_at,
                "changed_by": h.changed_by,
                "daily_cap": h.daily_cap,
                "per_tx_cap": h.per_tx_cap,
                "require_cosign": h.require_cosign,
            }
            for h in rows
        ],
        "total": len(rows),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Withdrawals — cosign-governed outflows
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/withdrawals",
    response_model=WithdrawalResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Request a withdrawal",
    response_description="PENDING_COSIGN (cosign policy on) or EXECUTED (cosign off).",
)
async def request_withdrawal(
    body: WithdrawalCreateRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Open a withdrawal request. Per-tx cap, daily cap (summed live from
    today's ledger debits) and available balance are enforced here. If the
    wallet's policy requires cosign, the request parks in PENDING_COSIGN
    until a different operator approves it (four-eyes rule)."""
    wallet = await _wallet_or_404(db, tenant["tenant_id"], body.wallet_id)
    try:
        req = await custodian_service.request_withdrawal(
            db, wallet, amount=body.amount, destination=body.destination,
            reason=body.reason, requested_by=body.requested_by,
        )
    except ValueError as exc:
        raise _409(str(exc))
    return WithdrawalResponse(**custodian_service.withdrawal_to_dict(req))


@router.get(
    "/withdrawals",
    response_model=WithdrawalListResponse,
    summary="List withdrawals",
    response_description="Withdrawal requests filterable by status and wallet.",
)
async def list_withdrawals(
    status_filter: Optional[str] = Query(None, alias="status"),
    wallet_id: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    rows = await custodian_service.list_withdrawals(
        db, tenant["tenant_id"], status_filter, wallet_id, limit
    )
    return WithdrawalListResponse(
        withdrawals=[WithdrawalResponse(**custodian_service.withdrawal_to_dict(w)) for w in rows],
        total=len(rows),
    )


@router.get(
    "/withdrawals/pending",
    response_model=WithdrawalListResponse,
    summary="The cosign queue",
    response_description="All withdrawals waiting for a cosignature.",
)
async def pending_withdrawals(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """The cosign queue — every withdrawal waiting on a second signature."""
    rows = await custodian_service.list_withdrawals(
        db, tenant["tenant_id"], "PENDING_COSIGN", None, 200
    )
    return WithdrawalListResponse(
        withdrawals=[WithdrawalResponse(**custodian_service.withdrawal_to_dict(w)) for w in rows],
        total=len(rows),
    )


@router.get("/cosigners", response_model=CosignerListResponse)
async def list_cosigners(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """List active registered cosigners for the current tenant.

    Returns a short SHA-512 fingerprint, never the full public key — the UI
    needs to identify a key, not display 5184 hex characters.
    """
    from sqlalchemy import select as _select
    from harmos.lib.merkle import KeyFingerprint
    from harmos.models.economy import CustodyCosigner
    rows = (await db.execute(
        _select(CustodyCosigner).where(
            CustodyCosigner.tenant_id == tenant["tenant_id"],
            CustodyCosigner.status == "ACTIVE",
            CustodyCosigner.revoked_at.is_(None),
        )
    )).scalars().all()
    return CosignerListResponse(cosigners=[
        CosignerOut(
            signer_id=r.signer_id, status=r.status,
            key_fingerprint=str(KeyFingerprint.from_public_key(
                bytes.fromhex(r.public_key_hex))))
        for r in rows
    ])


@router.get("/withdrawals/{withdrawal_id}/cosign-transcript",
            response_model=CosignTranscriptResponse)
async def withdrawal_cosign_transcript(
    withdrawal_id: str,
    cosigned_by: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Return the exact bytes the named cosigner must sign.

    cosigned_by is REQUIRED: the transcript binds the signer id, so a
    placeholder would produce a signature the verifier must refuse.
    """
    if not cosigned_by or len(cosigned_by) > 128:
        raise HTTPException(status_code=422, detail="cosigned_by is required (1..128 chars)")
    req = await custodian_service.get_withdrawal(
        db, tenant["tenant_id"], withdrawal_id)
    if req is None:
        raise _404("Withdrawal not found")
    message = custodian_service.withdrawal_cosign_message(req, cosigned_by)
    return CosignTranscriptResponse(
        withdrawal_id=withdrawal_id,
        context=custodian_service.WITHDRAWAL_COSIGN_CONTEXT.hex(),
        transcript_hex=message.hex())


@router.post(
    "/withdrawals/{withdrawal_id}/approve",
    response_model=WithdrawalResponse,
    summary="Cosign a withdrawal",
    response_description="The executed withdrawal with cosigner and ledger entry written.",
)
async def approve_withdrawal(
    withdrawal_id: str,
    body: WithdrawalApproveRequest,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Cosign and execute a pending withdrawal. The cosigner must differ
    from the requester — no self-approval. Balance is re-checked at cosign
    time; insufficient funds reject the request rather than overdraft."""
    req = await custodian_service.get_withdrawal(db, tenant["tenant_id"], withdrawal_id)
    if not req:
        raise _404("Withdrawal not found")
    try:
        executed = await custodian_service.approve_withdrawal(
            db, req, cosigned_by=body.cosigned_by, signature_hex=body.signature_hex)
    except ValueError as exc:
        raise _409(str(exc))
    return WithdrawalResponse(**custodian_service.withdrawal_to_dict(executed))


@router.post(
    "/withdrawals/{withdrawal_id}/cancel",
    response_model=WithdrawalResponse,
    summary="Cancel a withdrawal",
    response_description="The cancelled request; only PENDING_COSIGN can cancel.",
)
async def cancel_withdrawal(
    withdrawal_id: str,
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    req = await custodian_service.get_withdrawal(db, tenant["tenant_id"], withdrawal_id)
    if not req:
        raise _404("Withdrawal not found")
    try:
        cancelled = await custodian_service.cancel_withdrawal(
            db, req, actor=tenant["tenant_id"]
        )
    except ValueError as exc:
        raise _409(str(exc))
    return WithdrawalResponse(**custodian_service.withdrawal_to_dict(cancelled))


# ─────────────────────────────────────────────────────────────────────────────
# Statistics
# ─────────────────────────────────────────────────────────────────────────────

@router.get(
    "/stats/summary",
    response_model=CustodyStatsResponse,
    summary="Custody stats",
    response_description="Balances, holds, settlements, fees, withdrawals, custody mode.",
)
async def custody_stats(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Headline custody stats. custody_mode is always present and always
    honest — SIMULATED until Phase 4 hardening lands."""
    return CustodyStatsResponse(**await custodian_service.stats(db, tenant["tenant_id"]))


@router.get(
    "/stats/flows",
    summary="Daily flow series",
    response_description="Inflow/outflow per UTC day, bucketed from the ledger.",
)
async def flow_timeseries(
    days: int = Query(14, ge=1, le=90),
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Daily inflow (FUND/SETTLE_IN/RELEASE) vs outflow (SETTLE_OUT/FEE/
    WITHDRAW/PAYOUT) reconstructed from the ledger — the flow chart's data."""
    return await custodian_service.flow_timeseries(db, tenant["tenant_id"], days)


@router.get(
    "/stats/fees",
    summary="Fee aggregates",
    response_description="Total fees collected, per-day series, and the fee schedule.",
)
async def fee_stats(
    tenant: dict = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Fee totals over executed settlements with the fee schedule attached,
    so any consumer can verify the math independently."""
    return await custodian_service.fee_stats(db, tenant["tenant_id"])
