# -*- coding: utf-8 -*-
"""The seal ledger: streams, leaves, cutovers.

Nothing here knows about any domain table. A stream is addressed by
(plane, object_type, object_id); the leaf chain hangs off it. Adding a
sealed service therefore needs no change to its own schema.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from sqlalchemy import Boolean, CheckConstraint, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from harmos.database import Base

__all__ = ["SealStreamModel", "SealEventModel", "PlaneCutoverModel"]

_SIG_LEN = 9254  # ML-DSA-87 signature is 4627 bytes -> 9254 hex chars
_HEX_LEN = 128


class SealStreamModel(Base):
    """One chain per sealed object. Holds the head, never the history."""

    __tablename__ = "seal_streams"

    stream_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    plane: Mapped[str] = mapped_column(String(32), index=True)
    object_type: Mapped[str] = mapped_column(String(48), index=True)
    object_id: Mapped[str] = mapped_column(String(128))
    realm_id: Mapped[str] = mapped_column(String(128), default="")
    genesis_mode: Mapped[str] = mapped_column(String(16), default="NATIVE")
    chain_head: Mapped[str] = mapped_column(String(_HEX_LEN))
    chain_length: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40))

    __table_args__ = (
        UniqueConstraint("plane", "object_type", "object_id",
                         name="uq_seal_streams_target"),
        CheckConstraint("genesis_mode IN ('NATIVE','LEGACY_SNAPSHOT')",
                        name="ck_seal_streams_genesis_mode"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "stream_id": self.stream_id, "plane": self.plane,
            "object_type": self.object_type, "object_id": self.object_id,
            "genesis_mode": self.genesis_mode,
            "chain_head": self.chain_head,
            "chain_length": self.chain_length,
        }


class SealEventModel(Base):
    """One sealed leaf. Append-only; never updated after insert."""

    __tablename__ = "seal_events"

    global_seq: Mapped[int] = mapped_column(Integer, primary_key=True,
                                            autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(64), unique=True)
    stream_id: Mapped[str] = mapped_column(String(64), index=True)

    envelope_version: Mapped[str] = mapped_column(String(48))
    algorithm_id: Mapped[str] = mapped_column(String(16))
    digest_algorithm: Mapped[str] = mapped_column(String(16))
    key_class: Mapped[str] = mapped_column(String(32))
    key_id: Mapped[str] = mapped_column(String(128))
    plane: Mapped[str] = mapped_column(String(32))
    object_type: Mapped[str] = mapped_column(String(48))
    object_id: Mapped[str] = mapped_column(String(128))
    realm_id: Mapped[str] = mapped_column(String(128), default="")

    event_sequence: Mapped[int] = mapped_column(Integer)
    chain_length: Mapped[int] = mapped_column(Integer)
    event_type: Mapped[str] = mapped_column(String(64), index=True)

    actor_type: Mapped[str] = mapped_column(String(24))
    actor_id: Mapped[str] = mapped_column(String(128))
    actor_assertion_digest: Mapped[str] = mapped_column(String(_HEX_LEN))

    occurred_at: Mapped[str] = mapped_column(String(40))
    recorded_at: Mapped[str] = mapped_column(String(40))
    payload_digest: Mapped[str] = mapped_column(String(_HEX_LEN))
    state_schema_version: Mapped[int] = mapped_column(Integer)

    old_state_hash: Mapped[str] = mapped_column(String(_HEX_LEN))
    new_state_hash: Mapped[str] = mapped_column(String(_HEX_LEN))
    causal_refs_json: Mapped[str] = mapped_column(Text, default="[]")

    prev_leaf_hash: Mapped[str] = mapped_column(String(_HEX_LEN))
    leaf_hash: Mapped[str] = mapped_column(String(_HEX_LEN), unique=True)
    signature_hex: Mapped[str] = mapped_column(String(_SIG_LEN))
    batch_id: Mapped[str | None] = mapped_column(String(128), nullable=True)

    __table_args__ = (
        UniqueConstraint("stream_id", "event_sequence",
                         name="uq_seal_events_stream_seq"),
        Index("ix_seal_events_plane_type", "plane", "object_type",
              "recorded_at"),
        Index("ix_seal_events_key_recorded", "key_id", "recorded_at"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id, "stream_id": self.stream_id,
            "event_sequence": self.event_sequence,
            "event_type": self.event_type,
            "plane": self.plane, "object_type": self.object_type,
            "object_id": self.object_id,
            "actor_type": self.actor_type, "actor_id": self.actor_id,
            "prev_leaf_hash": self.prev_leaf_hash,
            "leaf_hash": self.leaf_hash, "recorded_at": self.recorded_at,
        }


class PlaneCutoverModel(Base):
    """The signed line between LEGACY_UNSEALED and sealed for a plane."""

    __tablename__ = "plane_cutovers"

    plane: Mapped[str] = mapped_column(String(32), primary_key=True)
    cutover_at: Mapped[str] = mapped_column(String(40))
    legacy_bounds_json: Mapped[str] = mapped_column(Text, default="{}")
    seal_event_id: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True)
    sealed_enabled: Mapped[bool] = mapped_column(Boolean, default=False)


class SealBatchModel(Base):
    """S7: one row per batch. The BATCH_SEALED event on the batch stream
    carries batch_root in its signed payload; this table is the index.

    The stream_id here is the *batch stream* — one per (plane, object_type,
    epoch_day) — not the individual event streams. Individual events carry
    batch_id for lookup; this row carries the aggregated root for verify.
    """

    __tablename__ = "seal_batches"

    batch_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    plane: Mapped[str] = mapped_column(String(32), nullable=False)
    object_type: Mapped[str] = mapped_column(String(48), nullable=False)
    epoch_day: Mapped[int] = mapped_column(Integer, nullable=False)
    batch_root: Mapped[str] = mapped_column(String(128), nullable=False)
    event_count: Mapped[int] = mapped_column(Integer, nullable=False)
    stream_id: Mapped[str] = mapped_column(String(64), nullable=False)
    sealed_at: Mapped[str] = mapped_column(String(40), nullable=False)

    __table_args__ = (
        UniqueConstraint("plane", "object_type", "epoch_day", "batch_id",
                         name="uq_seal_batches_identity"),
    )
