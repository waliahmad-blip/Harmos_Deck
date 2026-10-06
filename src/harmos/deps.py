# -*- coding: utf-8 -*-
"""Harmos FastAPI Dependencies — Authentication, Authorization, Database Sessions.
USPTO Patent #63/915,788
"""
from __future__ import annotations

from typing import AsyncGenerator, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.database import AsyncSessionLocal as _get_session
from harmos.core.security import decode_token, extract_api_key, check_permission
from harmos.config import settings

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

    # Try API Key
    api_key = extract_api_key(request)
    if api_key and api_key.startswith(settings.API_KEY_PREFIX):
        # In production, validate against a database of API keys
        # For now, accept any valid-format key as 'team' tier
        return {
            "tenant_id": f"apikey:{api_key[:16]}",
            "role": "Operator Tier",
            "plan": "team",
            "auth_method": "api_key",
        }

    # Unauthenticated → free tier
    return {
        "tenant_id": "anonymous",
        "role": "Operator Tier",
        "plan": "free",
        "auth_method": "none",
    }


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

    api_key = extract_api_key(request)
    if api_key and api_key.startswith(settings.API_KEY_PREFIX):
        return {
            "tenant_id": f"apikey:{api_key[:16]}",
            "role": "Operator Tier",
            "plan": "team",
            "auth_method": "api_key",
        }

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Valid Bearer token or X-Harmos-API-Key required.",
        headers={"WWW-Authenticate": "Bearer"},
    )