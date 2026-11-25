# -*- coding: utf-8 -*-
"""The unified Harmos seal. Public surface only."""
from __future__ import annotations

from harmos.lib.seal.canonical import (
    NONE_MARKER,
    canonical_bytes,
    normalize_money,
    normalize_snapshot,
    normalize_timestamp,
    normalize_value,
    payload_digest,
    require_str,
    state_digest,
)
from harmos.lib.seal.envelope import (
    ACTOR_TYPES,
    GENESIS_PREV,
    PLANES,
    REQUIRED_EVENT_FIELDS,
    SEAL_EVENT_ALGORITHM,
    SEAL_EVENT_CONTEXT,
    SEAL_EVENT_DIGEST,
    SEAL_EVENT_DOMAIN,
    SEAL_EVENT_VERSION,
    SEAL_STATE_SCHEMA_VERSION,
    build_envelope,
    leaf_hash,
)
from harmos.lib.seal.exceptions import (
    CanonicalizationError,
    SealError,
    SealPayloadError,
    SignerUnavailableError,
    UnsealedMutationError,
    VerificationError,
)
from harmos.lib.seal.guard import (
    TARGETS_KEY,
    guard_enabled,
    install_guard,
)
from harmos.lib.seal.mixin import (
    SEALED_REGISTRY,
    SealedEntityMixin,
    sealed_classes,
)
from harmos.lib.seal.verifier import (
    LEGACY_UNSEALED,
    TAMPERED,
    VERIFIED,
    SealVerifier,
    VerificationResult,
)
from harmos.lib.seal.writer import ActorContext, CausalRef, SealWriter
from harmos.lib.seal.models import (
    PlaneCutoverModel,
    SealEventModel,
    SealStreamModel,
)

__all__ = [
    "NONE_MARKER", "canonical_bytes", "normalize_money", "normalize_snapshot",
    "normalize_timestamp", "normalize_value", "payload_digest", "require_str",
    "state_digest",
    "ACTOR_TYPES", "GENESIS_PREV", "PLANES", "REQUIRED_EVENT_FIELDS",
    "SEAL_EVENT_ALGORITHM", "SEAL_EVENT_CONTEXT", "SEAL_EVENT_DIGEST",
    "SEAL_EVENT_DOMAIN", "SEAL_EVENT_VERSION", "SEAL_STATE_SCHEMA_VERSION",
    "build_envelope", "leaf_hash",
    "CanonicalizationError", "SealError", "SealPayloadError",
    "SignerUnavailableError", "UnsealedMutationError", "VerificationError",
    "PlaneCutoverModel", "SealEventModel", "SealStreamModel",
    "TARGETS_KEY", "guard_enabled", "install_guard",
    "SEALED_REGISTRY", "SealedEntityMixin", "sealed_classes",
    "LEGACY_UNSEALED", "TAMPERED", "VERIFIED", "SealVerifier",
    "VerificationResult",
    "ActorContext", "CausalRef", "SealWriter",
]
