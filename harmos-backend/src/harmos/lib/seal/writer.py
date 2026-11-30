# -*- coding: utf-8 -*-
"""SealWriter — the only way a sealed row changes.

Order is fixed and every step can refuse: resolve the plane's delegated
key (fail closed), read the stream head, build and canonicalize, sign,
append, advance the head, register the target for the guard.

The writer never commits. The caller owns the transaction, so the domain
row and its leaf land together or not at all.
"""
from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass
from typing import Any, Mapping, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.lib.seal.canonical import NONE_MARKER
from harmos.lib.seal.envelope import (
    ACTOR_TYPES,
    GENESIS_PREV,
    PLANES,
    build_envelope,
    leaf_hash,
)
from harmos.lib.seal.exceptions import (
    SealPayloadError,
    SignerUnavailableError,
)
from harmos.lib.seal.guard import TARGETS_KEY
from harmos.lib.seal.mixin import SealedEntityMixin
from harmos.lib.seal.models import SealEventModel, SealStreamModel
from harmos.lib import seal_microservice_client as _ms

__all__ = ["ActorContext", "CausalRef", "SealWriter"]

_HEX128 = 128


def _now_iso() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


def _now_ts() -> float:
    """Epoch seconds — the signed clock. ISO strings are for row columns
    only; normalize_timestamp takes epoch."""
    import time
    return time.time()


@dataclass(frozen=True, slots=True)
class ActorContext:
    actor_type: str
    actor_id: str
    actor_assertion_digest: str

    def __post_init__(self) -> None:
        if self.actor_type not in ACTOR_TYPES:
            raise SealPayloadError(f"unknown actor_type {self.actor_type!r}")
        if not self.actor_id:
            raise SealPayloadError("actor_id is empty")
        d = self.actor_assertion_digest
        if not isinstance(d, str) or len(d) != _HEX128:
            raise SealPayloadError("actor_assertion_digest must be 128 hex")
        int(d, 16)


@dataclass(frozen=True, slots=True)
class CausalRef:
    stream_id: str
    event_sequence: int
    leaf_hash: str


class SealWriter:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _resolve_signer(self, realm_id: str):
        from harmos.services.bazar_deals import ChainWriter
        from harmos.lib.bazar_event_seal import BazarEventSealError
        from harmos.lib.revocation import RevocationError
        from harmos.lib.revocation_store import RevocationStoreError
        try:
            row, signer = await ChainWriter._resolve_signer(self.session, realm_id)
        except (BazarEventSealError, RevocationStoreError, RevocationError) as exc:
            raise SignerUnavailableError(str(exc)) from exc

        # The registry row is the trust anchor; the signer is the capability.
        # When the flag is on, the capability is the Rust microservice. Both
        # expose the same interface, so nothing downstream changes.
        if _ms.enabled():
            from harmos.lib.seal.microservice_signer import (
                MicroserviceSigner, MicroserviceSignerError,
            )
            try:
                signer = MicroserviceSigner()
            except MicroserviceSignerError as exc:
                raise SignerUnavailableError(str(exc)) from exc
        return row, signer

    async def _check_refs(self, refs: Sequence[CausalRef]) -> None:
        for ref in refs:
            row = (await self.session.execute(
                select(SealEventModel)
                .where(SealEventModel.stream_id == ref.stream_id,
                       SealEventModel.event_sequence == ref.event_sequence)
            )).scalars().first()
            if row is None:
                raise SealPayloadError(
                    f"causal ref {ref.stream_id}:{ref.event_sequence} unknown")
            if row.leaf_hash != ref.leaf_hash:
                raise SealPayloadError(
                    f"causal ref {ref.stream_id}:{ref.event_sequence} leaf "
                    f"mismatch")

    async def append(
        self,
        entity: SealedEntityMixin,
        *,
        event_type: str,
        actor: ActorContext,
        payload: Mapping[str, Any],
        old_state: Mapping[str, Any] | None = None,
        occurred_at: float | None = None,
        causal_refs: Sequence[CausalRef] = (),
        genesis_mode: str = "NATIVE",
    ) -> SealEventModel:
        if not isinstance(entity, SealedEntityMixin):
            raise SealPayloadError(
                f"{type(entity).__name__} does not inherit SealedEntityMixin")
        if entity.__seal_plane__ not in PLANES:
            raise SealPayloadError(f"plane {entity.__seal_plane__!r} unknown")
        if genesis_mode not in ("NATIVE", "LEGACY_SNAPSHOT"):
            raise SealPayloadError(f"unknown genesis_mode {genesis_mode!r}")

        object_id = str(entity.seal_object_id())
        object_type = entity.__seal_object_type__
        realm_id = str(entity.seal_realm_id())
        if not object_id:
            raise SealPayloadError("seal_object_id() returned empty")

        # register BEFORE the flush: the entity may be dirty, and the guard
        # fires on flush.
        self.session.info.setdefault(TARGETS_KEY, set()).add(
            (object_type, object_id))
        await self.session.flush()  # the entity needs its primary key

        await self._check_refs(causal_refs)
        signer_row, signer = await self._resolve_signer(realm_id)

        stream = (await self.session.execute(
            select(SealStreamModel).where(
                SealStreamModel.plane == entity.__seal_plane__,
                SealStreamModel.object_type == object_type,
                SealStreamModel.object_id == object_id)
        )).scalars().first()

        stamp = _now_iso()
        if stream is None:
            if genesis_mode == "LEGACY_SNAPSHOT" and event_type != "LEGACY_SNAPSHOT":
                raise SealPayloadError(
                    "LEGACY_SNAPSHOT genesis requires event_type='LEGACY_SNAPSHOT'")
            stream = SealStreamModel(
                stream_id=uuid.uuid4().hex.upper(), plane=entity.__seal_plane__,
                object_type=object_type, object_id=object_id,
                realm_id=realm_id, genesis_mode=genesis_mode,
                chain_head=GENESIS_PREV, chain_length=0,
                created_at=stamp, updated_at=stamp)
            self.session.add(stream)
            sequence, prev, length = 0, GENESIS_PREV, 1
        else:
            if event_type == "LEGACY_SNAPSHOT":
                raise SealPayloadError(
                    "LEGACY_SNAPSHOT is only valid at event_sequence 0")
            sequence = stream.chain_length
            prev = stream.chain_head if sequence else GENESIS_PREV
            length = sequence + 1

        body = build_envelope(
            plane=entity.__seal_plane__, object_type=object_type,
            object_id=object_id, realm_id=realm_id,
            event_sequence=sequence, chain_length=length,
            event_type=event_type, actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            actor_assertion_digest=actor.actor_assertion_digest,
            occurred_at=occurred_at if occurred_at is not None else _now_ts(),
            payload=payload, prev_leaf_hash=prev,
            old_state=old_state, new_state=entity.seal_state_snapshot(),
            key_id=signer_row.key_id, key_class=signer_row.key_class,
            causal_refs=[asdict(r) for r in causal_refs])

        from harmos.lib.seal.envelope import sign_seal_event
        signature_hex = sign_seal_event(signer, body)
        leaf = leaf_hash(body, body["occurred_at"])

        event = SealEventModel(
            event_id=uuid.uuid4().hex.upper(),
            stream_id=stream.stream_id,
            envelope_version=body["envelope_version"],
            algorithm_id=body["algorithm_id"],
            digest_algorithm=body["digest_algorithm"],
            key_class=body["key_class"], key_id=body["key_id"],
            plane=body["plane"], object_type=body["object_type"],
            object_id=body["deal_id"], realm_id=body["realm_id"],
            event_sequence=sequence, chain_length=length,
            event_type=event_type,
            actor_type=body["actor_type"], actor_id=body["actor_id"],
            actor_assertion_digest=body["actor_assertion_digest"],
            occurred_at=body["occurred_at"], recorded_at=body["recorded_at"],
            payload_digest=body["payload_digest"],
            state_schema_version=body["state_schema_version"],
            old_state_hash=body["old_state_hash"],
            new_state_hash=body["new_state_hash"],
            causal_refs_json=__import__("json").dumps(
                [asdict(r) for r in causal_refs], sort_keys=True,
                separators=(",", ":")),
            prev_leaf_hash=prev, leaf_hash=leaf,
            signature_hex=signature_hex)
        self.session.add(event)

        stream.chain_head = leaf
        stream.chain_length = length
        stream.updated_at = stamp

        self.session.info.setdefault(TARGETS_KEY, set()).add(
            (object_type, object_id))
        return event

    async def append_batch(
        self,
        *,
        items: Sequence[dict],
        batch_id: str,
        epoch_day: int,
        actor: ActorContext,
    ) -> dict:
        """Append a batch of events, then seal the batch root.

        items: each is {entity, event_type, payload, old_state?, occurred_at?, causal_refs?}
        batch_id: caller-assigned identity
        epoch_day: integer day number

        Returns {batch_root, event_count, batch_event_id, events}.

        The batch root binds batch_id (length-prefixed), epoch_day
        (8-byte big-endian), and the MerkleTree root over the individual
        leaf hashes. It goes into the signed payload of a BATCH_SEALED
        event on a dedicated per-(plane, object_type, epoch_day) stream.
        """
        import hashlib as _hashlib
        from harmos.lib.merkle import MerkleTree, _batch_root as _compute_batch_root
        from harmos.lib.seal.models import SealBatchModel
        from harmos.lib.seal.envelope import sign_seal_event

        if not items:
            raise SealPayloadError("append_batch requires at least one item")

        first_entity = items[0].get("entity")
        if first_entity is None:
            raise SealPayloadError("each item needs an 'entity'")
        if not isinstance(first_entity, SealedEntityMixin):
            raise SealPayloadError("entity must inherit SealedEntityMixin")
        plane = first_entity.__seal_plane__
        object_type = first_entity.__seal_object_type__
        for item in items:
            e = item.get("entity")
            if e is None or e.__seal_plane__ != plane or e.__seal_object_type__ != object_type:
                raise SealPayloadError(
                    "all items in a batch must share plane and object_type")

        leaves = []
        events = []
        for item in items:
            ev = await self.append(
                item["entity"],
                event_type=item["event_type"],
                actor=actor,
                payload=item.get("payload", {}),
                old_state=item.get("old_state"),
                occurred_at=item.get("occurred_at"),
                causal_refs=item.get("causal_refs", ()),
            )
            ev.batch_id = batch_id
            leaves.append(bytes.fromhex(ev.leaf_hash))
            events.append(ev)
        await self.session.flush()

        # Build MerkleTree — handle bytes or hex leaves; normalize root to bytes
        try:
            tree = MerkleTree(leaves)
        except (TypeError, ValueError):
            tree = MerkleTree([l.hex() for l in leaves])
        tree_root = tree.root
        if isinstance(tree_root, str):
            tree_root = bytes.fromhex(tree_root)

        batch_root_bytes = _compute_batch_root(batch_id, epoch_day, tree_root)
        batch_root_hex = batch_root_bytes.hex()

        # Batch stream (deterministic id per plane+type+day)
        batch_stream_id = _hashlib.sha512(
            f"batch|{plane}|{object_type}|{epoch_day}".encode()
        ).hexdigest()[:32].upper()

        batch_stream = (await self.session.execute(
            select(SealStreamModel).where(
                SealStreamModel.stream_id == batch_stream_id)
        )).scalars().first()

        stamp = _now_iso()
        if batch_stream is None:
            batch_stream = SealStreamModel(
                stream_id=batch_stream_id, plane=plane,
                object_type=f"{object_type}:BATCH", object_id=str(epoch_day),
                realm_id="", genesis_mode="NATIVE",
                chain_head=GENESIS_PREV, chain_length=0,
                created_at=stamp, updated_at=stamp)
            self.session.add(batch_stream)
            await self.session.flush()

        realm_id = str(first_entity.seal_realm_id())
        signer_row, signer = await self._resolve_signer(realm_id)

        sequence = batch_stream.chain_length
        prev = batch_stream.chain_head if sequence else GENESIS_PREV
        length = sequence + 1

        batch_payload = {
            "batch_id": batch_id,
            "batch_root": batch_root_hex,
            "epoch_day": epoch_day,
            "event_count": len(events),
        }

        body = build_envelope(
            plane=plane, object_type=f"{object_type}:BATCH",
            object_id=str(epoch_day), realm_id=realm_id,
            event_sequence=sequence, chain_length=length,
            event_type="BATCH_SEALED", actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            actor_assertion_digest=actor.actor_assertion_digest,
            occurred_at=_now_ts(), payload=batch_payload,
            prev_leaf_hash=prev, old_state=None, new_state=None,
            key_id=signer_row.key_id, key_class=signer_row.key_class,
        )
        signature_hex = sign_seal_event(signer, body)
        leaf = leaf_hash(body, body["occurred_at"])

        batch_event = SealEventModel(
            event_id=uuid.uuid4().hex.upper(),
            stream_id=batch_stream.stream_id,
            envelope_version=body["envelope_version"],
            algorithm_id=body["algorithm_id"],
            digest_algorithm=body["digest_algorithm"],
            key_class=body["key_class"], key_id=body["key_id"],
            plane=body["plane"], object_type=body["object_type"],
            object_id=body["deal_id"], realm_id=body["realm_id"],
            event_sequence=sequence, chain_length=length,
            event_type="BATCH_SEALED",
            actor_type=body["actor_type"], actor_id=body["actor_id"],
            actor_assertion_digest=body["actor_assertion_digest"],
            occurred_at=body["occurred_at"], recorded_at=body["recorded_at"],
            payload_digest=body["payload_digest"],
            state_schema_version=body["state_schema_version"],
            old_state_hash=body["old_state_hash"],
            new_state_hash=body["new_state_hash"],
            causal_refs_json="[]",
            prev_leaf_hash=prev, leaf_hash=leaf,
            signature_hex=signature_hex, batch_id=batch_id,
        )
        self.session.add(batch_event)
        batch_stream.chain_head = leaf
        batch_stream.chain_length = length
        batch_stream.updated_at = stamp

        self.session.add(SealBatchModel(
            batch_id=batch_id, plane=plane, object_type=object_type,
            epoch_day=epoch_day, batch_root=batch_root_hex,
            event_count=len(events), stream_id=batch_stream.stream_id,
            sealed_at=stamp,
        ))
        await self.session.flush()

        return {
            "batch_root": batch_root_hex,
            "event_count": len(events),
            "batch_event_id": batch_event.event_id,
            "events": events,
        }
