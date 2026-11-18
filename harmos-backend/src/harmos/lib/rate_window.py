# -*- coding: utf-8 -*-
"""Shared sliding-window rate limiter — ONE implementation, DB-backed.

Stage-7 audit fix (H-2, D99/C12): the three in-process limiters (ask,
proxy, polish) are replaced by this single store. Process memory cannot
hold a cross-worker budget: 4 workers meant 4x every cap, and a restart
reset every window. The database is the shared truth.

Design:
- One row per served call: (bucket, served_at REAL epoch seconds).
- check() runs in ONE transaction: prune stale hits, count, insert if
  under the limit. On Postgres the transaction takes a row lock on the
  bucket's sentinel via SELECT ... FOR UPDATE on the hits themselves;
  concurrent checks on one bucket serialize. On SQLite the single-writer
  engine serializes already.
- A denied call does NOT consume a slot (same semantics as the retired
  limiters — the window counts served calls).
- Wall-clock epoch seconds, not monotonic: monotonic clocks are
  per-process and meaningless across workers.
- No fallback backend. No in-memory mode. If the database is down the
  limiter RAISES — fail closed, never fail open.
"""
from __future__ import annotations

import time
from typing import Final, Tuple

from sqlalchemy import Column, Float, Index, Integer, String, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.database import Base

__all__ = ["RateWindowHit", "RateWindowStore", "RATE_WINDOW_TABLE"]

RATE_WINDOW_TABLE: Final[str] = "rate_windows"


class RateWindowHit(Base):
    """One served call inside a sliding window. Pruned as it ages out."""

    __tablename__ = RATE_WINDOW_TABLE

    id = Column(Integer, primary_key=True, autoincrement=True)
    bucket = Column(String(191), nullable=False)
    served_at = Column(Float, nullable=False)

    __table_args__ = (
        Index("ix_rate_windows_bucket_ts", "bucket", "served_at"),
    )


class RateWindowStore:
    """The one limiter. Callers pass their own AsyncSession (their
    transaction) or let the store open one from the app session factory."""

    async def check(self, db: AsyncSession, bucket: str, limit: int,
                    window_s: float) -> Tuple[bool, float]:
        """(allowed, retry_after_s). Atomic prune-count-insert.

        The caller's session must be inside a transaction; the store
        flushes but never commits — the caller owns the commit boundary.
        """
        if limit < 1 or window_s <= 0:
            raise ValueError("limit must be >= 1 and window positive")
        if not bucket or len(bucket) > 191:
            raise ValueError("bucket must be 1..191 chars")
        now = time.time()
        horizon = now - window_s
        # Prune aged-out hits for this bucket.
        await db.execute(
            delete(RateWindowHit).where(
                RateWindowHit.bucket == bucket,
                RateWindowHit.served_at <= horizon,
            )
        )
        # Lock the bucket's remaining hits (Postgres FOR UPDATE; SQLite
        # no-op — single writer). Serializes concurrent checks per bucket.
        hits = (await db.execute(
            select(RateWindowHit.served_at)
            .where(RateWindowHit.bucket == bucket)
            .order_by(RateWindowHit.served_at)
            .with_for_update()
        )).scalars().all()
        if len(hits) >= limit:
            retry = max(0.1, window_s - (now - hits[0]))
            return False, round(retry, 1)
        db.add(RateWindowHit(bucket=bucket, served_at=now))
        await db.flush()
        return True, 0.0

    async def prune_all(self, db: AsyncSession, max_window_s: float) -> int:
        """Global prune of hits older than the largest configured window.
        Called by a periodic maintenance path; bounded, never unbounded."""
        result = await db.execute(
            delete(RateWindowHit).where(
                RateWindowHit.served_at <= time.time() - max_window_s)
        )
        return int(result.rowcount or 0)


    async def check_own_session(self, bucket: str, limit: int,
                                window_s: float) -> Tuple[bool, float]:
        """check() in the store's own committed transaction.

        The limiter's budget is independent of the caller's work: a
        served call consumes its slot even if the caller later fails.
        Database down => raises => fail closed.
        """
        from harmos.database import AsyncSessionLocal
        async with AsyncSessionLocal() as session:
            async with session.begin():
                return await self.check(session, bucket, limit, window_s)


#: The one store instance. Stateless — safe to share across workers
#: because all state lives in the database.
STORE: Final[RateWindowStore] = RateWindowStore()
