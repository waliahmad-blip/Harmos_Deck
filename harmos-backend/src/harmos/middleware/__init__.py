# -*- coding: utf-8 -*-
"""Harmos Middleware — Rate Limiting, Structured Logging"""
from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address


def _tenant_or_ip(request: Request) -> str:
    """Rate-limit key: tenant_id if authenticated, else client IP.

    Tenant is set by TenantMiddleware (main.py) from the JWT sub claim.
    Anonymous requests fall back to IP — same as prior behavior.
    """
    tenant = getattr(request.state, "tenant_id", None)
    if tenant:
        return f"tenant:{tenant}"
    return f"ip:{get_remote_address(request)}"


limiter = Limiter(key_func=_tenant_or_ip, default_limits=["60/minute"])
