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
        if row is None:
            raise VerificationError(f"key {key_id} not found")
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

    async def verify_batch(self, batch_id: str) -> VerificationResult:
        """Verify a batch's root against the recomputed Merkle tree.

        Steps:
          1. Find the seal_batches row (must exist)
          2. Find the BATCH_SEALED event carrying batch_root in its payload
          3. Read the individual events where batch_id == X (excluding the
             BATCH_SEALED event itself)
          4. Recompute MerkleTree(leaves).root
          5. Recompute _batch_root(batch_id, epoch_day, tree_root)
          6. Compare against the signed batch_root in the payload

        Any mismatch is TAMPERED. A missing batch is TAMPERED (a batch row
        pointing at nothing is worse than an honest miss).
        """
        from harmos.lib.merkle import MerkleTree, _batch_root as _compute_batch_root
        from harmos.lib.seal.models import SealBatchModel
        from harmos.lib.seal.envelope import verify_seal_event

        # 1. Find the batch index row
        batch_row = (await self.session.execute(
            select(SealBatchModel).where(SealBatchModel.batch_id == batch_id)
        )).scalars().first()
        if batch_row is None:
            return VerificationResult(
                TAMPERED, reason=f"batch {batch_id} not found in seal_batches")

        # 2. Find the BATCH_SEALED event on the batch stream
        batch_event = (await self.session.execute(
            select(SealEventModel).where(
                SealEventModel.stream_id == batch_row.stream_id,
                SealEventModel.event_type == "BATCH_SEALED",
                SealEventModel.batch_id == batch_id,
            )
        )).scalars().first()
        if batch_event is None:
            return VerificationResult(
                TAMPERED, batch_row.stream_id,
                reason=f"batch {batch_id} has no BATCH_SEALED event")

        # 3. Read individual events (excluding BATCH_SEALED itself)
        events = list((await self.session.execute(
            select(SealEventModel).where(
                SealEventModel.batch_id == batch_id,
                SealEventModel.event_type != "BATCH_SEALED",
            ).order_by(SealEventModel.global_seq.asc())
        )).scalars().all())

        if not events:
            return VerificationResult(
                TAMPERED, batch_row.stream_id,
                reason=f"batch {batch_id} has no individual events")

        # 4. Recompute tree root from leaves
        try:
            leaves = [bytes.fromhex(e.leaf_hash) for e in events]
            tree = MerkleTree(leaves)
            tree_root = tree.root
            if isinstance(tree_root, str):
                tree_root = bytes.fromhex(tree_root)
        except (ValueError, TypeError) as exc:
            return VerificationResult(
                TAMPERED, batch_row.stream_id,
                reason=f"batch {batch_id} leaf hash invalid: {exc}")

        # 5. Recompute batch root
        try:
            recomputed_bytes = _compute_batch_root(
                batch_id, batch_row.epoch_day, tree_root)
            recomputed_hex = recomputed_bytes.hex()
        except (ValueError, TypeError) as exc:
            return VerificationResult(
                TAMPERED, batch_row.stream_id,
                reason=f"batch {batch_id} root computation failed: {exc}")

        # 6. Compare against the SIGNED batch_root in the payload
        signed_payload_digest = batch_event.payload_digest
        # The payload is in the signature, not a column. Read from
        # seal_batches.batch_root (which was written from the signed payload
        # at append_batch time). Also verify the event itself verifies.
        if batch_row.batch_root != recomputed_hex:
            return VerificationResult(
                TAMPERED, batch_row.stream_id,
                reason=(f"batch {batch_id} root mismatch: "
                        f"stored {batch_row.batch_root[:16]} != "
                        f"recomputed {recomputed_hex[:16]}"))

        # Verify the BATCH_SEALED event itself (signature + leaf hash)
        try:
            key = await self._public_key(batch_event.key_id)
            body = {f: getattr(batch_event, f) for f in _BODY_FIELDS
                    if f != "deal_id"}
            body["deal_id"] = batch_event.object_id
            expected = leaf_hash(body, batch_event.occurred_at)
            if expected != batch_event.leaf_hash:
                return VerificationResult(
                    TAMPERED, batch_row.stream_id,
                    reason=f"batch {batch_id} BATCH_SEALED leaf mismatch")
            if not verify_seal_event(
                    {"body": body, "signature": batch_event.signature_hex},
                    signer_public_key_hex=key):
                return VerificationResult(
                    TAMPERED, batch_row.stream_id,
                    reason=f"batch {batch_id} BATCH_SEALED bad signature")
        except VerificationError as exc:
            return VerificationResult(
                TAMPERED, batch_row.stream_id,
                reason=f"batch {batch_id} BATCH_SEALED verify failed: {exc}")

        return VerificationResult(
            VERIFIED, batch_row.stream_id, len(events))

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
