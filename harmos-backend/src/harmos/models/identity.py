# -*- coding: utf-8 -*-
"""Harmos Identity ORM Models — Phase 4 Track A (Security & Data Core).

Persistent backing store for the Sovereign Identity & Authentication Engine.
Before Phase 4, every identity artifact (tenant accounts, active sessions,
API keys, security audit events, brute-force counters) lived in process RAM
and evaporated on every gateway restart. These models move that state into
the primary database so identity survives restarts, deploys and horizontal
scaling.

Tables
------
identity_users            tenant accounts (credentials, RBAC, MFA, elevation)
identity_sessions         active/revoked login sessions (JWT jti binding)
identity_api_keys         programmatic access keys (hashed at rest)
identity_audit_events     tamper-evident hash-chained security audit mirror
identity_login_attempts   brute-force telemetry (success/failure timeline)

Design notes
------------
* All timestamps are epoch-seconds floats, matching the in-memory dataclasses
  in ``api/v1/auth.py`` exactly, so hydration is a lossless round-trip.
* JSON columns keep list/dict payloads (scopes, backup-code hashes, IP
  allowlists) portable across SQLite and PostgreSQL.
* Secrets are never stored in plaintext: passwords are bcrypt/argon2 hashes,
  API keys and reset tokens are SHA-256 digests, TOTP secrets are base32
  (required plaintext-equivalent for RFC 6238 verification).

USPTO Patent #63/915,788
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, Boolean, Float, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from harmos.database import Base
from harmos.lib.seal.mixin import SealedEntityMixin


def utc_now() -> float:
    """Epoch-seconds timestamp used across the identity plane."""
    return time.time()


# ==============================================================================
# SECTION 1: TENANT USER ACCOUNTS
# ==============================================================================

class IdentityUserModel(Base, SealedEntityMixin):
    """Persistent sovereign tenant account.

    Mirrors the ``TenantAccount`` dataclass field-for-field and extends it
    with durable brute-force state (``failed_login_attempts`` /
    ``locked_until``) so lockouts survive a gateway restart, plus last-login
    telemetry for the operator console.
    """

    __tablename__ = "identity_users"

    __seal_plane__ = "identity"
    __seal_object_type__ = "identity_user"

    # ── Primary identity ────────────────────────────────────────────────
    tenant_id: Mapped[str] = mapped_column(String(256), primary_key=True)
    email: Mapped[str] = mapped_column(String(256), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(Text)

    # ── RBAC / plan assignment ──────────────────────────────────────────
    role: Mapped[str] = mapped_column(String(128), default="Operator Tier")
    plan: Mapped[str] = mapped_column(String(32), default="free", index=True)
    clearance: Mapped[str] = mapped_column(String(128), default="CONFIDENTIAL")

    # ── Account lifecycle flags ─────────────────────────────────────────
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=True)

    # ── MFA (RFC 6238 TOTP) ─────────────────────────────────────────────
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    mfa_secret: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    # SHA-256 hashes of the single-use recovery codes, never the codes.
    backup_codes: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    # ── Password reset flow (SHA-256 digest + expiry) ───────────────────
    password_reset_token: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    password_reset_expires: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # ── Step-up clearance elevation window ──────────────────────────────
    elevated_until: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    elevated_clearance: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    # ── Durable brute-force / lockout state ─────────────────────────────
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # ── Telemetry ───────────────────────────────────────────────────────
    last_login_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    last_login_ip: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    created_at: Mapped[float] = mapped_column(Float, default=utc_now)
    updated_at: Mapped[float] = mapped_column(Float, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        Index("ix_identity_users_active_plan", "is_active", "plan"),
    )

    # ── Derived helpers ─────────────────────────────────────────────────

    @property
    def is_locked(self) -> bool:
        """True while a brute-force lockout window is still open."""
        return bool(self.locked_until and self.locked_until > utc_now())

    @property
    def is_elevated(self) -> bool:
        """True while a step-up clearance elevation window is still open."""
        return bool(self.elevated_until and self.elevated_until > utc_now())

    @property
    def effective_clearance(self) -> str:
        """Clearance in force right now (elevated clearance wins)."""
        if self.is_elevated and self.elevated_clearance:
            return self.elevated_clearance
        return self.clearance

    def mfa_backup_code_count(self) -> int:
        """Remaining single-use recovery codes."""
        return len(self.backup_codes or [])

    def to_dict(self, include_secret_material: bool = False) -> Dict[str, Any]:
        """JSON-safe projection. Secret material is opt-in and only used by
        internal services — never by API response serializers."""
        data: Dict[str, Any] = {
            "tenant_id": self.tenant_id,
            "email": self.email,
            "role": self.role,
            "plan": self.plan,
            "clearance": self.clearance,
            "is_active": self.is_active,
            "is_verified": self.is_verified,
            "mfa_enabled": self.mfa_enabled,
            "is_locked": self.is_locked,
            "is_elevated": self.is_elevated,
            "failed_login_attempts": self.failed_login_attempts,
            "last_login_at": self.last_login_at,
            "last_login_ip": self.last_login_ip,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
        if include_secret_material:
            data.update(
                password_hash=self.password_hash,
                mfa_secret=self.mfa_secret,
                backup_codes=list(self.backup_codes or []),
                password_reset_token=self.password_reset_token,
                password_reset_expires=self.password_reset_expires,
                elevated_until=self.elevated_until,
                elevated_clearance=self.elevated_clearance,
                locked_until=self.locked_until,
            )
        return data

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (
            f"<IdentityUser {self.email} role={self.role!r} plan={self.plan!r} "
            f"active={self.is_active} mfa={self.mfa_enabled}>"
        )


# ==============================================================================
# SECTION 2: ACTIVE SESSIONS
# ==============================================================================

class IdentitySessionModel(Base, SealedEntityMixin):
    """Persistent login session bound to a JWT ``jti``.

    Session rows let the gateway answer "where is this account logged in?"
    after a restart, and let logout-all / password-change flows revoke
    sessions durably instead of only in the current process.
    """

    __tablename__ = "identity_sessions"

    __seal_plane__ = "identity"
    __seal_object_type__ = "identity_session"

    session_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(256), index=True)
    jti: Mapped[str] = mapped_column(String(128), index=True)
    client_ip: Mapped[str] = mapped_column(String(128), default="unknown")
    user_agent: Mapped[str] = mapped_column(String(512), default="unknown")
    created_at: Mapped[float] = mapped_column(Float, default=utc_now)
    last_active_at: Mapped[float] = mapped_column(Float, default=utc_now)
    expires_at: Mapped[float] = mapped_column(Float)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    __table_args__ = (
        Index("ix_identity_sessions_tenant_active", "tenant_id", "is_revoked"),
    )

    @property
    def is_expired(self) -> bool:
        return self.expires_at <= utc_now()

    @property
    def is_valid(self) -> bool:
        """A session is usable only when neither revoked nor expired."""
        return not self.is_revoked and not self.is_expired

    def touch(self) -> None:
        """Slide the last-active marker forward (throttled by the caller)."""
        self.last_active_at = utc_now()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "tenant_id": self.tenant_id,
            "jti": self.jti,
            "client_ip": self.client_ip,
            "user_agent": self.user_agent,
            "created_at": self.created_at,
            "last_active_at": self.last_active_at,
            "expires_at": self.expires_at,
            "is_revoked": self.is_revoked,
            "is_expired": self.is_expired,
        }

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (
            f"<IdentitySession {self.session_id} tenant={self.tenant_id!r} "
            f"revoked={self.is_revoked}>"
        )


# ==============================================================================
# SECTION 3: API KEYS
# ==============================================================================

class IdentityApiKeyModel(Base, SealedEntityMixin):
    """Persistent API key record. Only the SHA-256 digest of the raw key is
    stored; the raw key is shown exactly once at issuance and never again.

    Lookup path: ``APIKeyManager.hash_key(raw)`` → primary-key hit on
    ``key_hash`` → active/expiry checks → optional IP allowlist check.
    """

    __tablename__ = "identity_api_keys"

    __seal_plane__ = "identity"
    __seal_object_type__ = "identity_api_key"

    key_hash: Mapped[str] = mapped_column(String(128), primary_key=True)
    key_id: Mapped[str] = mapped_column(String(128), index=True)
    tenant_id: Mapped[str] = mapped_column(String(256), index=True)
    label: Mapped[str] = mapped_column(String(128), default="")
    fingerprint: Mapped[str] = mapped_column(String(128), default="")
    scopes: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    is_test: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    allowed_ips: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[float] = mapped_column(Float, default=utc_now)
    expires_at: Mapped[float] = mapped_column(Float)
    last_used_at: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    __table_args__ = (
        Index("ix_identity_api_keys_tenant_active", "tenant_id", "is_active"),
    )

    @property
    def is_expired(self) -> bool:
        return self.expires_at <= utc_now()

    @property
    def is_usable(self) -> bool:
        return self.is_active and not self.is_expired

    def allows_ip(self, client_ip: Optional[str]) -> bool:
        """CIDR/plain-IP allowlist check. Empty allowlist ⇒ any IP allowed."""
        if not self.allowed_ips:
            return True
        if not client_ip:
            return False
        import ipaddress

        try:
            addr = ipaddress.ip_address(client_ip)
        except ValueError:
            return False
        for rule in self.allowed_ips:
            try:
                if "/" in rule:
                    if addr in ipaddress.ip_network(rule, strict=False):
                        return True
                elif addr == ipaddress.ip_address(rule):
                    return True
            except ValueError:
                continue
        return False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "key_id": self.key_id,
            "tenant_id": self.tenant_id,
            "label": self.label,
            "fingerprint": self.fingerprint,
            "scopes": list(self.scopes or []),
            "is_test": self.is_test,
            "allowed_ips": list(self.allowed_ips or []),
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "last_used_at": self.last_used_at,
            "is_active": self.is_active,
            "is_expired": self.is_expired,
        }

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (
            f"<IdentityApiKey {self.key_id} tenant={self.tenant_id!r} "
            f"fp={self.fingerprint!r} active={self.is_active}>"
        )


# ==============================================================================
# SECTION 4: SECURITY AUDIT EVENTS (TAMPER-EVIDENT MIRROR)
# ==============================================================================

class IdentityAuditEventModel(Base, SealedEntityMixin):
    """Durable mirror of the in-memory security audit chain.

    The runtime audit logger keeps a hot in-memory hash chain for speed;
    every event is also written here so the chain can be reconstructed and
    re-verified after a restart. ``prev_hash``/``entry_hash`` preserve the
    chain links exactly as computed by the runtime logger.
    """

    __tablename__ = "identity_audit_events"
    __seal_plane__ = "identity"
    __seal_object_type__ = "identity_audit_event"

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(128), index=True)
    tenant_id: Mapped[str] = mapped_column(String(256), index=True)
    principal_id: Mapped[str] = mapped_column(String(256), default="")
    client_ip: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="SUCCESS", index=True)
    details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    prev_hash: Mapped[str] = mapped_column(String(128), default="")
    entry_hash: Mapped[str] = mapped_column(String(128), default="", index=True)
    created_at: Mapped[float] = mapped_column(Float, default=utc_now, index=True)

    __table_args__ = (
        Index("ix_identity_audit_tenant_time", "tenant_id", "created_at"),
    )

    def seal_object_id(self) -> str:
        return self.event_id

    def seal_realm_id(self) -> str:
        return self.tenant_id

    def seal_state_snapshot(self) -> Dict[str, Any]:
        return super().seal_state_snapshot()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "tenant_id": self.tenant_id,
            "principal_id": self.principal_id,
            "client_ip": self.client_ip,
            "status": self.status,
            "details": dict(self.details or {}),
            "prev_hash": self.prev_hash,
            "entry_hash": self.entry_hash,
            "created_at": self.created_at,
        }

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (
            f"<IdentityAuditEvent {self.event_id} type={self.event_type!r} "
            f"tenant={self.tenant_id!r} status={self.status!r}>"
        )


# ==============================================================================
# SECTION 5: LOGIN ATTEMPT TELEMETRY
# ==============================================================================

class IdentityLoginAttemptModel(Base, SealedEntityMixin):
    """Append-only timeline of authentication attempts.

    Feeds brute-force detection with durable evidence: a distributed
    credential-stuffing run is visible across restarts, and the lockout
    counters on ``identity_users`` can be rebuilt from this table.
    """

    __tablename__ = "identity_login_attempts"
    __seal_plane__ = "identity"
    __seal_object_type__ = "identity_login_attempt"

    attempt_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(256), index=True)
    client_ip: Mapped[str] = mapped_column(String(128), default="unknown", index=True)
    success: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    reason: Mapped[str] = mapped_column(String(128), default="")
    created_at: Mapped[float] = mapped_column(Float, default=utc_now, index=True)

    __table_args__ = (
        Index("ix_identity_login_attempts_email_time", "email", "created_at"),
        Index("ix_identity_login_attempts_ip_time", "client_ip", "created_at"),
    )

    def seal_object_id(self) -> str:
        return str(self.attempt_id)

    def seal_realm_id(self) -> str:
        return self.email

    def seal_state_snapshot(self) -> Dict[str, Any]:
        return super().seal_state_snapshot()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "attempt_id": self.attempt_id,
            "email": self.email,
            "client_ip": self.client_ip,
            "success": self.success,
            "reason": self.reason,
            "created_at": self.created_at,
        }

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (
            f"<IdentityLoginAttempt #{self.attempt_id} {self.email!r} "
            f"success={self.success}>"
        )


# ==============================================================================
# SECTION 5b: AUTH ASSERTIONS
# ==============================================================================

class IdentityAuthAssertionModel(Base, SealedEntityMixin):
    """A recorded statement that an actor authenticated a request.

    The digest is what binds a seal event's actor to real authentication
    instead of a service-principal default (§7a).
    """

    __tablename__ = "identity_auth_assertions"
    __seal_plane__ = "identity"
    __seal_object_type__ = "identity_auth_assertion"

    assertion_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(256), index=True)
    assertion_digest: Mapped[str] = mapped_column(String(128), index=True)
    source: Mapped[str] = mapped_column(String(128), default="")
    issued_at: Mapped[float] = mapped_column(Float, default=utc_now)
    expires_at: Mapped[float] = mapped_column(Float, default=0.0)
    consumed: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    def seal_object_id(self) -> str:
        return self.assertion_id

    def seal_realm_id(self) -> str:
        return self.tenant_id

    def seal_state_snapshot(self) -> Dict[str, Any]:
        return super().seal_state_snapshot()


# ==============================================================================
# SECTION 6: REGISTRY
# ==============================================================================

#: All identity-plane models, in creation order (used by tests and tooling).
IDENTITY_MODELS: List[type] = [
    IdentityUserModel,
    IdentitySessionModel,
    IdentityApiKeyModel,
    IdentityAuditEventModel,
    IdentityLoginAttemptModel,
    IdentityAuthAssertionModel,
]

#: Table names for audit/verification scripts.
IDENTITY_TABLES: List[str] = [m.__tablename__ for m in IDENTITY_MODELS]
