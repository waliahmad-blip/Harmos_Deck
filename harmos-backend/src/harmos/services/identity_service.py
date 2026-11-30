# -*- coding: utf-8 -*-
"""Harmos Identity Service — Phase 4 Track A (Security & Data Core).

DB-backed, write-through identity store. The auth engine (``api/v1/auth.py``)
keeps its hot in-memory dictionaries for zero-latency reads; this service
owns those dictionaries, hydrates them from the database at gateway boot,
and persists every mutation (register, login session, MFA change, API key
lifecycle, password reset, elevation) so identity state survives restarts.

Failure mode is honest and loud: if the database is unreachable the store
keeps serving from memory (degraded mode) and logs CRITICAL on every failed
write — state is never silently lost without an operator-visible signal.

USPTO Patent #63/915,788
"""
from __future__ import annotations

import hashlib
import logging
import time
from typing import Any, Dict, List, Optional

from sqlalchemy import delete, func, select

from harmos.database import AsyncSessionLocal
from harmos.lib.seal.writer import ActorContext, SealWriter
from harmos.models.identity import (
    IdentityApiKeyModel,
    IdentityAuditEventModel,
    IdentityLoginAttemptModel,
    IdentitySessionModel,
    IdentityUserModel,
    utc_now,
)

logger = logging.getLogger("harmos.identity")

#: Gateway-internal writer identity — no session principal is available here.
#: The assertion digest is a fixed SHA-512 of that identity: deterministic,
#: PII-free, and a real 128-hex value rather than a sentinel.
_SEAL_ACTOR = ActorContext(
    "system", "identity",
    hashlib.sha512(b"harmos:seal:actor:system:identity").hexdigest(),
)


# ==============================================================================
# SECTION 1: ROW ⇄ DATACLASS CONVERSION
# ==============================================================================
# The runtime dataclasses (TenantAccount, ActiveSession, APIKeyMetadata) live
# in ``api/v1/auth.py``. We import them lazily inside the converters to keep
# the module-import direction strictly one-way: auth → identity_service.


def _auth_dataclasses():
    """Lazy import of the auth engine's runtime dataclasses."""
    from harmos.api.v1.auth import ActiveSession, APIKeyMetadata, TenantAccount

    return TenantAccount, ActiveSession, APIKeyMetadata


def user_from_row(row: IdentityUserModel) -> Any:
    """Rehydrate a TenantAccount dataclass from its ORM row (lossless)."""
    TenantAccount, _, _ = _auth_dataclasses()
    return TenantAccount(
        tenant_id=row.tenant_id,
        email=row.email,
        password_hash=row.password_hash,
        role=row.role,
        plan=row.plan,
        clearance=row.clearance,
        is_active=row.is_active,
        is_verified=row.is_verified,
        mfa_enabled=row.mfa_enabled,
        mfa_secret=row.mfa_secret,
        backup_codes=list(row.backup_codes or []),
        created_at=row.created_at,
        updated_at=row.updated_at,
        password_reset_token=row.password_reset_token,
        password_reset_expires=row.password_reset_expires,
        elevated_until=row.elevated_until,
        elevated_clearance=row.elevated_clearance,
    )


def user_to_row(account: Any, row: Optional[IdentityUserModel] = None) -> IdentityUserModel:
    """Project a TenantAccount dataclass onto an ORM row (insert or update)."""
    row = row or IdentityUserModel(tenant_id=account.tenant_id)
    row.email = account.email
    row.password_hash = account.password_hash
    row.role = account.role
    row.plan = account.plan
    row.clearance = account.clearance
    row.is_active = account.is_active
    row.is_verified = account.is_verified
    row.mfa_enabled = account.mfa_enabled
    row.mfa_secret = account.mfa_secret
    row.backup_codes = list(account.backup_codes or [])
    row.password_reset_token = account.password_reset_token
    row.password_reset_expires = account.password_reset_expires
    row.elevated_until = account.elevated_until
    row.elevated_clearance = account.elevated_clearance
    row.created_at = account.created_at
    row.updated_at = account.updated_at
    return row


def session_from_row(row: IdentitySessionModel) -> Any:
    """Rehydrate an ActiveSession dataclass from its ORM row (lossless)."""
    _, ActiveSession, _ = _auth_dataclasses()
    return ActiveSession(
        session_id=row.session_id,
        tenant_id=row.tenant_id,
        jti=row.jti,
        client_ip=row.client_ip,
        user_agent=row.user_agent,
        created_at=row.created_at,
        last_active_at=row.last_active_at,
        expires_at=row.expires_at,
        is_revoked=row.is_revoked,
    )


def session_to_row(sess: Any, row: Optional[IdentitySessionModel] = None) -> IdentitySessionModel:
    """Project an ActiveSession dataclass onto an ORM row."""
    row = row or IdentitySessionModel(session_id=sess.session_id)
    row.tenant_id = sess.tenant_id
    row.jti = sess.jti
    row.client_ip = sess.client_ip
    row.user_agent = sess.user_agent
    row.created_at = sess.created_at
    row.last_active_at = sess.last_active_at
    row.expires_at = sess.expires_at
    row.is_revoked = sess.is_revoked
    return row


def api_key_from_row(row: IdentityApiKeyModel) -> Any:
    """Rehydrate an APIKeyMetadata dataclass from its ORM row (lossless)."""
    _, _, APIKeyMetadata = _auth_dataclasses()
    return APIKeyMetadata(
        key_id=row.key_id,
        tenant_id=row.tenant_id,
        label=row.label,
        key_hash=row.key_hash,
        fingerprint=row.fingerprint,
        scopes=list(row.scopes or []),
        is_test=row.is_test,
        created_at=row.created_at,
        expires_at=row.expires_at,
        allowed_ips=list(row.allowed_ips) if row.allowed_ips else None,
        last_used_at=row.last_used_at,
        is_active=row.is_active,
    )


def api_key_to_row(meta: Any, row: Optional[IdentityApiKeyModel] = None) -> IdentityApiKeyModel:
    """Project an APIKeyMetadata dataclass onto an ORM row."""
    row = row or IdentityApiKeyModel(key_hash=meta.key_hash)
    row.key_id = meta.key_id
    row.tenant_id = meta.tenant_id
    row.label = meta.label
    row.fingerprint = meta.fingerprint
    row.scopes = list(meta.scopes or [])
    row.is_test = meta.is_test
    row.allowed_ips = list(meta.allowed_ips) if meta.allowed_ips else None
    row.created_at = meta.created_at
    row.expires_at = meta.expires_at
    row.last_used_at = meta.last_used_at
    row.is_active = meta.is_active
    return row


# ==============================================================================
# SECTION 2: THE IDENTITY STORE
# ==============================================================================

class IdentityStore:
    """Synchronous-read / asynchronous-write identity store.

    The three hot dictionaries (``tenants``, ``api_keys``, ``sessions``) are
    the SAME objects the auth engine reads — ``auth.py`` aliases them at
    import time, so every read path in the 21-endpoint router keeps working
    unchanged while every write path gains durability.
    """

    def __init__(self) -> None:
        # email → TenantAccount
        self.tenants: Dict[str, Any] = {}
        # key_hash → APIKeyMetadata
        self.api_keys: Dict[str, Any] = {}
        # session_id → ActiveSession
        self.sessions: Dict[str, Any] = {}
        self._hydrated: bool = False
        self._db_available: bool = True

    # ── State probes ────────────────────────────────────────────────────

    @property
    def hydrated(self) -> bool:
        """True once the store has loaded persisted state from the DB."""
        return self._hydrated

    @property
    def db_available(self) -> bool:
        """False when running in degraded memory-only mode."""
        return self._db_available

    # ── Hydration ───────────────────────────────────────────────────────

    async def hydrate(self) -> Dict[str, int]:
        """Load all identity state from the database into the hot dicts.

        Called once from the application lifespan AFTER ``create_all`` has
        run. Idempotent: re-hydrating merges over whatever is in memory
        (memory wins on key collision, since it may hold fresher state).
        """
        counts = {"users": 0, "sessions": 0, "api_keys": 0}
        try:
            async with AsyncSessionLocal() as db:
                for row in (await db.execute(select(IdentityUserModel))).scalars().all():
                    if row.tenant_id not in self.tenants:
                        self.tenants[row.tenant_id] = user_from_row(row)
                    counts["users"] += 1
                for row in (await db.execute(select(IdentitySessionModel))).scalars().all():
                    if row.session_id not in self.sessions:
                        self.sessions[row.session_id] = session_from_row(row)
                    counts["sessions"] += 1
                for row in (await db.execute(select(IdentityApiKeyModel))).scalars().all():
                    if row.key_hash not in self.api_keys:
                        self.api_keys[row.key_hash] = api_key_from_row(row)
                    counts["api_keys"] += 1
            self._hydrated = True
            self._db_available = True
            logger.info(
                "[IDENTITY] Hydrated from DB — users=%d sessions=%d api_keys=%d",
                counts["users"], counts["sessions"], counts["api_keys"],
            )
        except Exception as exc:  # degraded mode — never block boot
            self._db_available = False
            logger.critical(
                "[IDENTITY] DB hydration failed (%s) — running MEMORY-ONLY. "
                "Identity mutations will NOT survive a restart until the "
                "database is reachable.", exc,
            )
        return counts

    # ── Tenant accounts ─────────────────────────────────────────────────

    def get_tenant(self, email: str) -> Optional[Any]:
        """Hot-path read from memory (email is the tenant key)."""
        return self.tenants.get(email)

    async def save_tenant(self, account: Any) -> bool:
        """Insert or update a tenant account row. Memory is already updated
        by the caller; this makes the mutation durable."""
        if not self._db_available:
            logger.critical("[IDENTITY] save_tenant(%s) — DB DOWN, memory-only", account.tenant_id)
            return False
        try:
            async with AsyncSessionLocal() as db:
                row = await db.get(IdentityUserModel, account.tenant_id)
                before = row.seal_state_snapshot() if row is not None else None
                # user_to_row mutates the row in place. merge() would
                # autoflush and _before_flush would see a dirty sealed row
                # with no leaf staged yet. no_autoflush defers the flush
                # until after the seal exists.
                with db.no_autoflush:
                    merged = await db.merge(user_to_row(account, row))
                    await SealWriter(db).append(
                        merged, event_type="USER_UPSERTED", actor=_SEAL_ACTOR,
                        payload={"tenant_id": account.tenant_id,
                                 "role": account.role, "plan": account.plan},
                        old_state=before,
                    )
                    from harmos.lib.seal.guard import _unsealed
                    _unsealed(db).discard(merged)
                await db.commit()
            return True
        except Exception as exc:
            logger.critical("[IDENTITY] save_tenant(%s) failed: %s", account.tenant_id, exc)
            return False

    async def delete_tenant(self, email: str) -> bool:
        """Remove a tenant account row (account off-boarding)."""
        self.tenants.pop(email, None)
        if not self._db_available:
            return False
        try:
            async with AsyncSessionLocal() as db:
                row = await db.get(IdentityUserModel, email)
                if row is not None:
                    await SealWriter(db).append(
                        row, event_type="USER_DELETED", actor=_SEAL_ACTOR,
                        payload={"tenant_id": email},
                        old_state=row.seal_state_snapshot(),
                    )
                    await db.delete(row)
                else:
                    await db.execute(
                        delete(IdentityUserModel)
                        .where(IdentityUserModel.tenant_id == email)
                    )
                await db.commit()
            return True
        except Exception as exc:
            logger.critical("[IDENTITY] delete_tenant(%s) failed: %s", email, exc)
            return False

    async def record_login_attempt(
        self, email: str, client_ip: str, success: bool, reason: str = ""
    ) -> None:
        """Append brute-force telemetry; bumps the durable failure counter."""
        if not self._db_available:
            return
        try:
            async with AsyncSessionLocal() as db:
                attempt = IdentityLoginAttemptModel(
                    email=email, client_ip=client_ip, success=success, reason=reason,
                )
                db.add(attempt)
                await db.flush()
                writer = SealWriter(db)
                await writer.append(
                    attempt, event_type="LOGIN_ATTEMPT", actor=_SEAL_ACTOR,
                    payload={"email": email, "reason": reason,
                             "success": "true" if success else "false"},
                )
                await db.flush()
                # get() keys on the primary key (tenant_id), not the email.
                row = (await db.execute(select(IdentityUserModel).where(
                    IdentityUserModel.email == email))).scalars().first()
                if row is not None:
                    before = row.seal_state_snapshot()
                    if success:
                        row.failed_login_attempts = 0
                        row.locked_until = None
                        row.last_login_at = utc_now()
                        row.last_login_ip = client_ip
                    else:
                        row.failed_login_attempts = (row.failed_login_attempts or 0) + 1
                    await writer.append(
                        row, event_type="LOGIN_RECORDED", actor=_SEAL_ACTOR,
                        payload={"email": email,
                                 "success": "true" if success else "false"},
                        old_state=before,
                    )
                    await db.flush()
                await db.commit()
        except Exception as exc:
            logger.error("[IDENTITY] record_login_attempt(%s) failed: %s", email, exc)

    # ── Sessions ────────────────────────────────────────────────────────

    async def save_session(self, sess: Any) -> bool:
        """Insert or update a login session row."""
        if not self._db_available:
            logger.critical("[IDENTITY] save_session(%s) — DB DOWN, memory-only", sess.session_id)
            return False
        try:
            async with AsyncSessionLocal() as db:
                row = await db.get(IdentitySessionModel, sess.session_id)
                before = row.seal_state_snapshot() if row is not None else None
                with db.no_autoflush:
                    merged = await db.merge(session_to_row(sess, row))
                    await SealWriter(db).append(
                        merged, event_type="SESSION_UPSERTED", actor=_SEAL_ACTOR,
                        payload={"session_id": sess.session_id,
                                 "tenant_id": sess.tenant_id},
                        old_state=before,
                    )
                    from harmos.lib.seal.guard import _unsealed
                    _unsealed(db).discard(merged)
                await db.commit()
            return True
        except Exception as exc:
            logger.critical("[IDENTITY] save_session(%s) failed: %s", sess.session_id, exc)
            return False

    async def revoke_sessions_for(self, tenant_id: str) -> int:
        """Durably revoke every session belonging to a tenant. Returns count."""
        revoked = 0
        for sess in self.sessions.values():
            if sess.tenant_id == tenant_id and not sess.is_revoked:
                sess.is_revoked = True
                revoked += 1
        if self._db_available and revoked:
            try:
                async with AsyncSessionLocal() as db:
                    # G43: atomic bulk UPDATE. A read-modify-write sweep
                    # can miss sessions created concurrently on another
                    # worker; the database applies this to every matching
                    # row in one statement. The seal needs one leaf per
                    # row, so the targets are read first and sealed after
                    # the single statement has landed.
                    from sqlalchemy import update as _update
                    targets = list((await db.execute(
                        select(IdentitySessionModel).where(
                            IdentitySessionModel.tenant_id == tenant_id,
                            IdentitySessionModel.is_revoked.is_(False),
                        )
                    )).scalars())
                    befores = [r.seal_state_snapshot() for r in targets]
                    result = await db.execute(
                        _update(IdentitySessionModel)
                        .where(
                            IdentitySessionModel.tenant_id == tenant_id,
                            IdentitySessionModel.is_revoked.is_(False),
                        )
                        .values(is_revoked=True)
                    )
                    writer = SealWriter(db)
                    for target, before in zip(targets, befores):
                        target.is_revoked = True
                        await writer.append(
                            target, event_type="SESSION_REVOKED",
                            actor=_SEAL_ACTOR,
                            payload={"session_id": target.session_id,
                                     "tenant_id": tenant_id},
                            old_state=before,
                        )
                    await db.commit()
                    revoked = max(revoked, int(result.rowcount or 0))
            except Exception as exc:
                logger.critical("[IDENTITY] revoke_sessions_for(%s) failed: %s", tenant_id, exc)
        return revoked

    async def touch_session(self, session_id: str) -> None:
        """Slide last_active forward in memory and (cheaply) in the DB."""
        sess = self.sessions.get(session_id)
        if sess is None:
            return
        sess.last_active_at = utc_now()
        if self._db_available:
            try:
                async with AsyncSessionLocal() as db:
                    row = await db.get(IdentitySessionModel, session_id)
                    if row is not None:
                        before = row.seal_state_snapshot()
                        row.last_active_at = sess.last_active_at
                        await SealWriter(db).append(
                            row, event_type="SESSION_TOUCHED", actor=_SEAL_ACTOR,
                            payload={"session_id": session_id}, old_state=before,
                        )
                    await db.commit()
            except Exception as exc:
                logger.error("[IDENTITY] touch_session(%s) failed: %s", session_id, exc)

    # ── API keys ────────────────────────────────────────────────────────

    async def save_api_key(self, meta: Any) -> bool:
        """Insert or update an API key record (hash-keyed)."""
        if not self._db_available:
            logger.critical("[IDENTITY] save_api_key(%s) — DB DOWN, memory-only", meta.key_id)
            return False
        try:
            async with AsyncSessionLocal() as db:
                row = await db.get(IdentityApiKeyModel, meta.key_hash)
                before = row.seal_state_snapshot() if row is not None else None
                with db.no_autoflush:
                    merged = await db.merge(api_key_to_row(meta, row))
                    await SealWriter(db).append(
                        merged, event_type="API_KEY_UPSERTED", actor=_SEAL_ACTOR,
                        payload={"key_id": meta.key_id, "key_hash": meta.key_hash},
                        old_state=before,
                    )
                    from harmos.lib.seal.guard import _unsealed
                    _unsealed(db).discard(merged)
                await db.commit()
            return True
        except Exception as exc:
            logger.critical("[IDENTITY] save_api_key(%s) failed: %s", meta.key_id, exc)
            return False

    async def delete_api_key(self, key_hash: str) -> bool:
        """Permanently delete an API key record (revoke / rotate-old)."""
        if not self._db_available:
            return False
        try:
            async with AsyncSessionLocal() as db:
                row = await db.get(IdentityApiKeyModel, key_hash)
                if row is not None:
                    await SealWriter(db).append(
                        row, event_type="API_KEY_DELETED", actor=_SEAL_ACTOR,
                        payload={"key_hash": key_hash},
                        old_state=row.seal_state_snapshot(),
                    )
                    await db.delete(row)
                else:
                    await db.execute(
                        delete(IdentityApiKeyModel)
                        .where(IdentityApiKeyModel.key_hash == key_hash)
                    )
                await db.commit()
            return True
        except Exception as exc:
            logger.critical("[IDENTITY] delete_api_key failed: %s", exc)
            return False

    async def validate_api_key(self, raw_key: str, client_ip: Optional[str] = None) -> Optional[Any]:
        """Full validation pipeline for a raw API key presented by a client.

        Hash → hot-dict lookup → active check → expiry check → optional IP
        allowlist → slide ``last_used_at``. Returns the metadata dataclass
        on success, ``None`` on any failure. Unknown keys are rejected, which
        closes the pre-Phase-4 hole where ANY well-formatted key was trusted.
        """
        from harmos.core.security import APIKeyManager

        if not raw_key or not APIKeyManager.validate_format(raw_key):
            return None
        meta = self.api_keys.get(APIKeyManager.hash_key(raw_key))
        if meta is None or not meta.is_active:
            return None
        if meta.expires_at <= utc_now():
            return None
        if meta.allowed_ips and client_ip and client_ip not in meta.allowed_ips:
            return None
        meta.last_used_at = utc_now()
        # Best-effort durable touch — failure never blocks the request.
        if self._db_available:
            try:
                async with AsyncSessionLocal() as db:
                    row = await db.get(IdentityApiKeyModel, meta.key_hash)
                    if row is not None:
                        before = row.seal_state_snapshot()
                        row.last_used_at = meta.last_used_at
                        await db.flush()
                        await SealWriter(db).append(
                            row, event_type="API_KEY_TOUCHED", actor=_SEAL_ACTOR,
                            payload={"key_id": row.key_id}, old_state=before)
                        await db.commit()
            except Exception as exc:
                logger.error("[IDENTITY] api-key last_used touch failed: %s", exc)
        return meta

    # ── Audit mirror ────────────────────────────────────────────────────

    async def persist_audit_event(
        self,
        event_id: str,
        event_type: str,
        tenant_id: str,
        principal_id: str = "",
        client_ip: Optional[str] = None,
        status: str = "SUCCESS",
        details: Optional[dict] = None,
        prev_hash: str = "",
        entry_hash: str = "",
    ) -> bool:
        """Append a durable copy of a security audit event (chain mirror)."""
        if not self._db_available:
            return False
        try:
            async with AsyncSessionLocal() as db:
                event = IdentityAuditEventModel(
                    event_id=event_id, event_type=event_type, tenant_id=tenant_id,
                    principal_id=principal_id, client_ip=client_ip, status=status,
                    details=dict(details or {}), prev_hash=prev_hash, entry_hash=entry_hash,
                )
                db.add(event)
                await db.flush()
                await SealWriter(db).append(
                    event, event_type="AUDIT_EVENT", actor=_SEAL_ACTOR,
                    payload={"event_id": event_id, "event_type": event_type,
                             "tenant_id": tenant_id},
                )
                await db.flush()
                await db.commit()
            return True
        except Exception as exc:
            logger.error("[IDENTITY] persist_audit_event failed: %s", exc)
            return False

    # ── Admin bootstrap ─────────────────────────────────────────────────

    async def ensure_admin(self, email: str) -> bool:
        """Persist the seeded admin account if the DB doesn't have it yet.

        Idempotent: an existing row (possibly with a rotated password) is
        NEVER overwritten by the seed.
        """
        account = self.tenants.get(email)
        if account is None or not self._db_available:
            return False
        try:
            async with AsyncSessionLocal() as db:
                row = await db.get(IdentityUserModel, email)
                if row is None:
                    # A creation on a sealed model must carry a leaf. Without
                    # this the guard fires at commit and the admin is never
                    # durable — the failure is logged and swallowed, so a fresh
                    # database silently has no admin.
                    created = user_to_row(account)
                    db.add(created)
                    await db.flush()
                    await SealWriter(db).append(
                        created, event_type="USER_UPSERTED", actor=_SEAL_ACTOR,
                        payload={"tenant_id": account.tenant_id,
                                 "role": account.role, "plan": account.plan,
                                 "source": "ensure_admin"},
                    )
                    # The guard's _before_commit checks UNSEALED_KEY.
                    # SealWriter.append adds to TARGETS but does not remove
                    # from UNSEALED, so a creation sealed here must be
                    # discarded explicitly or commit fires
                    # UnsealedMutationError and the admin is never durable.
                    from harmos.lib.seal.guard import _unsealed
                    _unsealed(db).discard(created)
                    await db.commit()
                    logger.info("[IDENTITY] Admin account persisted to DB.")
            return True
        except Exception as exc:
            logger.critical("[IDENTITY] ensure_admin failed: %s", exc)
            return False

    # ── Maintenance & observability ─────────────────────────────────────

    async def cleanup_expired(self) -> Dict[str, int]:
        """Purge expired sessions and expired+inactive API keys from the DB
        and the hot dicts. Intended for a periodic maintenance task."""
        now = utc_now()
        purged = {"sessions": 0, "api_keys": 0}

        expired_sessions = [
            sid for sid, s in self.sessions.items() if s.expires_at <= now
        ]
        for sid in expired_sessions:
            self.sessions.pop(sid, None)
        purged["sessions"] = len(expired_sessions)

        expired_keys = [
            h for h, k in self.api_keys.items() if k.expires_at <= now and not k.is_active
        ]
        for h in expired_keys:
            self.api_keys.pop(h, None)
        purged["api_keys"] = len(expired_keys)

        if self._db_available and (purged["sessions"] or purged["api_keys"]):
            try:
                async with AsyncSessionLocal() as db:
                    writer = SealWriter(db)
                    sess_rows = list((await db.execute(
                        select(IdentitySessionModel).where(
                            IdentitySessionModel.expires_at <= now))).scalars())
                    sess_before = [r.seal_state_snapshot() for r in sess_rows]
                    await db.execute(delete(IdentitySessionModel).where(
                        IdentitySessionModel.expires_at <= now))
                    for target, before in zip(sess_rows, sess_before):
                        await writer.append(
                            target, event_type="SESSION_EXPIRED", actor=_SEAL_ACTOR,
                            payload={"session_id": target.session_id}, old_state=before)
                    key_rows = list((await db.execute(
                        select(IdentityApiKeyModel).where(
                            IdentityApiKeyModel.expires_at <= now,
                            IdentityApiKeyModel.is_active.is_(False)))).scalars())
                    key_before = [r.seal_state_snapshot() for r in key_rows]
                    await db.execute(delete(IdentityApiKeyModel).where(
                        IdentityApiKeyModel.expires_at <= now,
                        IdentityApiKeyModel.is_active.is_(False)))
                    for target, before in zip(key_rows, key_before):
                        await writer.append(
                            target, event_type="API_KEY_EXPIRED", actor=_SEAL_ACTOR,
                            payload={"key_hash": target.key_hash}, old_state=before)
                    await db.commit()
            except Exception as exc:
                logger.error("[IDENTITY] cleanup_expired failed: %s", exc)
        logger.info("[IDENTITY] cleanup_expired — sessions=%d api_keys=%d",
                    purged["sessions"], purged["api_keys"])
        return purged

    async def stats(self) -> Dict[str, Any]:
        """Identity-plane health snapshot for observability and tests."""
        now = utc_now()
        active_sessions = sum(
            1 for s in self.sessions.values() if not s.is_revoked and s.expires_at > now
        )
        active_keys = sum(
            1 for k in self.api_keys.values() if k.is_active and k.expires_at > now
        )
        snapshot: Dict[str, Any] = {
            "hydrated": self._hydrated,
            "db_available": self._db_available,
            "tenants_in_memory": len(self.tenants),
            "sessions_in_memory": len(self.sessions),
            "sessions_active": active_sessions,
            "api_keys_in_memory": len(self.api_keys),
            "api_keys_active": active_keys,
        }
        if self._db_available:
            try:
                async with AsyncSessionLocal() as db:
                    snapshot["users_in_db"] = (await db.execute(
                        select(func.count()).select_from(IdentityUserModel)
                    )).scalar_one()
                    snapshot["sessions_in_db"] = (await db.execute(
                        select(func.count()).select_from(IdentitySessionModel)
                    )).scalar_one()
                    snapshot["api_keys_in_db"] = (await db.execute(
                        select(func.count()).select_from(IdentityApiKeyModel)
                    )).scalar_one()
                    snapshot["audit_events_in_db"] = (await db.execute(
                        select(func.count()).select_from(IdentityAuditEventModel)
                    )).scalar_one()
                    snapshot["login_attempts_in_db"] = (await db.execute(
                        select(func.count()).select_from(IdentityLoginAttemptModel)
                    )).scalar_one()
            except Exception as exc:
                snapshot["db_error"] = str(exc)
        return snapshot

    def tenant_count_by_plan(self) -> Dict[str, int]:
        """In-memory plan distribution (fast, for admin dashboards)."""
        out: Dict[str, int] = {}
        for account in self.tenants.values():
            out[account.plan] = out.get(account.plan, 0) + 1
        return out


#: Process-wide singleton — imported by auth.py, deps.py and main.py.
identity_store = IdentityStore()
