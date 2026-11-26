# -*- coding: utf-8 -*-
"""Harmos Sovereign ORM Models — Synod transcripts, Chronicle audit trail, Fleet state.
USPTO Patent #63/915,788

Columns anchored to:
  - services/synod_service.py        (SynodTranscriptModel insert)
  - services/chronicle_service.py    (ChronicleAuditEvent insert)
  - api/v1/fleet.py                  (SystemFleetState upsert by state_key)
Timestamps stored as strings (ISO) to match call sites.
"""
from __future__ import annotations

from sqlalchemy import Float, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from harmos.lib.seal.mixin import SealedEntityMixin
from harmos.database import Base


class SynodTranscriptModel(Base, SealedEntityMixin):
    __seal_plane__ = "synod"
    __seal_object_type__ = "SYNOD_TRANSCRIPT"

    def seal_realm_id(self) -> str:
        """No tenant/realm column; the plane is the realm."""
        return "synod"
    """Immutable three-council deliberation transcripts (Harmos, Noorix, Aegis)."""

    __tablename__ = "synod_transcripts"

    transcript_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    proposal_id: Mapped[str] = mapped_column(String(128), index=True)
    timestamp: Mapped[str] = mapped_column(String(40), index=True)
    agent_id: Mapped[str] = mapped_column(String(128), index=True)
    tool_name: Mapped[str] = mapped_column(String(128))
    harmos_vote: Mapped[str] = mapped_column(String(32))
    noorix_vote: Mapped[str] = mapped_column(String(32))
    aegis_vote: Mapped[str] = mapped_column(String(32))
    quorum_verdict: Mapped[str] = mapped_column(String(32))
    quorum_score: Mapped[float] = mapped_column(Float)
    aegis_veto_engaged: Mapped[int] = mapped_column(default=0)
    transcript_json: Mapped[str] = mapped_column(Text)
    pqc_signature: Mapped[str] = mapped_column(Text)
    merkle_leaf_hash: Mapped[str] = mapped_column(String(128))


class ChronicleAuditEvent(Base):
    """Append-only audit events chained to the Chronicle Merkle DAG."""

    __tablename__ = "chronicle_audit_events"

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    channel: Mapped[str] = mapped_column(String(128), index=True)
    event_type: Mapped[str] = mapped_column(String(128), index=True)
    actor: Mapped[str] = mapped_column(String(128))
    timestamp: Mapped[str] = mapped_column(String(40), index=True)
    payload_json: Mapped[str] = mapped_column(Text)
    previous_leaf_hash: Mapped[str] = mapped_column(String(128))
    leaf_hash: Mapped[str] = mapped_column(String(128), index=True)


class SystemFleetState(Base):
    """Persistent key/value fleet DEFCON & containment state."""

    __tablename__ = "system_fleet_state"

    state_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    state_val: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[str] = mapped_column(String(40))
