"""GET /v1/proof/summary — the PROOF panel's data, every value with provenance (D158 §7)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.api.v1.oracle import _probe_signer_status
from harmos.deps import get_db
from harmos.services import proof_service

router = APIRouter(prefix="/proof", tags=["Proof"])


@router.get("/summary", summary="Ledger counts, roots, signer probe, fleet, battery, suite, builder, wire v2")
async def get_proof_summary(db: AsyncSession = Depends(get_db)) -> dict:
    fleet = await run_in_threadpool(proof_service._model_fleet)
    probe = await run_in_threadpool(_probe_signer_status)
    return await proof_service.summary(db, lambda: probe, fleet)
