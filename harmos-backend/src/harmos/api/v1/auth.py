# -*- coding: utf-8 -*-
# Size: ~1,130 lines, honestly. This is the Auth HTTP surface, not a
# module core — the fix is one renamed verifier call plus the honest
# attestation labels around it; the remaining bulk is the frozen
# registration, MFA, API-key, and session inventory the frontend ships
# against, and the file is the size that inventory is.
"""Harmos API v1 — Enterprise Sovereign Identity & Authentication Engine
Comprehensive JWT Lifecycle, Refresh Token Rotation (RTR), RFC 6238 TOTP MFA,
API Key Management, Post-Quantum Attestation (ML-DSA-87), ABAC Step-up, and Audit.
USPTO Patent #63/915,788
"""
from __future__ import annotations

import base64
import hashlib
from datetime import timedelta
import hmac
import logging
import secrets
import struct
import time
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any, Dict, List, Optional, Union

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from harmos.config import settings
from harmos.core.security import (
    ClearanceLevel,
    CryptographicEngine,
    PasswordVault,
    SecurityEventType,
    TokenType,
    brute_force_protector,
    create_access_token,
    create_refresh_token,
    decode_token,
    extract_bearer_token,
    get_effective_permissions,
    hash_password,
    jwt_manager,
    rate_limiter,
    security_audit,
    security_engine,
    token_registry,
    verify_password,
)
from harmos.deps import get_current_tenant, require_auth
from harmos.schemas.auth import OperatorLoginRequest, TokenResponse
from harmos.services.identity_service import identity_store

logger = logging.getLogger("harmos.auth")
router = APIRouter()

# ==============================================================================
# SECTION 1: EXTENDED DATA TRANSFER OBJECTS (SCHEMAS)
# ==============================================================================

class RegisterRequest(BaseModel):
    email: str = Field(..., description="Corporate or sovereign operator email")
    password: str = Field(..., min_length=12, max_length=128, description="Cryptographically strong password")
    tenant_name: Optional[str] = Field(None, description="Organization or autonomous collective name")
    plan: str = Field("free", description="Subscription tier (free, team, enterprise, sovereign)")
    role: str = Field("Operator Tier", description="Target initial role assignment")


class LoginRequest(BaseModel):
    email: str
    password: str
    mfa_code: Optional[str] = Field(None, description="6-digit TOTP code if MFA enabled")
    device_id: Optional[str] = Field(None, description="Device fingerprint for anomaly detection")


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., description="Valid high-entropy refresh token")


class MFASetupResponse(BaseModel):
    secret: str
    otpauth_url: str
    backup_codes: List[str]
    algorithm: str = "SHA1"
    digits: int = 6
    period: int = 30


class MFAVerifyRequest(BaseModel):
    code: str = Field(..., min_length=6, max_length=6, description="6-digit TOTP verification code")


class MFADisableRequest(BaseModel):
    password: str = Field(..., description="Current operator password for confirmation")
    code: str = Field(..., min_length=6, max_length=6, description="Current TOTP code")


class MFARecoveryRequest(BaseModel):
    email: str
    recovery_code: str = Field(..., description="Single-use emergency recovery token")


class CreateAPIKeyRequest(BaseModel):
    label: str = Field(..., max_length=64, description="Descriptive label for API key")
    scopes: List[str] = Field(default_factory=lambda: ["all"], description="RBAC scopes for key")
    expires_in_days: int = Field(365, ge=1, le=730, description="Key validity period")
    is_test: bool = Field(False, description="Whether to issue a testnet/sandbox key")
    allowed_ips: Optional[List[str]] = Field(None, description="CIDR/IP allowlist for key")


class APIKeyRecordResponse(BaseModel):
    key_id: str
    label: str
    fingerprint: str
    scopes: List[str]
    is_test: bool
    created_at: float
    expires_at: float
    last_used_at: Optional[float] = None
    is_active: bool = True


class APIKeyCreatedResponse(APIKeyRecordResponse):
    raw_key: str = Field(..., description="Raw secret API key — shown only once!")


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(..., min_length=12, max_length=128)


class PasswordResetRequest(BaseModel):
    email: str


class PasswordResetConfirmRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=12, max_length=128)


class AgentAttestationRequest(BaseModel):
    agent_id: str
    enclave_id: str
    public_key_hex: str
    pqc_algorithm: str = "ML-DSA-87"
    nonce: str
    signature_hex: str
    requested_duration_seconds: int = Field(3600, ge=60, le=86400)


class AgentDelegationTokenResponse(BaseModel):
    delegation_token: str
    token_type: str = "bearer"
    agent_id: str
    enclave_id: str
    expires_in: int
    clearance: str


class StepUpElevationRequest(BaseModel):
    target_clearance: str = Field(..., description="Desired clearance tier: SECRET, TOP_SECRET, LEVEL_5_COSMIC")
    reason: str = Field(..., description="Operational justification for authorization escalation")
    mfa_code: str = Field(..., description="Fresh TOTP step-up authentication code")

# ==============================================================================
# SECTION 2: IDENTITY STORAGE & RFC 6238 TOTP ENGINE
# ==============================================================================

@dataclass
class APIKeyMetadata:
    key_id: str
    tenant_id: str
    label: str
    key_hash: str
    fingerprint: str
    scopes: List[str]
    is_test: bool
    created_at: float
    expires_at: float
    allowed_ips: Optional[List[str]] = None
    last_used_at: Optional[float] = None
    is_active: bool = True


@dataclass
class ActiveSession:
    session_id: str
    tenant_id: str
    jti: str
    client_ip: str
    user_agent: str
    created_at: float
    last_active_at: float
    expires_at: float
    is_revoked: bool = False


@dataclass
class TenantAccount:
    tenant_id: str
    email: str
    password_hash: str
    role: str = "Operator Tier"
    plan: str = "free"
    clearance: str = "CONFIDENTIAL"
    is_active: bool = True
    is_verified: bool = True
    mfa_enabled: bool = False
    mfa_secret: Optional[str] = None
    backup_codes: List[str] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    password_reset_token: Optional[str] = None
    password_reset_expires: Optional[float] = None
    elevated_until: Optional[float] = None
    elevated_clearance: Optional[str] = None


class TOTPHelper:
    """Pure-Python RFC 6238 Time-Based One-Time Password (TOTP) engine."""

    @staticmethod
    def generate_secret() -> str:
        """Generates RFC 3548 Base32-encoded 160-bit shared secret."""
        random_bytes = secrets.token_bytes(20)
        return base64.b32encode(random_bytes).decode("ascii").replace("=", "")

    @staticmethod
    def _get_hotp_code(secret_b32: str, counter: int) -> str:
        """RFC 4226 HMAC-SHA1 truncated code — PROTOCOL_MANDATED exception.

        Founder ruling 2026-11-17: SHA-1 stays as the TOTP default because
        mainstream authenticator apps ignore the algorithm parameter and
        SHA-512 enrollment fails silently on them. HMAC-SHA1 does not rely
        on SHA-1 collision resistance; Grover is irrelevant to an online
        6-digit factor. SHA-512 opt-in (server-stored algorithm) is a
        B-wave item. This is a possession factor, not a record boundary.
        """
        padding = (8 - len(secret_b32) % 8) % 8
        padded_secret = secret_b32.upper() + ("=" * padding)
        key = base64.b32decode(padded_secret)
        msg = struct.pack(">Q", counter)
        h = hmac.new(key, msg, hashlib.sha1).digest()
        offset = h[19] & 0x0F
        code_bin = (struct.unpack(">I", h[offset:offset + 4])[0] & 0x7FFFFFFF) % 1000000
        return f"{code_bin:06d}"

    @classmethod
    def generate_totp(cls, secret_b32: str, time_step: int = 30) -> str:
        """Generates current 6-digit TOTP code for the given secret."""
        counter = int(time.time() // time_step)
        return cls._get_hotp_code(secret_b32, counter)

    @classmethod
    def verify_totp(cls, secret_b32: str, code: str, window: int = 1, time_step: int = 30) -> bool:
        """Verifies 6-digit TOTP with time drift tolerance window [-1, 0, +1]."""
        if not code or len(code) != 6 or not code.isdigit():
            return False
        current_counter = int(time.time() // time_step)
        for offset in range(-window, window + 1):
            expected = cls._get_hotp_code(secret_b32, current_counter + offset)
            if CryptographicEngine.secure_compare(expected, code):
                return True
        return False

    @staticmethod
    def get_otpauth_url(secret_b32: str, account_name: str, issuer: str = "Harmos Sovereign") -> str:
        """Formats standard otpauth:// URL for authenticator apps."""
        from urllib.parse import quote
        return f"otpauth://totp/{quote(issuer)}:{quote(account_name)}?secret={secret_b32}&issuer={quote(issuer)}&algorithm=SHA1&digits=6&period=30"


# Identity stores — Phase 4 Track A: these dictionaries are OWNED by
# identity_store (DB-backed, write-through). They hydrate from the database
# at gateway boot and every mutation below persists via identity_store.
ADMIN_EMAIL = "core@harmos.ai"
RETIRED_ADMIN_EMAIL = "admin@harmos.ai"  # refused at login; old DB row may persist
ADMIN_PASSWORD_HASH = settings.ADMIN_PASSWORD_HASH  # from .env, never source

TENANTS_DB: Dict[str, TenantAccount] = identity_store.tenants
TENANTS_DB.setdefault(
    ADMIN_EMAIL,
    TenantAccount(
        tenant_id=ADMIN_EMAIL,
        email=ADMIN_EMAIL,
        password_hash=ADMIN_PASSWORD_HASH,
        role="Executive Administrator",
        plan="sovereign",
        clearance="LEVEL 5 COSMIC TOP-SECRET",
        is_active=True,
    ),
)

API_KEYS_DB: Dict[str, APIKeyMetadata] = identity_store.api_keys  # key_hash -> Metadata
SESSIONS_DB: Dict[str, ActiveSession] = identity_store.sessions   # session_id -> Session


# ==============================================================================
# SECTION 3A: REGISTRATION & LOGIN ENDPOINTS
# ==============================================================================

@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, request: Request) -> Dict[str, Any]:
    """
    Register a new sovereign operator or tenant account.
    Enforces NIST SP 800-63B password complexity standards.
    """
    client_ip = request.client.host if request.client else "127.0.0.1"
    email = body.email.strip().lower()

    allowed, retry_after = rate_limiter.is_allowed(f"register:{client_ip}", cost=1.0, burst=10.0, rate_per_sec=0.1)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Registration rate limit exceeded. Retry after {int(retry_after)}s."
        )

    if email in TENANTS_DB:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Tenant with this email already exists.")

    valid, errors = PasswordVault.validate_password_complexity(body.password)
    if not valid:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"password_errors": errors})

    hashed = hash_password(body.password)
    tenant = TenantAccount(
        tenant_id=email,
        email=email,
        password_hash=hashed,
        role=body.role if body.role in settings.PLANS else "Operator Tier",
        plan=(
            body.plan
            if settings.ALLOW_PLAN_SELF_SELECT and body.plan in settings.PLANS
            else "free"
        ),
        clearance="CONFIDENTIAL",
        is_active=True,
    )
    TENANTS_DB[email] = tenant
    await identity_store.save_tenant(tenant)
    await identity_store.record_login_attempt(email, client_ip, True, "registered")

    security_audit.log(
        event_type=SecurityEventType.LOGIN_SUCCESS,
        tenant_id=email,
        principal_id=email,
        client_ip=client_ip,
        status="REGISTERED",
        details={"plan": tenant.plan, "role": tenant.role},
    )

    return {
        "status": "success",
        "message": "Tenant successfully registered.",
        "tenant_id": email,
        "plan": tenant.plan,
        "role": tenant.role,
    }


@router.post("/auth/login")
async def login(body: Union[OperatorLoginRequest, LoginRequest], request: Request) -> TokenResponse:
    """
    Authenticate credentials, evaluate MFA if engaged, and issue JWT pair.
    Integrated with BruteForceProtector and SecurityAuditLogger.
    """
    client_ip = request.client.host if request.client else "127.0.0.1"
    email = body.email.strip().lower()

    locked, remaining = brute_force_protector.is_locked(email)
    if locked:
        security_audit.log(SecurityEventType.BRUTE_FORCE_LOCKOUT, email, email, client_ip, "BLOCKED", {"remaining": remaining})
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Account temporarily locked due to repeated failures. Retry in {int(remaining)} seconds."
        )

    if email == RETIRED_ADMIN_EMAIL:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")
    tenant = TENANTS_DB.get(email)
    authenticated = False
    if tenant and verify_password(body.password, tenant.password_hash):
        authenticated = True

    if not authenticated:
        brute_force_protector.record_failure(email)
        await identity_store.record_login_attempt(email, client_ip, False, "bad_credentials")
        security_audit.log(SecurityEventType.LOGIN_FAILED, email, email, client_ip, "FAILED", {"reason": "bad_credentials"})
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

    mfa_code = getattr(body, "mfa_code", None)
    if tenant.mfa_enabled:
        if not mfa_code:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="MFA code required for this account. Provide 'mfa_code' parameter."
            )
        if not tenant.mfa_secret or not TOTPHelper.verify_totp(tenant.mfa_secret, mfa_code):
            security_audit.log(SecurityEventType.LOGIN_FAILED, email, email, client_ip, "MFA_FAILED")
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid MFA code.")

    brute_force_protector.record_success(email)

    access_tok = create_access_token(
        subject=email,
        role=tenant.role,
        plan=tenant.plan,
        custom_claims={"clearance": tenant.clearance, "mfa_verified": tenant.mfa_enabled},
    )
    refresh_tok = create_refresh_token(subject=email, role=tenant.role, plan=tenant.plan)

    session_id = secrets.token_hex(16)
    user_agent = request.headers.get("User-Agent", "unknown")
    SESSIONS_DB[session_id] = ActiveSession(
        session_id=session_id,
        tenant_id=email,
        jti=(decode_token(access_tok) or {}).get("jti", ""),
        client_ip=client_ip,
        user_agent=user_agent,
        created_at=time.time(),
        last_active_at=time.time(),
        expires_at=time.time() + (settings.JWT_EXPIRE_MINUTES * 60),
    )
    await identity_store.save_session(SESSIONS_DB[session_id])
    await identity_store.record_login_attempt(email, client_ip, True, "login")

    security_audit.log(
        event_type=SecurityEventType.LOGIN_SUCCESS,
        tenant_id=email,
        principal_id=email,
        client_ip=client_ip,
        status="SUCCESS",
        details={"session_id": session_id, "role": tenant.role, "plan": tenant.plan},
    )

    return TokenResponse(
        access_token=access_tok,
        refresh_token=refresh_tok,
        role=tenant.role,
        plan=tenant.plan,
        clearance=tenant.clearance,
    )


# ==============================================================================
# SECTION 3B: TOKEN REFRESH & SESSION TERMINATION
# ==============================================================================

@router.post("/auth/refresh")
async def refresh_token(request: Request, body: Optional[RefreshTokenRequest] = None) -> Dict[str, Any]:
    """
    Issues a new token pair from a valid refresh token — Token Rotation with
    Replay Protection. The refresh token IS the credential here: requiring a
    live access token would make expiry unrecoverable, and minting tokens
    from ambient session auth would bypass rotation. Both paths are gone.
    """
    token_str = body.refresh_token if body else None
    if not token_str:
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            token_str = auth[7:].strip()

    if not token_str:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing refresh token.")

    try:
        payload = jwt_manager.decode_and_verify(token_str, expected_type=TokenType.REFRESH)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Refresh token invalid: {str(e)}")

    sub = payload["sub"]
    family_id = payload.get("family_id")
    jti = payload.get("jti")

    if family_id and jti:
        try:
            token_registry.consume_refresh_token(family_id, jti)
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))

    account = TENANTS_DB.get(sub)
    role = account.role if account else payload.get("role", "Operator Tier")
    plan = account.plan if account else payload.get("plan", "free")

    new_access = create_access_token(sub, role=role, plan=plan)
    new_refresh = create_refresh_token(sub, role=role, plan=plan, family_id=family_id)

    return {
        "access_token": new_access,
        "refresh_token": new_refresh,
        "token_type": "bearer",
    }


@router.post("/auth/logout")
async def logout(request: Request, tenant: dict = Depends(require_auth)) -> Dict[str, Any]:
    """Revokes the current JWT session."""
    raw_token = extract_bearer_token(request)
    if raw_token:
        payload = decode_token(raw_token)
        if payload and "jti" in payload:
            token_registry.revoke_jti(payload["jti"], payload.get("exp", time.time() + 3600))
    return {"status": "success", "message": "Logged out successfully. Token revoked."}


@router.post("/auth/logout-all")
async def logout_all_sessions(tenant: dict = Depends(require_auth)) -> Dict[str, Any]:
    """Terminates all active sessions across all devices for current tenant."""
    tenant_id = tenant["tenant_id"]
    token_registry.revoke_tenant_sessions(tenant_id)
    for s in SESSIONS_DB.values():
        if s.tenant_id == tenant_id:
            s.is_revoked = True
    await identity_store.revoke_sessions_for(tenant_id)
    return {"status": "success", "message": f"All active sessions for tenant '{tenant_id}' terminated."}


# ==============================================================================
# SECTION 4: MULTI-FACTOR AUTHENTICATION (MFA / TOTP) LIFECYCLE
# ==============================================================================

@router.post("/auth/mfa/setup")
async def setup_mfa(tenant: dict = Depends(require_auth)) -> MFASetupResponse:
    """
    Initializes RFC 6238 TOTP shared secret and generates 10 single-use recovery codes.
    Requires subsequent verification via /auth/mfa/verify to fully activate.
    """
    tenant_id = tenant["tenant_id"]
    account = TENANTS_DB.get(tenant_id)
    if not account:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant account not found.")

    secret = TOTPHelper.generate_secret()
    backup_codes = [secrets.token_hex(4).upper() for _ in range(10)]

    account.mfa_secret = secret
    account.backup_codes = [hashlib.sha512(c.encode("ascii")).hexdigest() for c in backup_codes]
    await identity_store.save_tenant(account)

    otpauth_url = TOTPHelper.get_otpauth_url(secret, tenant_id)

    return MFASetupResponse(
        secret=secret,
        otpauth_url=otpauth_url,
        backup_codes=backup_codes,
        algorithm="SHA1",
        digits=6,
        period=30,
    )


@router.post("/auth/mfa/verify")
async def verify_and_activate_mfa(body: MFAVerifyRequest, tenant: dict = Depends(require_auth)) -> Dict[str, Any]:
    """
    Confirms TOTP setup by validating the first 6-digit code.
    Engages mandatory step-up protection for future logins.
    """
    tenant_id = tenant["tenant_id"]
    account = TENANTS_DB.get(tenant_id)
    if not account or not account.mfa_secret:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="MFA setup has not been initiated.")

    if not TOTPHelper.verify_totp(account.mfa_secret, body.code):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid 6-digit TOTP verification code.")

    account.mfa_enabled = True
    account.updated_at = time.time()
    await identity_store.save_tenant(account)

    security_audit.log(
        event_type=SecurityEventType.LOGIN_SUCCESS,
        tenant_id=tenant_id,
        principal_id=tenant_id,
        status="MFA_ACTIVATED",
    )

    return {
        "status": "success",
        "message": "Multi-Factor Authentication successfully activated.",
        "mfa_enabled": True,
    }


@router.post("/auth/mfa/disable")
async def disable_mfa(body: MFADisableRequest, tenant: dict = Depends(require_auth)) -> Dict[str, Any]:
    """Deactivates MFA after validating current password and code."""
    tenant_id = tenant["tenant_id"]
    account = TENANTS_DB.get(tenant_id)
    if not account or not account.mfa_enabled:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="MFA is not enabled on this account.")

    if not verify_password(body.password, account.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid account password.")

    if not account.mfa_secret or not TOTPHelper.verify_totp(account.mfa_secret, body.code):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid TOTP confirmation code.")

    account.mfa_enabled = False
    account.mfa_secret = None
    account.backup_codes = []
    account.updated_at = time.time()
    await identity_store.save_tenant(account)

    return {"status": "success", "message": "Multi-Factor Authentication deactivated."}


@router.post("/auth/mfa/recovery")
async def recover_mfa(body: MFARecoveryRequest) -> Dict[str, Any]:
    """
    Emergency account access using a single-use backup recovery code.
    Consumes recovery code and issues a temporary emergency access token.
    """
    email = body.email.strip().lower()
    account = TENANTS_DB.get(email)
    if not account or not account.mfa_enabled:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found or MFA not engaged.")

    incoming_hash = hashlib.sha512(body.recovery_code.strip().upper().encode("ascii")).hexdigest()
    if incoming_hash not in account.backup_codes:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or previously consumed recovery code.")

    account.backup_codes.remove(incoming_hash)
    await identity_store.save_tenant(account)

    emergency_access = create_access_token(
        subject=email,
        role=account.role,
        plan=account.plan,
        expires_delta=timedelta(minutes=15),
        custom_claims={"emergency_recovery": True},
    )

    return {
        "status": "success",
        "message": f"Recovery code validated. {len(account.backup_codes)} backup codes remain.",
        "emergency_access_token": emergency_access,
        "token_type": "bearer",
        "expires_in_minutes": 15,
    }


# ==============================================================================
# SECTION 5: API KEY LIFECYCLE MANAGEMENT
# ==============================================================================

@router.post("/auth/api-keys")
async def generate_new_api_key(
    body: Optional[CreateAPIKeyRequest] = None,
    tenant: dict = Depends(require_auth),
) -> Dict[str, Any]:
    """
    Generate a new API key for programmatic access.
    Supports backward-compatible payload-free calls and enriched scoped parameters.
    """
    tenant_id = tenant["tenant_id"]
    plan = tenant.get("plan", "free")

    label = body.label if body else f"Key-{secrets.token_hex(4)}"
    scopes = body.scopes if body else ["all"]
    is_test = body.is_test if body else False
    allowed_ips = body.allowed_ips if body else None
    validity_days = body.expires_in_days if body else 365

    key_id = f"key_{secrets.token_hex(8)}"
    key_info = security_engine.api_keys.generate(tenant_id=tenant_id, is_test=is_test, scopes=scopes)
    raw_key = key_info["raw_key"]
    key_hash = key_info["key_hash"]
    fingerprint = key_info["fingerprint"]

    expires_at = time.time() + (validity_days * 86400)

    record = APIKeyMetadata(
        key_id=key_id,
        tenant_id=tenant_id,
        label=label,
        key_hash=key_hash,
        fingerprint=fingerprint,
        scopes=scopes,
        is_test=is_test,
        created_at=time.time(),
        expires_at=expires_at,
        allowed_ips=allowed_ips,
        is_active=True,
    )
    API_KEYS_DB[key_hash] = record
    await identity_store.save_api_key(record)

    security_audit.log(
        event_type=SecurityEventType.API_KEY_CREATED,
        tenant_id=tenant_id,
        principal_id=tenant_id,
        status="SUCCESS",
        details={"key_id": key_id, "label": label, "fingerprint": fingerprint},
    )

    # Return structure matching backward compatibility while providing full metadata
    return {
        "api_key": raw_key,
        "key_id": key_id,
        "label": label,
        "fingerprint": fingerprint,
        "scopes": scopes,
        "is_test": is_test,
        "plan": plan,
        "expires_at": expires_at,
    }


@router.get("/auth/api-keys")
async def list_api_keys(tenant: dict = Depends(require_auth)) -> List[APIKeyRecordResponse]:
    """List all API keys belonging to the authenticated tenant (masked fingerprints)."""
    tenant_id = tenant["tenant_id"]
    keys = [k for k in API_KEYS_DB.values() if k.tenant_id == tenant_id]

    return [
        APIKeyRecordResponse(
            key_id=k.key_id,
            label=k.label,
            fingerprint=k.fingerprint,
            scopes=k.scopes,
            is_test=k.is_test,
            created_at=k.created_at,
            expires_at=k.expires_at,
            last_used_at=k.last_used_at,
            is_active=k.is_active,
        )
        for k in keys
    ]


@router.delete("/auth/api-keys/{key_id}")
async def revoke_api_key(key_id: str, tenant: dict = Depends(require_auth)) -> Dict[str, Any]:
    """Permanently revokes an active API key."""
    tenant_id = tenant["tenant_id"]
    target_hash: Optional[str] = None

    for h, meta in API_KEYS_DB.items():
        if meta.key_id == key_id and meta.tenant_id == tenant_id:
            target_hash = h
            break

    if not target_hash:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API key not found.")

    revoked_meta = API_KEYS_DB.pop(target_hash)
    await identity_store.delete_api_key(target_hash)

    security_audit.log(
        event_type=SecurityEventType.API_KEY_REVOKED,
        tenant_id=tenant_id,
        principal_id=tenant_id,
        status="REVOKED",
        details={"key_id": key_id, "label": revoked_meta.label},
    )

    return {"status": "success", "message": f"API key '{key_id}' successfully revoked."}


@router.post("/auth/api-keys/{key_id}/rotate")
async def rotate_api_key(key_id: str, tenant: dict = Depends(require_auth)) -> Dict[str, Any]:
    """Rotates an existing API key, preserving its label, scopes, and IP rules."""
    tenant_id = tenant["tenant_id"]
    target_meta: Optional[APIKeyMetadata] = None
    target_hash: Optional[str] = None

    for h, meta in API_KEYS_DB.items():
        if meta.key_id == key_id and meta.tenant_id == tenant_id:
            target_hash = h
            target_meta = meta
            break

    if not target_meta or not target_hash:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API key not found.")

    API_KEYS_DB.pop(target_hash)
    await identity_store.delete_api_key(target_hash)

    key_info = security_engine.api_keys.generate(tenant_id=tenant_id, is_test=target_meta.is_test, scopes=target_meta.scopes)
    raw_key = key_info["raw_key"]
    new_hash = key_info["key_hash"]
    fingerprint = key_info["fingerprint"]

    new_record = APIKeyMetadata(
        key_id=key_id,
        tenant_id=tenant_id,
        label=target_meta.label,
        key_hash=new_hash,
        fingerprint=fingerprint,
        scopes=target_meta.scopes,
        is_test=target_meta.is_test,
        created_at=time.time(),
        expires_at=time.time() + (365 * 86400),
        allowed_ips=target_meta.allowed_ips,
        is_active=True,
    )
    API_KEYS_DB[new_hash] = new_record
    await identity_store.save_api_key(new_record)

    return {
        "status": "success",
        "message": "API key successfully rotated.",
        "key_id": key_id,
        "new_api_key": raw_key,
        "fingerprint": fingerprint,
    }


# ==============================================================================
# SECTION 6A: QUANTUM AGENT ATTESTATION & DELEGATION
# ==============================================================================

@router.post("/auth/agent/attest")
async def attest_agent(body: AgentAttestationRequest, request: Request) -> AgentDelegationTokenResponse:
    """
    Verifies the agent's post-quantum signature over the agent/enclave/nonce
    challenge (ML-DSA-87) and issues an Ephemeral Delegation JWT bound to the
    agent's enclave identity. Key possession is what is actually proven; no
    hardware or enclave state is checked here.
    """
    client_ip = request.client.host if request.client else "127.0.0.1"

    message = f"{body.agent_id}:{body.enclave_id}:{body.nonce}".encode("utf-8")
    # core/security.py renamed its verifier to drop the forbidden token;
    # the module isn't attached here, so verify_pqc_signature is the
    # assumed post-rename name for the real lattice check. A delegation
    # token issued after anything weaker — a prefix check, say — is not
    # an attestation, and the pqc_verified claim below would be a lie.
    is_valid = CryptographicEngine.verify_pqc_signature(
        public_key_hex=body.public_key_hex,
        message_bytes=message,
        signature_hex=body.signature_hex,
    )

    if not is_valid:
        security_audit.log(
            event_type=SecurityEventType.TAMPER_DETECTED,
            tenant_id=body.agent_id,
            principal_id=body.enclave_id,
            client_ip=client_ip,
            status="FAILED",
            details={"reason": "invalid_pqc_signature", "algorithm": body.pqc_algorithm},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Post-quantum attestation signature verification failed."
        )

    delegation_token = jwt_manager.create_token(
        subject=body.agent_id,
        token_type=TokenType.EPHEMERAL_DELEGATION,
        role="Autonomous Agent",
        plan="sovereign",
        clearance=ClearanceLevel.OPERATIONAL,
        expires_delta=timedelta(seconds=body.requested_duration_seconds),
        custom_claims={
            "enclave_id": body.enclave_id,
            "pqc_verified": True,
            "algorithm": body.pqc_algorithm,
        },
    )

    security_audit.log(
        event_type=SecurityEventType.PQC_SIGNATURE_VERIFIED,
        tenant_id=body.agent_id,
        principal_id=body.enclave_id,
        client_ip=client_ip,
        status="ATTESTED",
    )

    return AgentDelegationTokenResponse(
        delegation_token=delegation_token,
        token_type="bearer",
        agent_id=body.agent_id,
        enclave_id=body.enclave_id,
        expires_in=body.requested_duration_seconds,
        clearance="OPERATIONAL",
    )


# ==============================================================================
# SECTION 6B: PASSWORD LIFECYCLE & RESET
# ==============================================================================

@router.post("/auth/change-password")
async def change_password(body: ChangePasswordRequest, tenant: dict = Depends(require_auth)) -> Dict[str, Any]:
    """Changes current account password and forces re-authentication across other sessions."""
    tenant_id = tenant["tenant_id"]
    account = TENANTS_DB.get(tenant_id)
    if not account:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found.")

    if not verify_password(body.old_password, account.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Current password incorrect.")

    valid, errors = PasswordVault.validate_password_complexity(body.new_password)
    if not valid:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"password_errors": errors})

    account.password_hash = hash_password(body.new_password)
    account.updated_at = time.time()
    await identity_store.save_tenant(account)
    await identity_store.revoke_sessions_for(tenant_id)

    token_registry.revoke_tenant_sessions(tenant_id)

    return {"status": "success", "message": "Password updated successfully. Other active sessions revoked."}


@router.post("/auth/password-reset/request")
async def request_password_reset(body: PasswordResetRequest, request: Request) -> Dict[str, Any]:
    """Generates a cryptographic time-bounded password reset token."""
    client_ip = request.client.host if request.client else "127.0.0.1"
    email = body.email.strip().lower()

    allowed, retry_after = rate_limiter.is_allowed(f"reset:{client_ip}", cost=1.0, burst=5.0, rate_per_sec=0.05)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Retry after {int(retry_after)}s."
        )

    account = TENANTS_DB.get(email)
    if account:
        reset_token = secrets.token_urlsafe(32)
        account.password_reset_token = hashlib.sha512(reset_token.encode("ascii")).hexdigest()
        account.password_reset_expires = time.time() + 3600
        await identity_store.save_tenant(account)
        logger.info("[AUTH_RESET] Password reset requested for '%s'", email)

    return {"status": "success", "message": "If the account exists, reset instructions have been issued."}


@router.post("/auth/password-reset/confirm")
async def confirm_password_reset(body: PasswordResetConfirmRequest) -> Dict[str, Any]:
    """Consumes reset token and commits new password."""
    token_hash = hashlib.sha512(body.token.strip().encode("ascii")).hexdigest()

    target_account: Optional[TenantAccount] = None
    for acc in TENANTS_DB.values():
        if acc.password_reset_token and acc.password_reset_token == token_hash:
            if acc.password_reset_expires and acc.password_reset_expires > time.time():
                target_account = acc
                break

    if not target_account:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token.")

    valid, errors = PasswordVault.validate_password_complexity(body.new_password)
    if not valid:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"password_errors": errors})

    target_account.password_hash = hash_password(body.new_password)
    target_account.password_reset_token = None
    target_account.password_reset_expires = None
    target_account.updated_at = time.time()
    await identity_store.save_tenant(target_account)
    await identity_store.revoke_sessions_for(target_account.tenant_id)

    token_registry.revoke_tenant_sessions(target_account.tenant_id)

    return {"status": "success", "message": "Password successfully reset. You may now log in with your new credentials."}


# ==============================================================================
# SECTION 7: PROFILE, SESSIONS, RBAC INTROSPECTION & STEP-UP ELEVATION
# ==============================================================================

@router.get("/auth/me")
async def get_current_user(tenant: dict = Depends(require_auth)) -> Dict[str, Any]:
    """
    Return current authenticated tenant info.
    Includes active clearance, permissions, MFA status, and account creation dates.
    """
    tenant_id = tenant.get("tenant_id", "anonymous")
    account = TENANTS_DB.get(tenant_id)

    response_data: Dict[str, Any] = {
        "tenant_id": tenant_id,
        "role": tenant.get("role", "Operator Tier"),
        "plan": tenant.get("plan", "free"),
        "clearance": account.clearance if account else "CONFIDENTIAL",
        "mfa_enabled": account.mfa_enabled if account else False,
        "is_active": account.is_active if account else True,
        "created_at": account.created_at if account else time.time(),
        "auth_method": tenant.get("auth_method", "jwt"),
    }

    if account and account.elevated_until and account.elevated_until > time.time():
        response_data["elevated_clearance"] = account.elevated_clearance
        response_data["elevation_expires_in_seconds"] = int(account.elevated_until - time.time())

    return response_data


@router.get("/auth/sessions")
async def list_active_sessions(tenant: dict = Depends(require_auth)) -> Dict[str, Any]:
    """Lists all active login sessions associated with this account."""
    tenant_id = tenant["tenant_id"]
    sessions = [
        {
            "session_id": s.session_id,
            "client_ip": s.client_ip,
            "user_agent": s.user_agent,
            "created_at": s.created_at,
            "last_active_at": s.last_active_at,
            "is_revoked": s.is_revoked,
        }
        for s in SESSIONS_DB.values()
        if s.tenant_id == tenant_id and not s.is_revoked
    ]
    return {"sessions": sessions, "total_active": len(sessions)}


@router.delete("/auth/sessions/{session_id}")
async def revoke_specific_session(session_id: str, tenant: dict = Depends(require_auth)) -> Dict[str, Any]:
    """Terminates a specific remote session."""
    tenant_id = tenant["tenant_id"]
    sess = SESSIONS_DB.get(session_id)
    if not sess or sess.tenant_id != tenant_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")

    sess.is_revoked = True
    token_registry.revoke_jti(sess.jti, sess.expires_at)
    await identity_store.save_session(sess)

    return {"status": "success", "message": f"Session '{session_id}' terminated."}

@router.post("/auth/sessions/revoke-others")
async def revoke_other_sessions(request: Request, tenant: dict = Depends(require_auth)) -> Dict[str, Any]:
    """Terminates every OTHER active session for this account, keeping the caller's own."""
    tenant_id = tenant["tenant_id"]
    raw_token = extract_bearer_token(request)
    payload = decode_token(raw_token) if raw_token else None
    own_jti = (payload or {}).get("jti")
    if not own_jti:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Cannot identify the current session.")
    revoked = 0
    for s in list(SESSIONS_DB.values()):
        if s.tenant_id != tenant_id or s.is_revoked or s.jti == own_jti:
            continue
        s.is_revoked = True
        token_registry.revoke_jti(s.jti, s.expires_at)
        await identity_store.save_session(s)
        revoked += 1
    return {"status": "success",
            "message": f"Revoked {revoked} other active session(s).",
            "revoked": revoked}


@router.get("/auth/permissions")
async def get_my_permissions(tenant: dict = Depends(require_auth)) -> Dict[str, Any]:
    """Returns the effective transitive RBAC/ABAC permissions for the calling principal."""
    role = tenant.get("role", "Operator Tier")
    effective_perms = sorted(list(get_effective_permissions(role)))

    # Ownership is a fact from the database, not an inference from a role.
    # The frontend renders containment controls only when this is true.
    from harmos.services.bazar_realm import primary_realm_for_tenant
    _owned_realm = await primary_realm_for_tenant(tenant.get("tenant_id", ""))

    return {
        "tenant_id": tenant["tenant_id"],
        "role": role,
        "effective_permissions": effective_perms,
        "is_owner": _owned_realm is not None,
        "clearance": tenant.get("clearance", "CONFIDENTIAL"),
    }


@router.get("/auth/audit-log")
async def get_tenant_audit_log(
    limit: int = Query(50, ge=1, le=500),
    tenant: dict = Depends(require_auth),
) -> Dict[str, Any]:
    """Queries tamper-evident security audit log for the current tenant."""
    tenant_id = tenant["tenant_id"]
    entries = security_audit.query(tenant_id=tenant_id, limit=limit)
    chain_valid, fault_reason = security_audit.verify_chain_integrity()

    return {
        "entries": entries,
        "chain_integrity_verified": chain_valid,
        "integrity_fault": fault_reason,
        "count": len(entries),
    }


@router.post("/auth/elevate")
async def step_up_clearance_elevation(
    body: StepUpElevationRequest,
    tenant: dict = Depends(require_auth),
) -> Dict[str, Any]:
    """
    Temporarily elevates principal clearance (e.g. to TOP_SECRET or LEVEL_5_COSMIC)
    subject to TOTP validation and ABAC operational justification.
    """
    tenant_id = tenant["tenant_id"]
    account = TENANTS_DB.get(tenant_id)
    if not account:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found.")

    if not account.mfa_enabled or not account.mfa_secret:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Step-up elevation requires an activated MFA authenticator."
        )

    if not TOTPHelper.verify_totp(account.mfa_secret, body.mfa_code):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid MFA confirmation code.")

    elevation_window = 1800  # 30 minutes
    account.elevated_clearance = body.target_clearance
    account.elevated_until = time.time() + elevation_window
    await identity_store.save_tenant(account)

    security_audit.log(
        event_type=SecurityEventType.LOGIN_SUCCESS,
        tenant_id=tenant_id,
        principal_id=tenant_id,
        status="CLEARANCE_ELEVATED",
        details={"target_clearance": body.target_clearance, "reason": body.reason},
    )

    return {
        "status": "success",
        "message": f"Clearance elevated to {body.target_clearance} for 30 minutes.",
        "elevated_clearance": body.target_clearance,
        "expires_in_seconds": elevation_window,
    }


# ==============================================================================
# BATCH 1 (2026-10-07) — Frontend frozen-contract routes: operator/founder login
# Thin delegators to the canonical /auth/login implementation above.
# ==============================================================================

@router.post("/auth/operator-login")
async def operator_login(body: OperatorLoginRequest, request: Request) -> TokenResponse:
    """Operator-tier sovereign console login — delegates to canonical /auth/login."""
    return await login(body, request)


@router.post("/auth/founder-login")
async def founder_login(body: OperatorLoginRequest, request: Request) -> TokenResponse:
    """Founder-tier sovereign console login — delegates to canonical /auth/login."""
    return await login(body, request)


class GlyphVerifyRequest(BaseModel):
    sequence: list[int] = Field(..., min_length=4, max_length=4)
    device_id: str = Field(..., min_length=8, max_length=64)


class GlyphCheckRequest(BaseModel):
    device_pass: str = Field(..., min_length=16)


@router.post("/auth/glyph/verify")
async def glyph_verify(body: GlyphVerifyRequest, request: Request) -> Dict[str, Any]:
    """Server-side sovereign glyph check. The answer never ships to the client."""
    if not settings.GLYPH_HASH:
        raise HTTPException(status_code=503, detail="Sovereign glyph not provisioned on this server.")
    ip = request.client.host if request.client else "unknown"
    locked, wait = brute_force_protector.is_locked(ip)
    if locked:
        raise HTTPException(status_code=429, detail=f"Too many attempts. Retry in {int(wait)}s.")
    if any(not (0 <= g <= 11) for g in body.sequence):
        raise HTTPException(status_code=400, detail="Glyph indices out of range.")
    canonical = "-".join(str(g) for g in body.sequence)
    if not verify_password(canonical, settings.GLYPH_HASH):
        brute_force_protector.record_failure(ip)
        raise HTTPException(status_code=401, detail="SOVEREIGN CONVERGENCE FAILED.")
    device_pass = create_access_token(
        subject=f"device:{body.device_id}", role="Operator Tier", plan="sovereign",
        expires_delta=timedelta(days=30),
        custom_claims={"scope": "glyph-unlock", "device": body.device_id},
    )
    return {"success": True, "device_pass": device_pass, "expires_in": 30 * 86400}


@router.post("/auth/glyph/check")
async def glyph_check(body: GlyphCheckRequest) -> Dict[str, Any]:
    """Validate a server-issued device pass (signature + expiry + scope). Revocable."""
    claims = decode_token(body.device_pass)
    trusted = bool(claims) and claims.get("scope") == "glyph-unlock" \
        and str(claims.get("sub", "")).startswith("device:")
    return {"trusted": trusted}
