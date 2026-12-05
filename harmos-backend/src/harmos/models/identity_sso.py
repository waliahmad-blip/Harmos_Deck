# -*- coding: utf-8 -*-
"""Provider-free identity: principals, passkey credentials, PQ capabilities.

A principal is a human, not a phone number. Authentication is a WebAuthn
assertion; admission to a realm is a post-quantum signed capability whose
consumption is a seal leaf, so a second consumption is structurally refused
rather than raced against a TTL.

WebAuthn itself is classical (ES256/Ed25519) until browsers ship PQ
assertions. The PQ part is ours: the capability envelope and the seal.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from sqlalchemy import Boolean, Float, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from harmos.database import Base
from harmos.lib.seal.mixin import SealedEntityMixin
from harmos.models.bazar import utc_now

__all__ = [
    "IdentityPrincipalModel", "IdentityCredentialModel", "IdentityCapabilityModel",
    "CAPABILITY_PURPOSES",
]

#: ADMIT joins a realm, RECOVER restores access, INVITE delegates the right to
#: mint further capabilities inside a realm.
CAPABILITY_PURPOSES = ("ADMIT", "RECOVER", "INVITE")

#: What the evidence behind a record actually is. A classical protocol
#: assertion must never be read as sovereign PQ, so the class is a column.
EVIDENCE_CLASSES = ("PROTOCOL_MANDATED", "SOVEREIGN_PQ")


class IdentityPrincipalModel(Base, SealedEntityMixin):
    """A human. Phone and email are optional attributes, never the identity."""

    __tablename__ = "identity_principals"
    __seal_plane__ = "identity"
    __seal_object_type__ = "identity_principal"

    principal_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    phone_e164: Mapped[Optional[str]] = mapped_column(String(32), unique=True, nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(256), unique=True, nullable=True)
    display_name: Mapped[str] = mapped_column(String(128), default="")
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE", index=True)
    created_at: Mapped[float] = mapped_column(Float, default=utc_now)
    updated_at: Mapped[float] = mapped_column(Float, default=utc_now, onupdate=utc_now)

    def seal_object_id(self) -> str:
        return self.principal_id

    def seal_realm_id(self) -> str:
        # a principal may have neither a phone nor an email by design
        return self.phone_e164 or self.email or self.principal_id

    def seal_state_snapshot(self) -> Dict[str, Any]:
        return super().seal_state_snapshot()


class IdentityCredentialModel(Base, SealedEntityMixin):
    """One passkey. The public key never changes; the counter only rises."""

    __tablename__ = "identity_credentials"
    __seal_plane__ = "identity"
    __seal_object_type__ = "identity_credential"

    credential_id: Mapped[str] = mapped_column(String(256), primary_key=True)
    principal_id: Mapped[str] = mapped_column(String(128), index=True)
    public_key: Mapped[str] = mapped_column(Text)
    sign_count: Mapped[int] = mapped_column(Integer, default=0)
    transports: Mapped[str] = mapped_column(String(128), default="")
    aaguid: Mapped[str] = mapped_column(String(128), default="")
    created_at: Mapped[float] = mapped_column(Float, default=utc_now)
    last_used_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    revoked_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    evidence_class: Mapped[str] = mapped_column(
        String(24), default="PROTOCOL_MANDATED", index=True)

    def seal_object_id(self) -> str:
        return self.credential_id

    def seal_realm_id(self) -> str:
        return self.principal_id

    def seal_state_snapshot(self) -> Dict[str, Any]:
        return super().seal_state_snapshot()


class IdentityCapabilityModel(Base, SealedEntityMixin):
    """A single-use, PQ-signed right to act, bound to one realm.

    ``consumed_at`` is what makes replay impossible in practice, but the leaf
    written at consumption is what makes it impossible in the chain: a second
    consumption has no stream position to occupy.
    """

    __tablename__ = "identity_capabilities"
    __seal_plane__ = "identity"
    __seal_object_type__ = "identity_capability"

    capability_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    realm_id: Mapped[str] = mapped_column(String(128), index=True)
    purpose: Mapped[str] = mapped_column(String(16), index=True)
    nonce: Mapped[str] = mapped_column(String(128), unique=True)
    issued_by: Mapped[str] = mapped_column(String(128), default="")
    envelope_json: Mapped[str] = mapped_column(Text, default="")
    expires_at: Mapped[float] = mapped_column(Float)
    consumed_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True, index=True)
    consumed_by: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    evidence_class: Mapped[str] = mapped_column(
        String(24), default="SOVEREIGN_PQ", index=True)
    created_at: Mapped[float] = mapped_column(Float, default=utc_now)

    __table_args__ = (
        Index("ix_identity_capabilities_realm_consumed", "realm_id", "consumed_at"),
    )

    def seal_object_id(self) -> str:
        return self.capability_id

    def seal_realm_id(self) -> str:
        return self.realm_id

    def seal_state_snapshot(self) -> Dict[str, Any]:
        return super().seal_state_snapshot()
