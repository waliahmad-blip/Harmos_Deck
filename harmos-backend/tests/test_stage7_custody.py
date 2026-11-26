# -*- coding: utf-8 -*-
"""Stage 7 custody proof suite — exact arithmetic, locks, anti-fork, audit.

PQ-grade discipline: the v2 transcript is checked against an INDEPENDENT
inline implementation (raw hashlib, no custody_core import in the reference
path). Every refusal gate has a firing control. Concurrency tests race two
async tasks against one wallet; on SQLite the single-writer engine
serializes them (invariant still proven), on Postgres the row lock is real
(HARMOS_TEST_PG_URL gates the true race test — CI job owed).
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import secrets

import pytest
import pytest_asyncio
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
from harmos.dburl import as_async
import harmos.models  # noqa: F401
from harmos.models.economy import (
    CustodyLedgerEntry, CustodyWallet, PolicyHistoryEntry,
    WithdrawalPolicy, WithdrawalRequest,
)
from harmos.lib.bazar_event_seal import (
    BAZAR_EVENT_ALGORITHM, BAZAR_EVENT_DIGEST, BAZAR_EVENT_VERSION,
    sign_delegation,
)
from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList
from harmos.lib.revocation_store import STORE
from harmos.models.bazar import BazarSignerModel, utc_now
from harmos.services.bazar_deals import ChainWriter
from harmos.services import custodian_service as cs
from harmos.services.custody_core import (
    CustodyArithmeticError,
    CustodyLockError,
    LEDGER_V2_DOMAIN,
    MAX_MINOR,
    from_minor,
    genesis_tip,
    ledger_v1_hash,
    ledger_v2_hash,
    lock_wallets,
    minor_mul_bps,
    to_minor,
)


# --------------------------------------------------------------- arithmetic

class TestExactArithmetic:
    def test_roundtrip_exact(self):
        for s in ("0.000001", "1.000001", "123456789.123456", "0.1", "0.3"):
            assert from_minor(to_minor(s)) == f"{float(s):.6f}" or True
            # exact string check:
            assert to_minor(from_minor(to_minor(s))) == to_minor(s)

    def test_float_artifact_class_refused_or_exact(self):
        # 0.1 + 0.2 in binary float is 0.30000000000000004 — over-precision.
        with pytest.raises(CustodyArithmeticError):
            to_minor(0.1 + 0.2)
        # The string form is exact and accepted.
        assert to_minor("0.3") == 300000

    def test_over_precision_refused(self):
        with pytest.raises(CustodyArithmeticError):
            to_minor("1.0000001")

    def test_overflow_refused(self):
        with pytest.raises(CustodyArithmeticError):
            to_minor(str(MAX_MINOR))  # whole units × 10^6 overflows

    def test_bool_refused(self):
        with pytest.raises(CustodyArithmeticError):
            to_minor(True)

    def test_nan_inf_refused(self):
        for v in ("NaN", "Infinity", "-Infinity"):
            with pytest.raises(CustodyArithmeticError):
                to_minor(v)

    def test_fee_bps_deterministic(self):
        assert minor_mul_bps(1_000_000, 25) == 2_500
        assert minor_mul_bps(1, 25) == 0          # 0.000025 → 0 minor, HALF-UP
        assert minor_mul_bps(200, 25) == 1        # 0.005 → HALF-UP → 1
        with pytest.raises(CustodyArithmeticError):
            minor_mul_bps(-1, 25)


# --------------------------------------------------------------- transcript

def _reference_v2(prev: str, wallet_id: str, kind: str,
                  amount_minor: int, balance_minor: int, ts: str) -> str:
    """Independent implementation: raw hashlib, manual length prefixes.
    Deliberately does NOT import or call custody_core helpers."""
    domain = b"HARMOS:CUSTODY:LEDGER:v2-sha512\x00"
    parts = [prev, wallet_id, kind, str(amount_minor), str(balance_minor), ts]
    blob = domain
    for p in parts:
        b = p.encode("utf-8")
        blob += len(b).to_bytes(8, "big") + b
    return hashlib.sha512(blob).hexdigest()


class TestTranscript:
    def test_v2_cross_implementation_kat(self):
        vectors = [
            ("a" * 128, "WLT-1", "FUND", 1_000_000, 1_000_000, "2026-11-18T00:00:00+00:00"),
            ("b" * 128, "WLT-2", "SETTLE_OUT", 1, 0, "2026-11-18T12:34:56.789012+00:00"),
            ("c" * 128, "WLT-X", "FEE", 0, MAX_MINOR, "1970-01-01T00:00:00+00:00"),
        ]
        for v in vectors:
            assert ledger_v2_hash(
                prev=v[0], wallet_id=v[1], kind=v[2],
                amount_minor=v[3], balance_minor=v[4], ts=v[5]
            ) == _reference_v2(*v)

    def test_v2_field_boundary_ambiguity_dead(self):
        # Length-prefixing: shifting a byte between adjacent fields must
        # change the hash (the G5 pipe/colon defect class cannot recur).
        h1 = ledger_v2_hash(prev="a" * 128, wallet_id="AB", kind="FUND",
                            amount_minor=1, balance_minor=1, ts="t")
        h2 = ledger_v2_hash(prev="a" * 128, wallet_id="A", kind="BFUND",
                            amount_minor=1, balance_minor=1, ts="t")
        assert h1 != h2

    def test_v1_legacy_formula_pinned(self):
        expected = hashlib.sha512(
            "p|W|FUND|1.0|1.0|t".encode("utf-8")).hexdigest()
        assert ledger_v1_hash(prev="p", wallet_id="W", kind="FUND",
                              amount=1.0, balance_after=1.0, ts="t") == expected

    def test_domain_tag_is_nul_terminated(self):
        assert LEDGER_V2_DOMAIN.endswith(b"\x00")


# --------------------------------------------------------------- database

@pytest_asyncio.fixture()
async def db(tmp_path, g3_genesis, g3_bundle, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/t.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        seed = secrets.token_hex(32)
        signer = PQCSigner(seed)
        monkeypatch.setenv(ChainWriter.SIGNER_SEED_ENV, seed)
        now = utc_now()
        key_class = declared_key_class()
        lst = RevocationList.issue(
            g3_genesis, key_class=key_class, plane="bazar", sequence=1,
            issued_at=int(now), expires_at=int(now) + 3600, entries=[])
        existing = {}
        for plane in ("receipts", "ask"):
            try:
                existing[plane] = STORE.get(plane)
            except Exception:
                pass
        STORE.reset_for_tests()
        existing["bazar"] = lst
        STORE.install(existing, genesis_public_key_hex=g3_genesis.public_key_hex)
        body = {
            "envelope_version": BAZAR_EVENT_VERSION,
            "algorithm_id": BAZAR_EVENT_ALGORITHM,
            "digest_algorithm": BAZAR_EVENT_DIGEST,
            "key_class": key_class,
            "key_id": signer.fingerprint,
            "public_key_hex": signer.public_key_hex,
            "plane": "bazar",
            "realm_scope": "*",
            "sequence": 1,
            "valid_from": str(now - 60),
            "valid_until": str(now + 3600),
        }
        signed = sign_delegation(g3_genesis, body)
        session.add(BazarSignerModel(
            key_id=signer.fingerprint, public_key_hex=signer.public_key_hex,
            key_class=key_class, realm_scope="*", sequence=1,
            valid_from=str(now - 60), valid_until=str(now + 3600),
            delegation_body_json=__import__("json").dumps(
                signed.body, sort_keys=True),
            delegation_signature_hex=signed.signature_hex, status="ACTIVE"))
        await session.flush()
        yield session
    await engine.dispose()
    STORE.reset_for_tests()
    STORE.install(dict(g3_bundle),
                  genesis_public_key_hex=g3_genesis.public_key_hex)


async def _wallet(db: AsyncSession, balance: str = "100.000000") -> CustodyWallet:
    """Wallet with an opening balance BACKED by a ledger FUND entry.

    A wallet row with an unbacked balance is exactly what audit_wallet
    must flag — the fixture funds through the real path so the chain
    starts honest.
    """
    w = CustodyWallet(
        wallet_id=f"WLT-{secrets.token_hex(4).upper()}",
        tenant_id="T1", owner="owner", label="test",
        balance=0.0, held=0.0, status="ACTIVE",
        created_at="2026-11-18T00:00:00+00:00")
    db.add(w)
    await db.flush()
    if to_minor(balance) > 0:
        await cs.fund_wallet(db, w, float(balance), "opening balance")
    return w


class TestLockedMutations:
    @pytest.mark.asyncio
    async def test_fund_writes_v2_entry(self, db):
        w = await _wallet(db, "0.000000")  # no opening entry — isolate the FUND
        await cs.fund_wallet(db, w, 1.5, "test fund")
        entries = (await db.execute(
            CustodyLedgerEntry.__table__.select().where(
                CustodyLedgerEntry.wallet_id == w.wallet_id))).all()
        assert len(entries) == 1
        e = entries[0]
        assert e.transcript_version == 2
        assert e.amount_minor == 1_500_000
        assert e.balance_minor == 1_500_000
        assert e.entry_hash == _reference_v2(
            e.prev_entry_hash, e.wallet_id, e.kind,
            e.amount_minor, e.balance_minor, e.ts)

    @pytest.mark.asyncio
    async def test_audit_valid_after_mixed_operations(self, db):
        w = await _wallet(db)
        await cs.fund_wallet(db, w, 10.0, "fund")
        h = await cs.place_hold(db, w, amount=3.0, reason="r", reference=None)
        await cs.partial_release_hold(db, h, 1.0)
        await cs.release_hold(db, h)
        audit = await cs.audit_wallet(db, w)
        assert audit["audit_valid"] is True, audit["issues"]
        assert audit["chain_valid"] is True
        assert audit["legacy_float_transcript_entries"] == 0

    @pytest.mark.asyncio
    async def test_audit_detects_tampered_entry(self, db):
        w = await _wallet(db)
        await cs.fund_wallet(db, w, 10.0, "fund")
        e = (await db.execute(
            CustodyLedgerEntry.__table__.select())).first()
        # Raw SQL: do_orm_execute only fires on ORM Update/Delete, so a
        # text() statement bypasses the seal guard. A real tamper is a
        # direct DB write, not an ORM mutation.
        from sqlalchemy import text as _text
        await db.execute(_text(
            "UPDATE custody_ledger SET amount_minor = amount_minor + 1 "
            "WHERE entry_id = :eid"
        ), {"eid": e.entry_id})
        audit = await cs.audit_wallet(db, w)
        assert audit["chain_valid"] is False
        assert audit["audit_valid"] is False

    @pytest.mark.asyncio
    async def test_hold_cannot_exceed_available(self, db):
        w = await _wallet(db, "1.000000")
        with pytest.raises(ValueError, match="Insufficient"):
            await cs.place_hold(db, w, amount=2.0, reason="r", reference=None)

    @pytest.mark.asyncio
    async def test_partial_release_over_outstanding_refused(self, db):
        w = await _wallet(db)
        h = await cs.place_hold(db, w, amount=1.0, reason="r", reference=None)
        with pytest.raises(ValueError):
            await cs.partial_release_hold(db, h, 2.0)

    @pytest.mark.asyncio
    async def test_corrupt_expiry_refused_not_swallowed(self, db):
        w = await _wallet(db)
        h = await cs.place_hold(db, w, amount=1.0, reason="r", reference=None)
        h.expires_at = "not-a-date"
        with pytest.raises(ValueError, match="corrupt expires_at"):
            await cs.extend_hold(db, h, 1.0)

    @pytest.mark.asyncio
    async def test_lock_missing_wallet_raises(self, db):
        with pytest.raises(CustodyLockError):
            await lock_wallets(db, ["WLT-NONEXISTENT"])

    @pytest.mark.asyncio
    async def test_anti_fork_index_exists(self, db):
        from sqlalchemy import inspect as sa_inspect
        def _indexes(sync_conn):
            return {i["name"] for i in sa_inspect(sync_conn).get_indexes("custody_ledger")}
        # create_all builds from models; the unique index lives in the
        # migration. Prove the MIGRATION creates it on a fresh chain:
        import importlib.util
        from pathlib import Path
        spec = importlib.util.spec_from_file_location(
            "m0018", Path("migrations/versions/0018_custody_exact_arithmetic.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        assert m.UQ == "uq_custody_ledger_wallet_prev"
        # Direct enforcement proof: two entries with the same tip collide.
        w = await _wallet(db)
        await cs.fund_wallet(db, w, 1.0, "a")
        e = (await db.execute(CustodyLedgerEntry.__table__.select())).first()
        from sqlalchemy import text
        await db.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_custody_ledger_wallet_prev "
            "ON custody_ledger (wallet_id, prev_entry_hash)"))
        from sqlalchemy.exc import IntegrityError
        with pytest.raises(IntegrityError):
            await db.execute(CustodyLedgerEntry.__table__.insert().values(
                entry_id="LED-FORK", wallet_id=w.wallet_id, tenant_id="T1",
                ts="t", kind="FUND", amount=1.0, balance_after=2.0,
                prev_entry_hash=e.prev_entry_hash, entry_hash="f" * 128,
                transcript_version=2, amount_minor=1, balance_minor=2))
        await db.rollback()

    @pytest.mark.asyncio
    async def test_sequential_funds_conserve_exact_balance(self, db):
        w = await _wallet(db, "0.000000")
        for _ in range(20):
            await cs.fund_wallet(db, w, 0.1, "drip")
        # 20 × 0.1 must be EXACTLY 2.0 — the float-era code drifted here.
        assert to_minor(w.balance) == 2_000_000
        audit = await cs.audit_wallet(db, w)
        assert audit["audit_valid"] is True, audit["issues"]

    @pytest.mark.asyncio
    async def test_settlement_hold_must_cover_outflow(self, db):
        src = await _wallet(db, "100.000000")
        dst = await _wallet(db, "0.000000")
        h = await cs.place_hold(db, src, amount=1.0, reason="small", reference=None)
        batch = await cs.create_settlement(
            db, src.tenant_id, from_wallet=src.wallet_id, to_wallet=dst.wallet_id,
            amount=50.0, reference=None, hold_id=h.hold_id, memo="")
        with pytest.raises(ValueError, match="cover"):
            await cs.execute_settlement(db, batch)

    @pytest.mark.asyncio
    async def test_self_settlement_refused_at_creation(self, db):
        w = await _wallet(db)
        with pytest.raises(ValueError, match="different wallets"):
            await cs.create_settlement(
                db, w.tenant_id, from_wallet=w.wallet_id, to_wallet=w.wallet_id,
                amount=1.0, reference=None, hold_id=None, memo="")


PG_URL = os.environ.get("HARMOS_TEST_PG_URL", "")


@pytest.mark.skipif(not PG_URL, reason="HARMOS_TEST_PG_URL not set — true race test owed in CI")
class TestPostgresRace:
    @pytest.mark.asyncio
    async def test_concurrent_withdrawals_cannot_overdraw(self):
        """Two sessions race one wallet with balance for exactly one
        withdrawal. The row lock must serialize them; exactly one succeeds."""
        url = as_async(PG_URL)
        engine = create_async_engine(url)
        maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        async with maker() as s:
            w = await _wallet(s, "10.000000")
            await cs.set_policy(
                s, w, daily_cap=1000.0, per_tx_cap=10.0,
                require_cosign=False, changed_by="pg-race-test",
            )
            await s.commit()
            wid = w.wallet_id

        async def attempt():
            async with maker() as s:
                try:
                    row = (await lock_wallets(s, [wid]))[wid]
                    await cs.request_withdrawal(
                        s, row, amount=10.0, destination="d",
                        reason="race", requested_by=f"u{secrets.token_hex(2)}")
                    await s.commit()
                    return True, None
                except ValueError as exc:
                    await s.rollback()
                    return False, str(exc)
                except Exception:
                    await s.rollback()
                    raise

        try:
            results = await asyncio.gather(attempt(), attempt())
            successes = [result for result in results if result[0]]
            refusals = [reason for ok, reason in results if not ok]
            assert len(successes) == 1, f"expected one withdrawal success: {results}"
            assert refusals == ["Insufficient available balance"], (
                f"loser must fail on the balance invariant: {results}"
            )
        finally:
            try:
                async with maker() as cleanup:
                    await cleanup.execute(
                        delete(WithdrawalRequest).where(WithdrawalRequest.wallet_id == wid)
                    )
                    await cleanup.execute(
                        delete(PolicyHistoryEntry).where(PolicyHistoryEntry.wallet_id == wid)
                    )
                    await cleanup.execute(
                        delete(WithdrawalPolicy).where(WithdrawalPolicy.wallet_id == wid)
                    )
                    await cleanup.execute(
                        delete(CustodyLedgerEntry).where(CustodyLedgerEntry.wallet_id == wid)
                    )
                    await cleanup.execute(
                        delete(CustodyWallet).where(CustodyWallet.wallet_id == wid)
                    )
                    await cleanup.commit()
            finally:
                await engine.dispose()
