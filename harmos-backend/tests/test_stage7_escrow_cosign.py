# -*- coding: utf-8 -*-
"""Escrow cosign proof suite — real ML-DSA-87, persistent, replay-safe."""
from __future__ import annotations

import secrets

import pytest
import pytest_asyncio
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.api.v1.conclave import EscrowCosignRequest, cosign_escrow
from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.lib.merkle import PQCSigner
from harmos.models.core import EscrowAction, EscrowCosignature
from harmos.models.economy import CustodyCosigner

CONTEXT = b"HARMOS-SIG-V2:conclave:escrow_cosign"


@pytest_asyncio.fixture()
async def db(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/escrow.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        yield session
    await engine.dispose()


def _message(row: EscrowAction, signer_id: str, role: str, reason: str) -> bytes:
    fields = (
        row.escrow_id, row.receipt_id, row.agent_id, row.tool_name,
        row.parameters_json, row.status, signer_id, role, reason,
    )
    return b"".join(len(f.encode("utf-8")).to_bytes(8, "big") + f.encode("utf-8")
                    for f in fields)


async def _escrow(db: AsyncSession) -> EscrowAction:
    row = EscrowAction(
        escrow_id=f"ESC-{secrets.token_hex(4).upper()}",
        receipt_id="RCPT-1", created_at="2026-11-18T00:00:00+00:00",
        agent_id="agent-1", tool_name="process_refund",
        parameters_json='{"amount": 10}', confidence_score=0.9,
        reasoning="test", status="PENDING_REVIEW")
    db.add(row)
    await db.flush()
    return row


async def _signer(db: AsyncSession, signer_id="cosigner", status="ACTIVE") -> PQCSigner:
    signer = PQCSigner(secrets.token_hex(32))
    db.add(CustodyCosigner(
        signer_id=signer_id, tenant_id="T1", public_key_hex=signer.public_key_hex,
        status=status, created_at="2026-11-18T00:00:00+00:00"))
    await db.flush()
    return signer


def _body(signer: PQCSigner, row: EscrowAction, *, signer_id="cosigner",
          role="COMPLIANCE_OFFICER", reason="approved", context=CONTEXT):
    sig = signer.sign(_message(row, signer_id, role, reason), context=context)
    return EscrowCosignRequest(
        cosigner_identity=signer_id, cosigner_role=role,
        signature_token=sig, reason=reason)


class TestEscrowCosign:
    @pytest.mark.asyncio
    async def test_valid_cosign_persists(self, db):
        row = await _escrow(db)
        signer = await _signer(db)
        body = _body(signer, row)
        out = await cosign_escrow(row.escrow_id, body, db)
        assert out["success"] is True
        assert out["total_cosignatures"] == 1
        stored = (await db.execute(
            __import__("sqlalchemy").select(EscrowCosignature))).scalars().all()
        assert len(stored) == 1
        assert stored[0].signature_hex == body.signature_token

    @pytest.mark.asyncio
    async def test_wrong_key_refused(self, db):
        row = await _escrow(db)
        await _signer(db)
        attacker = PQCSigner(secrets.token_hex(32))
        body = _body(attacker, row)
        with pytest.raises(HTTPException) as exc:
            await cosign_escrow(row.escrow_id, body, db)
        assert exc.value.status_code == 409

    @pytest.mark.asyncio
    async def test_wrong_context_refused(self, db):
        row = await _escrow(db)
        signer = await _signer(db)
        body = _body(signer, row, context=b"HARMOS-SIG-V2:receipts:conservation")
        with pytest.raises(HTTPException) as exc:
            await cosign_escrow(row.escrow_id, body, db)
        assert exc.value.status_code == 409

    @pytest.mark.asyncio
    async def test_tampered_transcript_refused(self, db):
        row = await _escrow(db)
        signer = await _signer(db)
        body = _body(signer, row)
        row.tool_name = "tampered_tool"
        with pytest.raises(HTTPException) as exc:
            await cosign_escrow(row.escrow_id, body, db)
        assert exc.value.status_code == 409

    @pytest.mark.asyncio
    async def test_wrong_role_refused(self, db):
        row = await _escrow(db)
        signer = await _signer(db)
        body = _body(signer, row, role="AUDITOR")
        body.cosigner_role = "COMPLIANCE_OFFICER"
        with pytest.raises(HTTPException) as exc:
            await cosign_escrow(row.escrow_id, body, db)
        assert exc.value.status_code == 409

    @pytest.mark.asyncio
    async def test_unregistered_signer_refused(self, db):
        row = await _escrow(db)
        signer = PQCSigner(secrets.token_hex(32))
        body = _body(signer, row, signer_id="ghost")
        with pytest.raises(HTTPException) as exc:
            await cosign_escrow(row.escrow_id, body, db)
        assert exc.value.status_code == 409

    @pytest.mark.asyncio
    async def test_revoked_signer_refused(self, db):
        row = await _escrow(db)
        signer = await _signer(db, status="REVOKED")
        body = _body(signer, row)
        with pytest.raises(HTTPException) as exc:
            await cosign_escrow(row.escrow_id, body, db)
        assert exc.value.status_code == 409

    @pytest.mark.asyncio
    async def test_replay_refused(self, db):
        row = await _escrow(db)
        signer = await _signer(db)
        body = _body(signer, row)
        await cosign_escrow(row.escrow_id, body, db)
        with pytest.raises(HTTPException) as exc:
            await cosign_escrow(row.escrow_id, body, db)
        assert exc.value.status_code == 409

    @pytest.mark.asyncio
    async def test_missing_escrow_refused(self, db):
        signer = await _signer(db)
        row = await _escrow(db)
        body = _body(signer, row)
        with pytest.raises(HTTPException) as exc:
            await cosign_escrow("ESC-MISSING", body, db)
        assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_two_different_signers_accumulate(db):
    row = await _escrow(db)
    first = await _signer(db, signer_id="one")
    second = await _signer(db, signer_id="two")
    await cosign_escrow(row.escrow_id, _body(first, row, signer_id="one"), db)
    out = await cosign_escrow(row.escrow_id, _body(second, row, signer_id="two"), db)
    assert out["total_cosignatures"] == 2


@pytest.mark.asyncio
async def test_the_same_signer_twice_is_refused(db):
    row = await _escrow(db)
    signer = await _signer(db)
    body = _body(signer, row)
    await cosign_escrow(row.escrow_id, body, db)
    with pytest.raises(HTTPException) as exc:
        await cosign_escrow(row.escrow_id, _body(signer, row), db)
    assert exc.value.status_code == 409


def test_an_empty_signature_is_refused_by_the_model():
    """The request model pins the ML-DSA-87 hex length before the handler runs."""
    with pytest.raises(ValidationError):
        EscrowCosignRequest(cosigner_identity="cosigner",
                            cosigner_role="COMPLIANCE_OFFICER",
                            signature_token="", reason="approved")


@pytest.mark.asyncio
async def test_a_wrong_length_signature_is_refused(db):
    row = await _escrow(db)
    await _signer(db)
    body = EscrowCosignRequest(cosigner_identity="cosigner",
                               cosigner_role="COMPLIANCE_OFFICER",
                               signature_token="00" * 4627,  # correct length, wrong bytes
                               reason="approved")
    with pytest.raises(HTTPException) as exc:
        await cosign_escrow(row.escrow_id, body, db)
    assert exc.value.status_code == 409
