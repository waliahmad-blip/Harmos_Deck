# -*- coding: utf-8 -*-
"""SealVerifier — recompute, never trust.

Walks a stream, rebuilds each envelope from the stored columns, recomputes
the leaf, checks chain continuity and global ordering, and verifies each
signature against a key fetched OUT OF BAND from the delegation table.
Finally compares the head's new_state_hash to the live row, which is the
only check that catches tampering done outside SQLAlchemy.

Three verdicts: VERIFIED, LEGACY_UNSEALED, TAMPERED.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.lib.seal.canonical import canonical_bytes
from harmos.lib.seal.envelope import (
    GENESIS_PREV, REQUIRED_EVENT_FIELDS, leaf_hash)
from harmos.lib.seal.exceptions import VerificationError
from harmos.lib.seal.mixin import SealedEntityMixin
from harmos.lib.seal.models import PlaneCutoverModel, SealEventModel, SealStreamModel

__all__ = ["VerificationResult", "SealVerifier", "VERIFIED",
           "LEGACY_UNSEALED", "TAMPERED"]

VERIFIED = "VERIFIED"
LEGACY_UNSEALED = "LEGACY_UNSEALED"
TAMPERED = "TAMPERED"

_BODY_FIELDS = tuple(sorted(REQUIRED_EVENT_FIELDS))


@dataclass(frozen=True)
class VerificationResult:
    status: str
    stream_id: Optional[str] = None
    events_checked: int = 0
    reason: str = ""

    @property
    def ok(self) -> bool:
        return self.status == VERIFIED


class SealVerifier:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _public_key(self, key_id: str) -> str:
        from harmos.models.bazar import BazarSignerModel
        row = (await self.session.execute(
            select(BazarSignerModel).where(
                BazarSignerModel.key_id == key_id))).scalars().first()
        if row is None:
            raise VerificationError(f"key {key_id} has no delegation on file")
        if row.status != "ACTIVE":
            raise VerificationError(f"key {key_id} is {row.status}")
        return row.public_key_hex

    async def verify_stream(
        self,
        plane: str,
        object_type: str,
        object_id: str,
        *,
        live_entity: Optional[SealedEntityMixin] = None,
    ) -> VerificationResult:
        stream = (await self.session.execute(
            select(SealStreamModel).where(
                SealStreamModel.plane == plane,
                SealStreamModel.object_type == object_type,
                SealStreamModel.object_id == object_id)
        )).scalars().first()

        if stream is None:
            cut = (await self.session.execute(
                select(PlaneCutoverModel).where(
                    PlaneCutoverModel.plane == plane))).scalars().first()
            if cut is None or not cut.sealed_enabled:
                return VerificationResult(LEGACY_UNSEALED,
                                          reason="no stream, plane not cut over")
            return VerificationResult(TAMPERED, reason="no stream after cutover")

        events = (await self.session.execute(
            select(SealEventModel)
            .where(SealEventModel.stream_id == stream.stream_id)
            .order_by(SealEventModel.event_sequence.asc())
        )).scalars().all()
        if not events:
            return VerificationResult(TAMPERED, stream.stream_id,
                                      reason="stream exists with no leaves")

        from harmos.lib.seal.envelope import verify_seal_event

        prev = GENESIS_PREV
        last_seq = -1
        for index, row in enumerate(events):
            if row.event_sequence != index:
                return VerificationResult(
                    TAMPERED, stream.stream_id, index,
                    f"sequence gap at {row.event_sequence}")
            if row.prev_leaf_hash != prev:
                return VerificationResult(
                    TAMPERED, stream.stream_id, index, "prev hash break")
            if row.global_seq <= last_seq:
                return VerificationResult(
                    TAMPERED, stream.stream_id, index, "global order regressed")
            last_seq = row.global_seq

            # the signed body calls it deal_id; the column is object_id
            body = {f: getattr(row, f) for f in _BODY_FIELDS
                    if f != "deal_id"}
            body["deal_id"] = row.object_id
            expected = leaf_hash(body, row.occurred_at)
            if expected != row.leaf_hash:
                return VerificationResult(
                    TAMPERED, stream.stream_id, index, "leaf mismatch")

            try:
                key = await self._public_key(row.key_id)
                if not verify_seal_event(
                        {"body": body, "signature": row.signature_hex},
                        signer_public_key_hex=key):
                    return VerificationResult(
                        TAMPERED, stream.stream_id, index, "bad signature")
            except VerificationError as exc:
                return VerificationResult(
                    TAMPERED, stream.stream_id, index, str(exc))
            prev = row.leaf_hash

        if stream.chain_head != events[-1].leaf_hash:
            return VerificationResult(TAMPERED, stream.stream_id,
                                      reason="head does not match last leaf")
        if stream.chain_length != len(events):
            return VerificationResult(TAMPERED, stream.stream_id,
                                      reason="chain length mismatch")

        if live_entity is not None:
            from harmos.lib.seal.canonical import state_digest
            live = state_digest(live_entity.seal_state_snapshot())
            if live != events[-1].new_state_hash:
                return VerificationResult(
                    TAMPERED, stream.stream_id, len(events),
                    "live row diverges from sealed head")

        return VerificationResult(VERIFIED, stream.stream_id, len(events))

    async def verify_causal_order(self, upstream_stream_id: str,
                                  downstream_event_id: str) -> bool:
        up = (await self.session.execute(
            select(SealEventModel)
            .where(SealEventModel.stream_id == upstream_stream_id)
            .order_by(SealEventModel.global_seq.desc())
        )).scalars().first()
        down = (await self.session.execute(
            select(SealEventModel)
            .where(SealEventModel.event_id == downstream_event_id)
        )).scalars().first()
        if up is None or down is None:
            return False
        return up.global_seq < down.global_seq
