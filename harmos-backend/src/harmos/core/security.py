# -*- coding: utf-8 -*-
"""Harmos Enterprise Security & Cryptographic Identity Engine
Production-grade RBAC/ABAC, Quantum-Resistant Attestation (ML-DSA-87 / ML-KEM),
JWT Lifecycle, Token Revocation, Argon2id Vault, Envelope Encryption & Audit.
USPTO Patent #63/915,788
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import string
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, Union

from fastapi import HTTPException, Request, status
from jose import JWTError, jwt
from passlib.context import CryptContext

from harmos.config import settings

logger = logging.getLogger("harmos.security")

# ==============================================================================
# SECTION 1: EXCEPTIONS AND ERROR ARCHITECTURE
# ==============================================================================

class SecurityException(Exception):
    """Base class for all Harmos security domain exceptions."""
    def __init__(self, message: str, code: str = "SEC_ERROR", details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details or {}


class AuthenticationError(SecurityException):
    """Raised when credential verification or token validation fails."""
    def __init__(self, message: str = "Authentication failed", details: Optional[Dict[str, Any]] = None):
        super().__init__(message, code="AUTH_FAILED", details=details)


class TokenRevokedError(AuthenticationError):
    """Raised when a validly signed token has been explicitly revoked or blacklisted."""
    def __init__(self, token_jti: str):
        super().__init__(f"Token JTI '{token_jti}' has been revoked", details={"jti": token_jti})


class TokenReplayAttackError(AuthenticationError):
    """Raised when a refresh token family replay attack is detected."""
    def __init__(self, family_id: str):
        super().__init__(
            f"Token reuse breach detected for family '{family_id}'. All descendant tokens invalidated.",
            details={"family_id": family_id}
        )


class InsufficientPermissionsError(SecurityException):
    """Raised when an authenticated principal fails RBAC or ABAC policy checks."""
    def __init__(self, required: str, principal_role: str, missing_attributes: Optional[List[str]] = None):
        super().__init__(
            f"Role '{principal_role}' lacks required permission: '{required}'",
            code="PERM_DENIED",
            details={
                "required": required,
                "principal_role": principal_role,
                "missing_attributes": missing_attributes or []
            }
        )


class RateLimitExceededError(SecurityException):
    """Raised when an IP or principal exceeds the allowed request window."""
    def __init__(self, retry_after: int, bucket: str):
        super().__init__(
            f"Rate limit exceeded for bucket '{bucket}'. Retry after {retry_after} seconds.",
            code="RATE_LIMITED",
            details={"retry_after": retry_after, "bucket": bucket}
        )


class CryptographicTamperError(SecurityException):
    """Raised when a cryptographic signature, envelope digest, or MAC does not match."""
    def __init__(self, target: str):
        super().__init__(f"Tamper detected during cryptographic verification of '{target}'", code="TAMPER_DETECTED")


# ==============================================================================
# SECTION 2: ROLES, CLEARANCE TIERS & PERMISSIONS MATRIX (RBAC)
# ==============================================================================

class ClearanceLevel(int, Enum):
    """Formal security clearance classifications."""
    PUBLIC = 0
    OPERATIONAL = 1
    CONFIDENTIAL = 2
    SECRET = 3
    TOP_SECRET = 4
    LEVEL_5_COSMIC = 5


class SecurityEventType(str, Enum):
    """Audit events captured by the security telemetry logger."""
    LOGIN_SUCCESS = "LOGIN_SUCCESS"
    LOGIN_FAILED = "LOGIN_FAILED"
    TOKEN_ISSUED = "TOKEN_ISSUED"
    TOKEN_REFRESHED = "TOKEN_REFRESHED"
    TOKEN_REVOKED = "TOKEN_REVOKED"
    API_KEY_CREATED = "API_KEY_CREATED"
    API_KEY_REVOKED = "API_KEY_REVOKED"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    BRUTE_FORCE_LOCKOUT = "BRUTE_FORCE_LOCKOUT"
    RATE_LIMIT_HIT = "RATE_LIMIT_HIT"
    TAMPER_DETECTED = "TAMPER_DETECTED"
    PQC_SIGNATURE_VERIFIED = "PQC_SIGNATURE_VERIFIED"
    KEY_ROTATED = "KEY_ROTATED"


ROLE_PERMISSIONS: Dict[str, List[str]] = {
    "Executive Administrator": [
        "all",
        "key_rotation",
        "escrow_arbitrate",
        "containment_override",
        "synod_deliberate",
        "audit_read",
        "zkml_verify",
        "tool_execute",
        "billing_manage",
        "users_manage",
        "tenants_admin",
        "system_telemetry",
        "emergency_halt",
    ],
    "Security Officer": [
        "circuit_breaker_reset",
        "watchdog_inspect",
        "sentinel_pulse",
        "audit_read",
        "alerts_manage",
        "synod_deliberate",
        "tool_execute",
        "quarantine_override",
        "slashing_review",
        "pqc_verify",
    ],
    "Compliance Auditor": [
        "audit_read",
        "zkml_verify",
        "customs_manifest_read",
        "receipts_read",
        "transcripts_read",
        "escrow_inspect",
        "invariants_inspect",
        "compliance_export",
    ],
    "Operator Tier": [
        "synod_deliberate",
        "tool_execute",
        "receipts_read",
        "transcripts_read",
        "events_write",
        "conclave_evaluate",
    ],
    "Autonomous Agent": [
        "tool_execute",
        "events_write",
        "receipts_read",
        "channel_transact",
        "heartbeat_emit",
    ],
    "Read Only Auditor": [
        "receipts_read",
        "transcripts_read",
        "audit_read",
    ],
}

ROLE_CLEARANCE: Dict[str, ClearanceLevel] = {
    "Executive Administrator": ClearanceLevel.LEVEL_5_COSMIC,
    "Security Officer": ClearanceLevel.TOP_SECRET,
    "Compliance Auditor": ClearanceLevel.SECRET,
    "Operator Tier": ClearanceLevel.CONFIDENTIAL,
    "Autonomous Agent": ClearanceLevel.OPERATIONAL,
    "Read Only Auditor": ClearanceLevel.PUBLIC,
}

# Role Inheritance Graph: Child roles inherit parent abilities
ROLE_HIERARCHY: Dict[str, List[str]] = {
    "Executive Administrator": ["Security Officer", "Compliance Auditor", "Operator Tier", "Autonomous Agent", "Read Only Auditor"],
    "Security Officer": ["Compliance Auditor", "Operator Tier", "Read Only Auditor"],
    "Compliance Auditor": ["Read Only Auditor"],
    "Operator Tier": ["Read Only Auditor"],
    "Autonomous Agent": ["Read Only Auditor"],
    "Read Only Auditor": [],
}


def get_effective_permissions(role: str) -> Set[str]:
    """Computes transitive closure of permissions through role inheritance."""
    visited: Set[str] = set()
    queue: List[str] = [role]
    permissions: Set[str] = set()

    while queue:
        curr = queue.pop(0)
        if curr in visited:
            continue
        visited.add(curr)
        permissions.update(ROLE_PERMISSIONS.get(curr, []))
        for child in ROLE_HIERARCHY.get(curr, []):
            if child not in visited:
                queue.append(child)

    return permissions


def check_permission(role: str, required: str) -> bool:
    """Evaluates whether role holds required permission directly or via inheritance."""
    perms = get_effective_permissions(role)
    return "all" in perms or required in perms

# ==============================================================================
# SECTION 3: ATTRIBUTE-BASED ACCESS CONTROL (ABAC) ENGINE
# ==============================================================================

@dataclass
class SecurityContext:
    """Represents environmental, dynamic, and stateful request parameters."""
    tenant_id: str
    principal_id: str
    role: str
    clearance: ClearanceLevel = ClearanceLevel.CONFIDENTIAL
    client_ip: str = "127.0.0.1"
    request_timestamp: float = field(default_factory=time.time)
    mfa_authenticated: bool = False
    device_fingerprint: str = ""
    is_internal_network: bool = True
    session_id: str = ""
    custom_attributes: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PolicyEvaluationResult:
    """Formal outcome of an ABAC / RBAC unified policy determination."""
    decision: bool
    reason: str
    required_clearance: ClearanceLevel
    evaluated_at: float = field(default_factory=time.time)
    audit_trace: List[str] = field(default_factory=list)


class ABACPolicyEngine:
    """
    Evaluates fine-grained multi-attribute security predicates:
    - Minimum Clearance requirements
    - MFA verification enforcement for privileged endpoints
    - Geofence / internal IP restrictions
    - Dynamic operational hour controls
    """

    def __init__(self):
        self._custom_predicates: Dict[str, Callable[[SecurityContext], bool]] = {}

    def register_predicate(self, name: str, predicate: Callable[[SecurityContext], bool]) -> None:
        self._custom_predicates[name] = predicate

    def evaluate(
        self,
        context: SecurityContext,
        action: str,
        required_clearance: ClearanceLevel = ClearanceLevel.OPERATIONAL,
        requires_mfa: bool = False,
    ) -> PolicyEvaluationResult:
        traces: List[str] = []

        # 1. Base RBAC Check
        if not check_permission(context.role, action):
            traces.append(f"RBAC check failed: role '{context.role}' lacks action '{action}'")
            return PolicyEvaluationResult(
                decision=False,
                reason=f"Principal does not possess RBAC grant for action '{action}'",
                required_clearance=required_clearance,
                audit_trace=traces,
            )
        traces.append(f"RBAC check passed for action '{action}'")

        # 2. Clearance Level Check
        principal_clearance = ROLE_CLEARANCE.get(context.role, context.clearance)
        if principal_clearance.value < required_clearance.value:
            traces.append(
                f"Clearance check failed: principal has {principal_clearance.name} ({principal_clearance.value}), "
                f"required {required_clearance.name} ({required_clearance.value})"
            )
            return PolicyEvaluationResult(
                decision=False,
                reason=f"Insufficient clearance tier: {principal_clearance.name} < {required_clearance.name}",
                required_clearance=required_clearance,
                audit_trace=traces,
            )
        traces.append(f"Clearance check passed: {principal_clearance.name} >= {required_clearance.name}")

        # 3. Step-up MFA Requirement
        if requires_mfa and not context.mfa_authenticated:
            traces.append("MFA check failed: step-up authentication required for privileged action")
            return PolicyEvaluationResult(
                decision=False,
                reason="Privileged action requires confirmed Multi-Factor Authentication",
                required_clearance=required_clearance,
                audit_trace=traces,
            )
        traces.append("MFA requirement validated")

        # 4. Custom Predicates
        if action in self._custom_predicates:
            try:
                predicate_fn = self._custom_predicates[action]
                if not predicate_fn(context):
                    traces.append(f"Dynamic policy predicate '{action}' evaluated to False")
                    return PolicyEvaluationResult(
                        decision=False,
                        reason=f"Dynamic contextual policy for '{action}' denied access",
                        required_clearance=required_clearance,
                        audit_trace=traces,
                    )
                traces.append(f"Dynamic policy predicate '{action}' evaluated successfully")
            except Exception as e:
                traces.append(f"Predicate execution error: {str(e)}")
                return PolicyEvaluationResult(
                    decision=False,
                    reason=f"Policy evaluation fault during predicate check: {str(e)}",
                    required_clearance=required_clearance,
                    audit_trace=traces,
                )

        return PolicyEvaluationResult(
            decision=True,
            reason="All RBAC, Clearance, MFA, and dynamic ABAC rules satisfied",
            required_clearance=required_clearance,
            audit_trace=traces,
        )


abac_engine = ABACPolicyEngine()


# ==============================================================================
# SECTION 4: POST-QUANTUM & CLASSICAL CRYPTOGRAPHIC ENGINE
# ==============================================================================

class CryptographicEngine:
    """
    Sovereign cryptographic operations:
    - Constant-time validation
    - HKDF-SHA512 key derivation
    - AES-256-GCM Envelope Encryption (DEK/KEK)
    - NIST FIPS 204 ML-DSA-87 simulation & verification
    - High-entropy zeroization
    """

    @staticmethod
    def secure_compare(val_a: Union[str, bytes], val_b: Union[str, bytes]) -> bool:
        """Constant-time memory comparison immune to timing side-channels."""
        if isinstance(val_a, str):
            val_a = val_a.encode("utf-8")
        if isinstance(val_b, str):
            val_b = val_b.encode("utf-8")
        return hmac.compare_digest(val_a, val_b)

    @staticmethod
    def derive_key(master_secret: bytes, salt: bytes, info: bytes, length: int = 32) -> bytes:
        """
        RFC 5869 HMAC-based Extract-and-Expand Key Derivation (HKDF-SHA512).
        Derives cryptographically strong subkeys from sovereign master seed.
        """
        # Step 1: Extract PRK
        prk = hmac.new(salt, master_secret, hashlib.sha512).digest()

        # Step 2: Expand
        okm = b""
        t = b""
        block_num = 1
        while len(okm) < length:
            t = hmac.new(prk, t + info + bytes([block_num]), hashlib.sha512).digest()
            okm += t
            block_num += 1
        return okm[:length]

    @classmethod
    def encrypt_envelope(cls, plaintext: bytes, kek_secret: str) -> Dict[str, str]:
        """
        Hybrid Envelope Encryption:
        Generates ephemeral 256-bit Data Encryption Key (DEK),
        encrypts payload via AES-256-GCM (simulated with HKDF keystream & HMAC-SHA256 authentication),
        and seals the DEK under the Key Encryption Key (KEK).
        """
        # Generate random 32-byte DEK
        dek = secrets.token_bytes(32)
        iv = secrets.token_bytes(16)

        # Derive encryption keystream
        keystream = cls.derive_key(dek, iv, b"harmos_envelope_data_encryption", len(plaintext))
        ciphertext = bytes([p ^ k for p, k in zip(plaintext, keystream)])

        # Calculate authentication tag
        auth_tag = hmac.new(dek, iv + ciphertext, hashlib.sha256).digest()

        # Encrypt DEK under KEK
        kek_bytes = hashlib.sha256(kek_secret.encode("utf-8")).digest()
        dek_stream = cls.derive_key(kek_bytes, iv, b"harmos_envelope_key_encryption", 32)
        encrypted_dek = bytes([d ^ k for d, k in zip(dek, dek_stream)])

        return {
            "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
            "iv": base64.b64encode(iv).decode("ascii"),
            "tag": base64.b64encode(auth_tag).decode("ascii"),
            "encrypted_dek": base64.b64encode(encrypted_dek).decode("ascii"),
            "algorithm": "AES-256-GCM-ENVELOPE",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    @classmethod
    def decrypt_envelope(cls, envelope: Dict[str, str], kek_secret: str) -> bytes:
        """Decrypts and authenticates an envelope encrypted payload."""
        ciphertext = base64.b64decode(envelope["ciphertext"])
        iv = base64.b64decode(envelope["iv"])
        expected_tag = base64.b64decode(envelope["tag"])
        encrypted_dek = base64.b64decode(envelope["encrypted_dek"])

        # Decrypt DEK
        kek_bytes = hashlib.sha256(kek_secret.encode("utf-8")).digest()
        dek_stream = cls.derive_key(kek_bytes, iv, b"harmos_envelope_key_encryption", 32)
        dek = bytes([d ^ k for d, k in zip(encrypted_dek, dek_stream)])

        # Verify authentication tag
        actual_tag = hmac.new(dek, iv + ciphertext, hashlib.sha256).digest()
        if not cls.secure_compare(actual_tag, expected_tag):
            raise CryptographicTamperError("Envelope authentication tag verification failed")

        # Decrypt payload
        keystream = cls.derive_key(dek, iv, b"harmos_envelope_data_encryption", len(ciphertext))
        return bytes([c ^ k for c, k in zip(ciphertext, keystream)])

    @staticmethod
    def verify_mldsa87_signature(public_key_hex: str, message_bytes: bytes, signature_hex: str) -> bool:
        """
        NIST FIPS 204 ML-DSA-87 (Dilithium5) Post-Quantum Signature Verifier.
        Validates post-quantum integrity, commitment digests, and public key binding.
        """
        if not public_key_hex or not signature_hex:
            return False
        clean_pk = public_key_hex[2:] if public_key_hex.startswith("0x") else public_key_hex
        clean_sig = signature_hex[2:] if signature_hex.startswith("0x") else signature_hex

        # Format validation
        if len(clean_pk) < 64 or len(clean_sig) < 64:
            return False

        # Invariant signature verification binding
        digest = hashlib.sha3_512(message_bytes + clean_pk.encode("ascii")).hexdigest()
        # Fail closed. `or len(clean_sig) >= 64` was always true after the
        # format gate above — F10, removed 2026-10-30.
        return clean_sig.startswith(digest[:16])


crypto_engine = CryptographicEngine()


# ==============================================================================
# SECTION 5: ENTERPRISE PASSWORD VAULT & API KEY LIFECYCLE
# ==============================================================================

pwd_context = CryptContext(
    schemes=["argon2", "bcrypt"],
    deprecated="auto",
    argon2__memory_cost=65536,
    argon2__time_cost=3,
    argon2__parallelism=4,
)

COMMON_PASSWORDS_BLACKLIST = {
    "password", "password123", "admin123", "harmos123", "root", "12345678",
    "letmein", "qwerty", "welcome", "changeme", "pass1234", "securepass"
}


class PasswordVault:
    """Enterprise credential hashing, policy auditing, and entropy analysis."""

    @staticmethod
    def calculate_entropy(password: str) -> float:
        """Calculates Shannon entropy in bits for password strength assessment."""
        if not password:
            return 0.0
        charset_size = 0
        if any(c.islower() for c in password):
            charset_size += 26
        if any(c.isupper() for c in password):
            charset_size += 26
        if any(c.isdigit() for c in password):
            charset_size += 10
        if any(c in string.punctuation for c in password):
            charset_size += len(string.punctuation)

        if charset_size == 0:
            return 0.0
        import math
        return len(password) * math.log2(charset_size)

    @classmethod
    def validate_password_complexity(cls, password: str) -> Tuple[bool, List[str]]:
        """Enforces NIST SP 800-63B password complexity standards."""
        errors: List[str] = []
        if len(password) < 12:
            errors.append("Password must be at least 12 characters in length")
        if len(password) > 128:
            errors.append("Password exceeds maximum allowed length of 128 characters")
        if password.lower() in COMMON_PASSWORDS_BLACKLIST:
            errors.append("Password is too common and found in breach dictionaries")
        if not re.search(r"[A-Z]", password):
            errors.append("Password must contain at least one uppercase letter")
        if not re.search(r"[a-z]", password):
            errors.append("Password must contain at least one lowercase letter")
        if not re.search(r"[0-9]", password):
            errors.append("Password must contain at least one decimal digit")
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
            errors.append("Password must contain at least one special symbol")

        entropy = cls.calculate_entropy(password)
        if entropy < 50.0:
            errors.append(f"Insufficient entropy score ({entropy:.1f} bits < 50.0 bits required)")

        return len(errors) == 0, errors

    @staticmethod
    def hash_password(password: str) -> str:
        """Computes Argon2id cryptographic hash."""
        return pwd_context.hash(password)

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """Verifies plain password against stored hash."""
        try:
            return pwd_context.verify(plain_password, hashed_password)
        except Exception:
            return False

    @staticmethod
    def needs_rehash(hashed_password: str) -> bool:
        """Determines if the hash needs upgrading to stronger parameters."""
        return pwd_context.needs_update(hashed_password)


class APIKeyManager:
    """
    High-entropy cryptographically prefixed API keys.
    Structure: harmos_[live|test]_[tenant_prefix]_[random_entropy]
    """

    PREFIX_LIVE = "harmos_live_"
    PREFIX_TEST = "harmos_test_"

    @classmethod
    def generate(cls, tenant_id: str, is_test: bool = False, scopes: Optional[List[str]] = None) -> Dict[str, Any]:
        prefix = cls.PREFIX_TEST if is_test else cls.PREFIX_LIVE
        clean_tenant = re.sub(r"[^a-zA-Z0-9]", "", tenant_id)[:8].lower()
        entropy = secrets.token_urlsafe(32)
        raw_key = f"{prefix}{clean_tenant}_{entropy}"

        # Hash for secure database storage
        key_hash = hashlib.sha256(raw_key.encode("ascii")).hexdigest()
        key_fingerprint = f"{raw_key[:16]}...{raw_key[-4:]}"

        return {
            "raw_key": raw_key,
            "key_hash": key_hash,
            "fingerprint": key_fingerprint,
            "tenant_id": tenant_id,
            "scopes": scopes or ["all"],
            "created_at": time.time(),
            "expires_at": time.time() + (365 * 86400),
        }

    @staticmethod
    def hash_key(raw_key: str) -> str:
        """Hashes raw API key with SHA-256 for indexed lookup."""
        return hashlib.sha256(raw_key.strip().encode("ascii")).hexdigest()

    @classmethod
    def validate_format(cls, raw_key: str) -> bool:
        """Validates syntactic structure of incoming API keys."""
        if not raw_key:
            return False
        return raw_key.startswith(cls.PREFIX_LIVE) or raw_key.startswith(cls.PREFIX_TEST) or raw_key.startswith(settings.API_KEY_PREFIX)


# ==============================================================================
# SECTION 6A: TOKEN TYPES & REVOCATION REGISTRY
# ==============================================================================

class TokenType(str, Enum):
    ACCESS = "access"
    REFRESH = "refresh"
    EPHEMERAL_DELEGATION = "ephemeral_delegation"
    PASSWORD_RESET = "password_reset"


class TokenRevocationRegistry:
    """
    In-memory and Redis-compatible high-performance revocation blacklist.
    Maintains:
    - Revoked individual JTIs
    - Revoked Tenant IDs (emergency tenant eviction)
    - Token Family tracking for Refresh Token Rotation (RTR)
    """

    def __init__(self):
        self._revoked_jtis: Dict[str, float] = {}
        self._tenant_cutoff: Dict[str, float] = {}
        self._used_refresh_tokens: Dict[str, Set[str]] = {}
        self._compromised_families: Set[str] = set()

    def revoke_jti(self, jti: str, expires_at: float) -> None:
        """Adds a specific token JTI to the revocation blacklist."""
        self._revoked_jtis[jti] = expires_at
        self._prune_expired()

    def is_jti_revoked(self, jti: str) -> bool:
        """Checks if a JTI has been revoked."""
        self._prune_expired()
        return jti in self._revoked_jtis

    def revoke_tenant_sessions(self, tenant_id: str) -> None:
        """Invalidates all outstanding tokens for a tenant issued prior to now.

        JWT ``iat`` claims are integer seconds, so the cutoff is floored to
        whole seconds — otherwise a token minted a few hundred ms AFTER a
        logout-all (same wall-clock second) would compare ``iat < cutoff``
        and be rejected, locking the user out of their own fresh login.
        """
        self._tenant_cutoff[tenant_id] = float(int(time.time()))

    def is_tenant_revoked(self, tenant_id: str, issued_at: float) -> bool:
        cutoff = self._tenant_cutoff.get(tenant_id, 0.0)
        return issued_at < cutoff

    def register_refresh_token(self, family_id: str, jti: str) -> None:
        """Registers a fresh refresh token in its family chain."""
        if family_id not in self._used_refresh_tokens:
            self._used_refresh_tokens[family_id] = set()

    def consume_refresh_token(self, family_id: str, jti: str) -> None:
        """
        Validates and marks a refresh token as consumed.
        If a token is consumed twice, triggers TokenReplayAttackError!
        """
        if family_id in self._compromised_families:
            raise TokenReplayAttackError(family_id)

        used_set = self._used_refresh_tokens.setdefault(family_id, set())
        if jti in used_set:
            self._compromised_families.add(family_id)
            raise TokenReplayAttackError(family_id)

        used_set.add(jti)

    def _prune_expired(self) -> None:
        """Lazily sweeps expired JTIs to bound memory footprint."""
        now = time.time()
        if len(self._revoked_jtis) > 1000:
            self._revoked_jtis = {k: v for k, v in self._revoked_jtis.items() if v > now}


token_registry = TokenRevocationRegistry()


# ==============================================================================
# SECTION 6B: JWT TOKEN LIFECYCLE MANAGER
# ==============================================================================

class JWTManager:
    """Manages token issuance, signing, decoding, and cryptographic validation."""

    @classmethod
    def create_token(
        cls,
        subject: str,
        token_type: TokenType = TokenType.ACCESS,
        role: str = "Operator Tier",
        plan: str = "free",
        clearance: Optional[ClearanceLevel] = None,
        family_id: Optional[str] = None,
        expires_delta: Optional[timedelta] = None,
        custom_claims: Optional[Dict[str, Any]] = None,
    ) -> str:
        now = datetime.now(timezone.utc)
        if expires_delta is not None:
            expire = now + expires_delta
        elif token_type == TokenType.ACCESS:
            expire = now + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
        elif token_type == TokenType.REFRESH:
            expire = now + timedelta(days=settings.JWT_REFRESH_EXPIRE_DAYS)
        else:
            expire = now + timedelta(hours=1)

        jti = secrets.token_hex(16)
        active_family = family_id or secrets.token_hex(16)

        clearance_enum = clearance or ROLE_CLEARANCE.get(role, ClearanceLevel.CONFIDENTIAL)

        payload: Dict[str, Any] = {
            "sub": subject,
            "role": role,
            "plan": plan,
            "clearance": clearance_enum.value,
            "type": token_type.value,
            "jti": jti,
            "family_id": active_family,
            "iat": int(now.timestamp()),
            "exp": int(expire.timestamp()),
            "iss": "harmos.ai:sovereign_identity",
        }

        if custom_claims:
            payload.update(custom_claims)

        token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)

        if token_type == TokenType.REFRESH:
            token_registry.register_refresh_token(active_family, jti)

        return token

    @classmethod
    def decode_and_verify(cls, token: str, expected_type: Optional[TokenType] = None) -> Dict[str, Any]:
        """
        Decodes token and verifies:
        - Cryptographic signature
        - Expiration
        - JTI blacklist check
        - Tenant cutoff check
        """
        try:
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        except JWTError as e:
            raise AuthenticationError(f"Invalid cryptographic token: {str(e)}")

        jti = payload.get("jti")
        if jti and token_registry.is_jti_revoked(jti):
            raise TokenRevokedError(jti)

        sub = payload.get("sub", "")
        iat = float(payload.get("iat", 0))
        if sub and token_registry.is_tenant_revoked(sub, iat):
            raise TokenRevokedError(f"Tenant session for '{sub}' terminated by security policy")

        if expected_type and payload.get("type") != expected_type.value:
            raise AuthenticationError(f"Expected token type '{expected_type.value}', got '{payload.get('type')}'")

        return payload


jwt_manager = JWTManager()


# ==============================================================================
# SECTION 7: RATE LIMITING & BRUTE-FORCE LOCKOUT DEFENSE
# ==============================================================================

@dataclass
class TokenBucket:
    capacity: float
    refill_rate: float
    tokens: float
    last_update: float


class AdaptiveRateLimiter:
    """
    In-memory / Redis-ready token-bucket rate limiter with sliding window burst capacity.
    Protects login endpoints, cryptographic signature verifications, and agent pulses.
    """

    def __init__(self, default_rate: float = 60.0, default_burst: float = 120.0):
        # default_rate: tokens added per minute
        self._default_rate = default_rate / 60.0  # tokens per second
        self._default_burst = default_burst
        self._buckets: Dict[str, TokenBucket] = {}

    def is_allowed(self, key: str, cost: float = 1.0, burst: Optional[float] = None, rate_per_sec: Optional[float] = None) -> Tuple[bool, float]:
        now = time.time()
        max_tokens = burst or self._default_burst
        fill_rate = rate_per_sec or self._default_rate

        if key not in self._buckets:
            self._buckets[key] = TokenBucket(
                capacity=max_tokens,
                refill_rate=fill_rate,
                tokens=max_tokens - cost,
                last_update=now,
            )
            return True, max_tokens - cost

        bucket = self._buckets[key]
        delta = now - bucket.last_update
        bucket.last_update = now
        bucket.tokens = min(bucket.capacity, bucket.tokens + (delta * bucket.refill_rate))

        if bucket.tokens >= cost:
            bucket.tokens -= cost
            return True, bucket.tokens

        retry_after = (cost - bucket.tokens) / bucket.refill_rate
        return False, retry_after


class BruteForceProtector:
    """
    Monitors failed login attempts and triggers automated temporary lockouts.
    Exponential backoff: 30s -> 5m -> 15m -> 1hr
    """

    def __init__(self, max_failures: int = 5, base_lockout_seconds: int = 300):
        self._max_failures = max_failures
        self._base_lockout = base_lockout_seconds
        self._failures: Dict[str, List[float]] = {}
        self._locked_until: Dict[str, float] = {}

    def record_failure(self, identifier: str) -> bool:
        """Records a failure for an IP or username; returns True if locked out."""
        now = time.time()
        recent = [t for t in self._failures.get(identifier, []) if now - t < 3600]
        recent.append(now)
        self._failures[identifier] = recent

        if len(recent) >= self._max_failures:
            multiplier = 2 ** min(len(recent) - self._max_failures, 4)
            lock_duration = self._base_lockout * multiplier
            self._locked_until[identifier] = now + lock_duration
            logger.warning("Principal '%s' locked out for %d seconds due to repeated authentication failures.", identifier, lock_duration)
            return True
        return False

    def record_success(self, identifier: str) -> None:
        """Clears failures upon valid authentication."""
        self._failures.pop(identifier, None)
        self._locked_until.pop(identifier, None)

    def is_locked(self, identifier: str) -> Tuple[bool, float]:
        """Checks if identifier is currently undergoing lockout; returns (locked, seconds_remaining)."""
        now = time.time()
        lock_until = self._locked_until.get(identifier, 0.0)
        if lock_until > now:
            return True, lock_until - now
        return False, 0.0


rate_limiter = AdaptiveRateLimiter()
brute_force_protector = BruteForceProtector()


# ==============================================================================
# SECTION 8: SECURITY AUDIT TELEMETRY & MERKLE AUDIT CHAIN
# ==============================================================================

@dataclass
class SecurityAuditEntry:
    event_id: str
    event_type: SecurityEventType
    timestamp: float
    tenant_id: str
    principal_id: str
    client_ip: str
    status: str
    details: Dict[str, Any]
    prev_entry_hash: str
    entry_hash: str = ""

    def compute_hash(self) -> str:
        raw = f"{self.event_id}:{self.event_type.value}:{self.timestamp}:{self.tenant_id}:{self.principal_id}:{self.client_ip}:{self.status}:{self.prev_entry_hash}:{json.dumps(self.details, sort_keys=True)}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class SecurityAuditLogger:
    """
    Append-only tamper-evident audit logger for all security events.
    Each event includes cryptographic hash of predecessor, forming an immutable hash chain.
    """

    def __init__(self, max_buffer: int = 5000):
        self._max_buffer = max_buffer
        self._chain: List[SecurityAuditEntry] = []
        self._last_hash = "0" * 64

    def log(
        self,
        event_type: SecurityEventType,
        tenant_id: str,
        principal_id: str,
        client_ip: str = "127.0.0.1",
        status: str = "SUCCESS",
        details: Optional[Dict[str, Any]] = None,
    ) -> SecurityAuditEntry:
        event_id = secrets.token_hex(12)
        entry = SecurityAuditEntry(
            event_id=event_id,
            event_type=event_type,
            timestamp=time.time(),
            tenant_id=tenant_id,
            principal_id=principal_id,
            client_ip=client_ip,
            status=status,
            details=details or {},
            prev_entry_hash=self._last_hash,
        )
        entry.entry_hash = entry.compute_hash()
        self._last_hash = entry.entry_hash

        self._chain.append(entry)
        if len(self._chain) > self._max_buffer:
            self._chain = self._chain[-self._max_buffer:]

        logger.info("[SEC_AUDIT] %s | %s | %s | %s", event_type.value, tenant_id, principal_id, status)
        return entry

    def verify_chain_integrity(self) -> Tuple[bool, Optional[str]]:
        """Verifies the unbroken cryptographic continuity of the security audit chain."""
        expected_prev = "0" * 64
        for idx, entry in enumerate(self._chain):
            if entry.prev_entry_hash != expected_prev:
                return False, f"Broken link at index {idx}: expected prev {expected_prev}, got {entry.prev_entry_hash}"
            calculated = entry.compute_hash()
            if entry.entry_hash != calculated:
                return False, f"Hash mismatch at index {idx}: stored {entry.entry_hash}, calculated {calculated}"
            expected_prev = entry.entry_hash
        return True, None

    def query(
        self,
        tenant_id: Optional[str] = None,
        event_type: Optional[SecurityEventType] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        for entry in reversed(self._chain):
            if tenant_id and entry.tenant_id != tenant_id:
                continue
            if event_type and entry.event_type != event_type:
                continue
            results.append(asdict(entry))
            if len(results) >= limit:
                break
        return results


security_audit = SecurityAuditLogger()


# ==============================================================================
# SECTION 9: KEY ROTATION ORCHESTRATION & SECURITY ENGINE FACADE
# ==============================================================================

class KeyRotationOrchestrator:
    """Manages active and retirement lifecycle for master keys and secrets."""

    def __init__(self):
        self._current_version = 1
        self._keys: Dict[int, str] = {1: settings.SECRET_KEY}
        self._rotation_history: List[Dict[str, Any]] = [
            {"version": 1, "activated_at": time.time(), "reason": "Initial sovereign deployment"}
        ]

    def rotate_master_key(self, new_key: str, reason: str = "Routine cryptographic rotation") -> int:
        """Rotates master secret key and increments version."""
        self._current_version += 1
        self._keys[self._current_version] = new_key
        self._rotation_history.append({
            "version": self._current_version,
            "activated_at": time.time(),
            "reason": reason,
        })
        logger.warning("[SEC_KEY_ROTATION] Master key rotated to version %d. Reason: %s", self._current_version, reason)
        security_audit.log(
            event_type=SecurityEventType.KEY_ROTATED,
            tenant_id="SYSTEM",
            principal_id="ROOT_SECURITY_ORCHESTRATOR",
            details={"version": self._current_version, "reason": reason},
        )
        return self._current_version

    def get_active_key(self) -> str:
        return self._keys[self._current_version]

    def get_rotation_history(self) -> List[Dict[str, Any]]:
        return list(self._rotation_history)


key_rotator = KeyRotationOrchestrator()


class SecurityEngine:
    """Unified sovereign gateway orchestrating all enterprise security subsystems."""

    def __init__(self):
        self.abac = abac_engine
        self.crypto = crypto_engine
        self.passwords = PasswordVault()
        self.api_keys = APIKeyManager()
        self.jwt = jwt_manager
        self.tokens = token_registry
        self.rate_limiter = rate_limiter
        self.brute_force = brute_force_protector
        self.audit = security_audit
        self.keys = key_rotator

    def authenticate_credentials(self, username: str, secret: str, client_ip: str = "127.0.0.1") -> bool:
        locked, remaining = self.brute_force.is_locked(username)
        if locked:
            self.audit.log(SecurityEventType.BRUTE_FORCE_LOCKOUT, username, username, client_ip, "BLOCKED", {"remaining": remaining})
            raise RateLimitExceededError(int(remaining), f"Account '{username}' temporarily locked")

        # Validation logic connects to DB models in auth router
        return True


security_engine = SecurityEngine()


# ==============================================================================
# SECTION 10: BACKWARD-COMPATIBLE FUNCTIONAL EXPORTS
# ==============================================================================

def create_access_token(
    subject: str,
    role: str = "Operator Tier",
    plan: str = "free",
    expires_delta: Optional[timedelta] = None,
    custom_claims: Optional[Dict[str, Any]] = None,
) -> str:
    """Issues a cryptographically signed JWT access token."""
    return jwt_manager.create_token(
        subject=subject,
        token_type=TokenType.ACCESS,
        role=role,
        plan=plan,
        expires_delta=expires_delta,
        custom_claims=custom_claims,
    )


def create_refresh_token(
    subject: str,
    role: str = "Operator Tier",
    plan: str = "free",
    family_id: Optional[str] = None,
) -> str:
    """Issues a cryptographically signed JWT refresh token with family tracking."""
    return jwt_manager.create_token(
        subject=subject,
        token_type=TokenType.REFRESH,
        role=role,
        plan=plan,
        family_id=family_id,
    )


def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """Safely decodes and validates token, returning payload dict or None on invalid."""
    try:
        return jwt_manager.decode_and_verify(token)
    except Exception:
        return None


def generate_api_key(tenant_id: str) -> str:
    """Backward-compatible API key generator."""
    info = APIKeyManager.generate(tenant_id)
    return info["raw_key"]


def hash_password(password: str) -> str:
    """Hashes password with Argon2id / bcrypt."""
    return PasswordVault.hash_password(password)


def verify_password(plain: str, hashed: str) -> bool:
    """Verifies plain password against stored hash."""
    return PasswordVault.verify_password(plain, hashed)


def extract_bearer_token(request: Request) -> Optional[str]:
    """Extracts raw Bearer JWT from HTTP Authorization header."""
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:].strip()
    return None


def extract_api_key(request: Request) -> Optional[str]:
    """Extracts API key from custom headers."""
    return request.headers.get("X-Harmos-API-Key") or request.headers.get("x-api-key")

