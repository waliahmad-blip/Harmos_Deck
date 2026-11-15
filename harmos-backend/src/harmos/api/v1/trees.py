"""GET /v1/trees and GET /v1/trees/proof/{receipt_id} — the three trees (D158 §5).

Public and read-only: a commitment is meant to be checked by anyone. The listing
carries leaf digests only; see services/trees_service.py for every rule.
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
    db: AsyncSession = Depends(get_db),
) -> dict:
    return await trees_service.trees(db, epoch_day)


@router.get("/proof/{receipt_id}", summary="Leaf to day root to checkpoint root to anchor")
async def get_receipt_proof(receipt_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    try:
        return await trees_service.receipt_proof(db, receipt_id)
    except trees_service.TreeLookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
