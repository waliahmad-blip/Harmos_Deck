# -*- coding: utf-8 -*-
"""Conduit membership table: identity-only registration, born wide.

The public key is stored as Text. Its SHA-512 digest is stored as String(128)
with a unique index, because a btree index on the full 2592-byte key would exceed
the database's index size limit. Unique on (key_class, node_id). Monotonic
certificate sequence.
"""
from __future__ import annotations

from sqlalchemy import Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from harmos.database import Base


class ConduitMembershipModel(Base):
    __tablename__ = "conduit_membership"
    __table_args__ = (
        UniqueConstraint("key_class", "node_id", name="uq_conduit_membership_class_node"),
        Index("ix_conduit_membership_digest", "public_key_digest", unique=True),
    )

    node_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    public_key_hex: Mapped[str] = mapped_column(Text, nullable=False)
    public_key_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    key_class: Mapped[str] = mapped_column(String(8), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    certificate_body_json: Mapped[str] = mapped_column(Text, nullable=False)
    certificate_signature_hex: Mapped[str] = mapped_column(String(9254), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE")
