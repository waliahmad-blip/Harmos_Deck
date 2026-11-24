# -*- coding: utf-8 -*-
"""Seal failure taxonomy. Every one of these fails closed."""
from __future__ import annotations


class SealError(Exception):
    """Base for every seal refusal."""


class CanonicalizationError(SealError, ValueError):
    """A value has no signed encoding (bool, float drift, unknown type)."""


class SealPayloadError(SealError, ValueError):
    """An envelope field is missing, empty, or over budget."""


class SignerUnavailableError(SealError):
    """No usable delegated key for the plane: absent, revoked, or expired."""


class UnsealedMutationError(SealError):
    """A sealed entity mutated without a staged leaf. The flush aborts."""


class VerificationError(SealError):
    """A chain does not verify."""
