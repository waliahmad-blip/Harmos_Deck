"""GET /v1/trees, /v1/trees/proof/{receipt_id} and /v1/trees/consistency.

Public and read-only: a commitment is meant to be checked by anyone. The listing
carries leaf digests only; the consistency route proves the checkpoint log only
appended between two sizes. See services/trees_service.py for every rule.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.deps import get_db
from harmos.services import trees_service

router = APIRouter(prefix="/trees", tags=["Trees"])


@router.get("", summary="Day tree, checkpoint log and registry status")
async def get_trees(
    epoch_day: int | None = Query(None, ge=19700101, le=99991231,
                                  description="YYYYMMDD UTC; default the latest day with receipts"),
    include_receipt_ids: bool = Query(False,
                                      description="Include receipt_id per leaf (opt-in; default off for privacy)"),
    db: AsyncSession = Depends(get_db),
) -> dict:
    return await trees_service.trees(db, epoch_day, include_receipt_ids=include_receipt_ids)


@router.get("/proof/{receipt_id}", summary="Leaf to day root to checkpoint root to anchor")
async def get_receipt_proof(receipt_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    try:
        return await trees_service.receipt_proof(db, receipt_id)
    except trees_service.TreeLookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/consistency", summary="Consistency proof between two checkpoint sizes")
async def get_consistency(
    from_size: int = Query(..., ge=1, description="older checkpoint size"),
    to_size: int = Query(..., ge=1, description="newer checkpoint size"),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Prove the log only appended between two sizes. Public and read-only."""
    if from_size > to_size:
        raise HTTPException(status_code=400, detail="from_size must not exceed to_size")
    try:
        return await trees_service.consistency_proof(db, from_size, to_size)
    except trees_service.TreeLookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
