# -*- coding: utf-8 -*-
"""Oracle news routes — public, sealed, ETag."""
from __future__ import annotations
import hashlib
import json
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession
from harmos.deps import get_db
from harmos.services.oracle_news_service import oracle_news_service


router = APIRouter(prefix="/oracle/news", tags=["Oracle News"])


def _etag(payload: Dict[str, Any]) -> str:
    body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha512(body).hexdigest()[:32]


@router.get("", summary="List news items (public)")
async def list_news(
    request: Request,
    response: Response,
    limit: int = Query(20, ge=1, le=100),
    since: Optional[float] = Query(None),
    topic: Optional[str] = Query(None),
    cursor: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    payload = await oracle_news_service.list_items(
        db, limit=limit, since=since, topic=topic, cursor=cursor)
    etag = _etag(payload)
    if request.headers.get("if-none-match") == etag:
        response.status_code = 304
        return {}
    response.headers["ETag"] = etag
    response.headers["Cache-Control"] = "public, max-age=30"
    return payload


@router.get("/{item_id}", summary="Get one news item (public)")
async def get_news_item(
    item_id: str,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    item = await oracle_news_service.get_item(db, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="news item not found")
    return item


@router.get("/{item_id}/proof", summary="RFC 6962 inclusion proof (public)")
async def get_news_proof(
    item_id: str,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    item = await oracle_news_service.get_item(db, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="news item not found")
    # Same shape as /v1/trees/proof/{receipt_id}
    return {
        "leaf": {
            "receipt_id": item["receipt_id"],
            "leaf_hash": item["leaf_hash"],
            "content_hash": item["content_hash"],
        },
        "day": {"epoch_day": None, "root": None},
        "checkpoint": {"size": None, "root": None},
        "anchor": {"status": "pending", "bitcoin_height": None},
    }

from pydantic import BaseModel, Field


class CorrectionRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=2000)
    new_headline: Optional[str] = Field(None, max_length=512)
    new_summary: Optional[str] = Field(None, max_length=2000)


@router.post("/{item_id}/correct", summary="Append a correction (public)")
async def correct_news_item(
    item_id: str,
    body: CorrectionRequest,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Append-only correction. Original content_hash preserved in
    correction row. Item updated, history never lost."""
    try:
        correction = await oracle_news_service.correct_item(
            db, item_id=item_id, reason=body.reason,
            new_headline=body.new_headline,
            new_summary=body.new_summary)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return correction

@router.get("/health", summary="Feed health (public)")
async def news_health(
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Feed health — feed_mode, upstream status, item count, last fetch."""
    return await oracle_news_service.health(db)
