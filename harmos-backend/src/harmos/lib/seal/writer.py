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
            return await ChainWriter._resolve_signer(self.session, realm_id)
        except (BazarEventSealError, RevocationStoreError, RevocationError) as exc:
            raise SignerUnavailableError(str(exc)) from exc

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
