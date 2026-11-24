# -*- coding: utf-8 -*-
"""
Harmos Anchor Plane Models — epoch anchors + OpenTimestamps calendar proofs
===========================================================================
USPTO Patent Application #63/915,788

ORM mirror of ``migrations/versions/0014_anchors_proofs.py``. The migration
is authoritative: any difference between this module and that DDL is a
defect in this module. Two tables:

    epoch_anchors   — one row per sealed daily epoch submitted for anchoring
    anchor_proofs   — one row per calendar response, exact bytes retained

Lifecycle doctrine:
    An anchor is pending until a Bitcoin block height is confirmed for it.
    Resolution is asynchronous, so ``status`` and ``block_height`` are
    separate columns: a pending (or failed) anchor has no height, and only
    a completed anchor has one. ``block_height`` and ``completed_at`` are
    nullable for that reason. The schema declares no CHECK constraint, so
    the rule "complete implies height" is enforced by the writer, not by
    the table.

Two-calendar doctrine:
    Every calendar that accepts a submission yields exactly one
    ``anchor_proofs`` row, unique on (anchor_id, calendar_url). One row per
    accepting calendar is what makes the two-calendar claim checkable: the
    claim holds for an anchor only if two rows with distinct calendar_url
    values exist for it. ``calendar_urls`` on the anchor records where the
    root was submitted; ``anchor_proofs`` records who answered.

No-default doctrine:
    Migration 0014 declares no server defaults and no Python defaults, and
    neither does this module. A default here would mask a writer that
    forgot a value and would create drift between model and migration.

Foreign key:
    ``anchor_proofs.anchor_id`` references ``epoch_anchors.anchor_id``, a
    unique non-primary column. The relationship therefore declares its
    join explicitly. Enforcement depends on ``PRAGMA foreign_keys=ON``,
    which ``harmos.database`` binds per connection (see the 0014 comment).
"""
from __future__ import annotations

import base64
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from harmos.database import Base


class EpochAnchorModel(Base):
    """One sealed daily epoch's Merkle root, as submitted to OTS calendars.

    One row per ``epoch_day``. The row is pending from submission until a
    Bitcoin block height is confirmed; the writer sets ``status``,
    ``block_height`` and ``completed_at`` together, and is the only party
    that guarantees a completed row carries a height.
    """

    __tablename__ = "epoch_anchors"
    __table_args__ = (
        UniqueConstraint("anchor_id"),
        UniqueConstraint("epoch_day"),
        Index("ix_epoch_anchors_epoch_day", "epoch_day"),
        Index("ix_epoch_anchors_status", "status", "submitted_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True,
                                    autoincrement=True, nullable=False)

    # ── Identity ──────────────────────────────────────────────────────
    anchor_id: Mapped[str] = mapped_column(String(40), nullable=False)
    epoch_day: Mapped[int] = mapped_column(Integer, nullable=False)

    # ── What was anchored ─────────────────────────────────────────────
    merkle_root: Mapped[str] = mapped_column(String(128), nullable=False)
    # Domain-separation convention the root was computed under.
    root_domain: Mapped[str] = mapped_column(String(48), nullable=False)
    receipt_count: Mapped[int] = mapped_column(Integer, nullable=False)
    leaf_set_digest: Mapped[str] = mapped_column(String(128), nullable=False)

    # ── Where it was submitted ────────────────────────────────────────
    # Stored exactly as the writer serialises it; not interpreted here.
    calendar_urls: Mapped[str] = mapped_column(Text, nullable=False)

    # ── Lifecycle ─────────────────────────────────────────────────────
    status: Mapped[str] = mapped_column(String(12), nullable=False)
    # NULL until a Bitcoin height is confirmed. "complete implies height"
    # is a writer rule; the schema does not enforce it.
    block_height: Mapped[Optional[int]] = mapped_column(Integer,
                                                        nullable=True)
    submitted_at: Mapped[float] = mapped_column(Float, nullable=False)
    completed_at: Mapped[Optional[float]] = mapped_column(Float,
                                                          nullable=True)
    created_at: Mapped[float] = mapped_column(Float, nullable=False)

    # ── Calendar responses ────────────────────────────────────────────
    proofs: Mapped[List[AnchorProofModel]] = relationship(
        "AnchorProofModel",
        primaryjoin=(
            "EpochAnchorModel.anchor_id == "
            "foreign(AnchorProofModel.anchor_id)"
        ),
        back_populates="anchor",
        cascade="save-update, merge",
    )

    def to_dict(self) -> Dict[str, Any]:
        """JSON-safe view of the row. None is preserved as None.

        Proofs are not inlined, so serialising an anchor never triggers a
        lazy load of its calendar responses.
        """
        return {
            "id": self.id,
            "anchor_id": self.anchor_id,
            "epoch_day": self.epoch_day,
            "merkle_root": self.merkle_root,
            "root_domain": self.root_domain,
            "receipt_count": self.receipt_count,
            "leaf_set_digest": self.leaf_set_digest,
            "calendar_urls": self.calendar_urls,
            "status": self.status,
            "block_height": self.block_height,
            "submitted_at": self.submitted_at,
            "completed_at": self.completed_at,
            "created_at": self.created_at,
        }


class AnchorProofModel(Base):
    """One OpenTimestamps proof returned by one accepting calendar.

    ``proof_bytes`` are the exact bytes the calendar returned, with their
    SHA-256 and length recorded alongside so a later reader can detect
    truncation or substitution. ``pending_attestations`` is the count
    observed at insert time; ``bitcoin_height`` stays NULL until the proof
    is resolved to a Bitcoin block.
    """

    __tablename__ = "anchor_proofs"
    __table_args__ = (
        UniqueConstraint("proof_id"),
        UniqueConstraint("anchor_id", "calendar_url"),
        Index("ix_anchor_proofs_anchor_id", "anchor_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True,
                                    autoincrement=True, nullable=False)

    # ── Identity ──────────────────────────────────────────────────────
    proof_id: Mapped[str] = mapped_column(String(40), nullable=False)
    # References a unique non-primary column; see the module docstring.
    anchor_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("epoch_anchors.anchor_id"), nullable=False)

    # ── Who answered ──────────────────────────────────────────────────
    calendar_url: Mapped[str] = mapped_column(String(255), nullable=False)

    # ── The proof, exactly as received ────────────────────────────────
    proof_format: Mapped[str] = mapped_column(String(24), nullable=False)
    proof_bytes: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    proof_sha256: Mapped[str] = mapped_column(String(128), nullable=False)
    proof_bytes_len: Mapped[int] = mapped_column(Integer, nullable=False)

    # ── Resolution ────────────────────────────────────────────────────
    pending_attestations: Mapped[int] = mapped_column(Integer,
                                                      nullable=False)
    bitcoin_height: Mapped[Optional[int]] = mapped_column(Integer,
                                                          nullable=True)

    # ── Timestamps ────────────────────────────────────────────────────
    received_at: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[float] = mapped_column(Float, nullable=False)

    anchor: Mapped[EpochAnchorModel] = relationship(
        "EpochAnchorModel",
        primaryjoin=(
            "EpochAnchorModel.anchor_id == "
            "foreign(AnchorProofModel.anchor_id)"
        ),
        back_populates="proofs",
    )

    def to_dict(self) -> Dict[str, Any]:
        """JSON-safe view of the row. ``proof_bytes`` is standard base64.

        None is preserved as None.
        """
        return {
            "id": self.id,
            "proof_id": self.proof_id,
            "anchor_id": self.anchor_id,
            "calendar_url": self.calendar_url,
            "proof_format": self.proof_format,
            "proof_bytes": (
                base64.b64encode(self.proof_bytes).decode("ascii")
                if self.proof_bytes is not None
                else None
            ),
            "proof_sha256": self.proof_sha256,
            "proof_bytes_len": self.proof_bytes_len,
            "pending_attestations": self.pending_attestations,
            "bitcoin_height": self.bitcoin_height,
            "received_at": self.received_at,
            "created_at": self.created_at,
        }