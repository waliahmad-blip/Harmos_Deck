# -*- coding: utf-8 -*-
"""Harmos FastAPI Dependencies — Authentication, Authorization, Database Sessions.

Phase 4 Track A: API keys are now validated against the persistent identity
store (hash lookup + active/expiry/IP-allowlist checks). Before Track A, ANY
well-formatted key was trusted — and worse, the prefix check (``hrm_``) never
even matched issued keys (``harmos_live_``/``harmos_test_``). Both holes are
closed here.

USPTO Patent #63/915,788
"""
from __future__ import annotations

from typing import AsyncGenerator, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.database import AsyncSessionLocal as _get_session
from harmos.core.security import decode_token, extract_api_key, check_permission
from harmos.services.identity_service import identity_store

security_scheme = HTTPBearer(auto_error=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency: yields an async database session."""
    session = _get_session()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise


async def _tenant_from_api_key(request: Request) -> Optional[dict]:
    """Validate an X-Harmos-API-Key against the persistent identity store.

    Returns a tenant context on success, None when no key was presented.
    Raises 401 when a key IS presented but fails validation — an invalid
    credential must never silently degrade to the anonymous free tier.
    """
    api_key = extract_api_key(request)
    if not api_key:
        return None

    client_ip = request.client.host if request.client else None
    record = await identity_store.validate_api_key(api_key, client_ip=client_ip)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key is invalid, expired, revoked, or not allowed from this IP.",
        )

    account = identity_store.get_tenant(record.tenant_id)
    return {
        "tenant_id": record.tenant_id,
        "role": account.role if account else "Operator Tier",
        "plan": account.plan if account else "team",
        "auth_method": "api_key",
        "scopes": list(record.scopes or []),
        "key_id": record.key_id,
    }


async def get_current_tenant(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
) -> dict:
    """
    Authenticates via JWT or API Key.
    Returns tenant context: {tenant_id, role, plan}.
    Falls back to 'free' tier for unauthenticated requests.
    """
    # Try JWT first
    if credentials:
        payload = decode_token(credentials.credentials)
        if payload:
            return {
                "tenant_id": payload["sub"],
                "role": payload.get("role", "Operator Tier"),
                "plan": payload.get("plan", "free"),
                "auth_method": "jwt",
            }

    # Try API Key (DB-validated; raises 401 on a bad key)
    key_ctx = await _tenant_from_api_key(request)
    if key_ctx is not None:
        return key_ctx

    # No credentials: refuse. Anonymous access is not a tenant, and it must
    # never carry a role. Default-deny applies to every non-public route.
    raise HTTPException(
        status_code=401,
        detail="authentication required",
        headers={"WWW-Authenticate": "Bearer"},
    )


def require_role(required_permission: str):
    """FastAPI dependency factory: enforces RBAC permission."""
    async def dependency(tenant: dict = Depends(get_current_tenant)):
        if not check_permission(tenant["role"], required_permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{tenant['role']}' lacks permission '{required_permission}'.",
            )
        return tenant
    return dependency


async def require_realm_tenant(
    tenant: dict = Depends(get_current_tenant),
) -> dict:
    """A tenant that owns a realm. Realm scope is stronger than authentication.

    Authentication answers "who are you"; this answers "what do you own". A
    route that mutates realm-scoped state needs both, so the check lives in a
    dependency rather than being repeated inline at each route — one place to
    audit, one place to change.

    The tenant dict is returned with ``realm_id`` attached, so a route reads it
    from the same object it already receives.
    """
    if tenant.get("realm_id"):
        return tenant

    from harmos.services.bazar_realm import primary_realm_for_tenant

    realm_id = await primary_realm_for_tenant(tenant["tenant_id"])
    if not realm_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "reason_code": "realm_ownership_required",
                "detail": "this route requires a tenant that owns a realm",
            },
        )
    return {**tenant, "realm_id": realm_id}


async def require_auth(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
) -> dict:
    """Strict authentication — rejects unauthenticated requests."""
    if credentials:
        payload = decode_token(credentials.credentials)
        if payload:
            return {
                "tenant_id": payload["sub"],
                "role": payload.get("role", "Operator Tier"),
                "plan": payload.get("plan", "free"),
                "auth_method": "jwt",
            }

    key_ctx = await _tenant_from_api_key(request)
    if key_ctx is not None:
        return key_ctx

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Valid Bearer token or X-Harmos-API-Key required.",
        headers={"WWW-Authenticate": "Bearer"},
    )
