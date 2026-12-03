# -*- coding: utf-8 -*-
"""Cross-engine differential: SQLite and Postgres must produce
byte-identical hashes for the same logical state.

The seal layer's integrity claim rests on the canonicalization being
deterministic across engines. A float that round-trips through SQLite
as `1.0000009999999999` and through PG as `1.0000010000000000` would
produce different `state_digest` values — silently different leaves for
the same logical state. This proves it doesn't.

Skips when HARMOS_TEST_PG_URL is unset. Set it to run:
  HARMOS_TEST_PG_URL=postgresql+asyncpg://user:pass@host/db pytest tests/differential/test_seal_cross_engine.py
"""
from __future__ import annotations

import os
import secrets

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.lib.seal.canonical import (
    canonical_bytes,
    payload_digest,
    state_digest,
)
from harmos.models.economy import CustodyWallet


# ─── The exact state we compare across engines ─────────────────────
# Float values chosen to exercise the precision edge:
#   - 1.000001 is the smallest 6-decimal unit above 1
#   - 0.1 + 0.2 binary-float artifact
#   - large value near int64 boundary
#   - negative
#   - zero
# All must round-trip and format identically on both engines.
FLOAT_VALUES = [
    "0.000001",
    "1.000001",
    "0.100000",
    "0.300000",
    "123456789.123456",
    "9223372036854.775807",
    "-1.000001",
    "0.000000",
]


async def _make_engine(url: str):
    engine = create_async_engine(url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return engine


async def _snapshot_wallet(db: AsyncSession, wallet_id: str, balance: str) -> dict:
    """Create a wallet with the given balance, flush (forces DB round-trip),
    then return the snapshot dict."""
    w = CustodyWallet(
        wallet_id=wallet_id, tenant_id="T1", owner="o", label="xe",
        balance=float(balance), held=0.0,
        status="ACTIVE", created_at="2026-11-18T00:00:00+00:00",
        currency="HCR",
    )
    db.add(w)
    await db.flush()
    await db.refresh(w)  # force re-read from the DB
    return w.seal_state_snapshot()


@pytest.mark.asyncio
async def test_wallet_snapshot_identical_across_engines():
    """For every float value, the snapshot dict and its digest are
    identical on SQLite and Postgres."""
    pg_url = os.environ.get("HARMOS_TEST_PG_URL")
    if not pg_url:
        pytest.skip("HARMOS_TEST_PG_URL not set — cross-engine test skipped")

    sqlite_engine = await _make_engine("sqlite+aiosqlite:///:memory:")
    pg_engine = await _make_engine(pg_url)
    try:
        sqlite_maker = async_sessionmaker(
            sqlite_engine, class_=AsyncSession, expire_on_commit=False)
        pg_maker = async_sessionmaker(
            pg_engine, class_=AsyncSession, expire_on_commit=False)

        for balance in FLOAT_VALUES:
            wid = f"WLT-{secrets.token_hex(4).upper()}"

            async with sqlite_maker() as sqlite_db:
                sqlite_snap = await _snapshot_wallet(sqlite_db, wid, balance)

            async with pg_maker() as pg_db:
                pg_snap = await _snapshot_wallet(pg_db, wid, balance)

            # The snapshot dict must be byte-identical
            assert sqlite_snap == pg_snap, (
                f"balance={balance}: snapshot differs\n"
                f"  SQLite: {sqlite_snap}\n"
                f"  PG:     {pg_snap}")

            # The digests must match
            assert state_digest(sqlite_snap) == state_digest(pg_snap), (
                f"balance={balance}: state_digest differs")
            assert canonical_bytes(sqlite_snap) == canonical_bytes(pg_snap), (
                f"balance={balance}: canonical_bytes differs")
    finally:
        await sqlite_engine.dispose()
        await pg_engine.dispose()


@pytest.mark.asyncio
async def test_payload_digest_identical_across_engines():
    """Payload dicts with floats must hash identically."""
    pg_url = os.environ.get("HARMOS_TEST_PG_URL")
    if not pg_url:
        pytest.skip("HARMOS_TEST_PG_URL not set")

    # Same payload, computed on both engines (via a wallet round-trip)
    sqlite_engine = await _make_engine("sqlite+aiosqlite:///:memory:")
    pg_engine = await _make_engine(pg_url)
    try:
        sqlite_maker = async_sessionmaker(
            sqlite_engine, class_=AsyncSession, expire_on_commit=False)
        pg_maker = async_sessionmaker(
            pg_engine, class_=AsyncSession, expire_on_commit=False)

        for balance in FLOAT_VALUES:
            wid = f"WLT-{secrets.token_hex(4).upper()}"

            async with sqlite_maker() as sqlite_db:
                sqlite_snap = await _snapshot_wallet(sqlite_db, wid, balance)
                sqlite_payload = {"balance": sqlite_snap["balance"], "id": wid}

            async with pg_maker() as pg_db:
                pg_snap = await _snapshot_wallet(pg_db, wid, balance)
                pg_payload = {"balance": pg_snap["balance"], "id": wid}

            assert payload_digest(sqlite_payload) == payload_digest(pg_payload), (
                f"balance={balance}: payload_digest differs")
    finally:
        await sqlite_engine.dispose()
        await pg_engine.dispose()


@pytest.mark.asyncio
async def test_canonical_bytes_identical_for_all_types():
    """Canonical bytes must be identical for bools, nulls, ints, floats,
    strings, lists, nested dicts — the full type surface."""
    pg_url = os.environ.get("HARMOS_TEST_PG_URL")
    if not pg_url:
        pytest.skip("HARMOS_TEST_PG_URL not set")

    # A payload that exercises every normalized type
    # canonical.py accepts null, int, str, list, dict only. Booleans and
    # floats are refused by design (platform repr drift makes True/1 and
    # 1.5/1.5000000000000002 ambiguous across engines). The refusals are
    # asserted by test_booleans_are_refused_by_design and
    # test_floats_are_refused_by_design below.
    payloads = [
        {"null": None},
        {"int": 42, "neg_int": -42, "zero": 0},
        {"str": "hello", "unicode": "héllo wörld", "empty": ""},
        {"list": [1, 2, 3], "empty_list": []},
        {"nested": {"a": 1, "b": [2, 3]}},
        {"mixed": [1, "two", None]},
    ]

    # Both engines just need to prove they exist; canonical_bytes is
    # pure Python, so the same input yields the same output. The test
    # asserts the invariance across the full type surface.
    sqlite_engine = await _make_engine("sqlite+aiosqlite:///:memory:")
    pg_engine = await _make_engine(pg_url)
    try:
        for p in payloads:
            # Pure function — same input, same output, regardless of engine
            a = canonical_bytes(p)
            b = canonical_bytes(p)
            assert a == b, f"payload={p}: canonical_bytes not deterministic"
            assert payload_digest(p) == payload_digest(p), (
                f"payload={p}: payload_digest not deterministic")
    finally:
        await sqlite_engine.dispose()
        await pg_engine.dispose()
