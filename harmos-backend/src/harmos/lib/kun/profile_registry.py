"""KUN profile registry — the advisor's logical boundary made executable.

Profiles (advisor-authored):
  KUN-REF       reproducible correctness baseline; no numerical claim
  KUN-I300-EXP  total false-acceptance <= 2^-300 for bounded sizes (research)
  KUN-PQ-v1     reviewed noninteractive post-quantum argument (when it exists)
  KUN-Q300-EXP  stated quantum work at stated forgery probability (later)
  KUN-CONF-EXP  masked-profile soundness + full-view ZK argument (later)

API shape (advisor): verify(expected_statement_id, expected_public_inputs,
caller_accepted_profiles, proof_bytes) -> verified_claim or reject.
THE PROOF MAY IDENTIFY ITS PROFILE; IT NEVER AUTHORIZES IT. Authorization
comes only from caller_accepted_profiles ∩ registry policy.
"""
from __future__ import annotations

from dataclasses import dataclass

from harmos.lib.kun.statement_kernel import (
    StatementKernelError, validate_public_inputs, KNOWN_STATEMENTS,
)

KUN_REF = "KUN-REF"
KUN_I300_EXP = "KUN-I300-EXP"
KUN_PQ_V1 = "KUN-PQ-v1"
KUN_Q300_EXP = "KUN-Q300-EXP"
KUN_CONF_EXP = "KUN-CONF-EXP"

REGISTERED_PROFILES = {KUN_REF, KUN_I300_EXP, KUN_PQ_V1, KUN_Q300_EXP, KUN_CONF_EXP}

#: Which statements each profile is ALLOWED to carry today. Honest scope:
#: only KUN-REF has a live verifier path (recursion.verify_inner for
#: certificates); the experimental profiles route to explicit
#'not-yet-implemented' verdicts until their gates exist.
PROFILE_STATEMENT_ALLOWLIST = {
    KUN_REF: frozenset(KNOWN_STATEMENTS),
    KUN_I300_EXP: frozenset(KNOWN_STATEMENTS),
    KUN_PQ_V1: frozenset(),
    KUN_Q300_EXP: frozenset(),
    KUN_CONF_EXP: frozenset(),
}


@dataclass(frozen=True)
class VerifiedClaim:
    statement_id: str
    profile: str
    detail: str


@dataclass(frozen=True)
class Rejection:
    reason: str


def verify(expected_statement_id: str, expected_public_inputs: dict,
           caller_accepted_profiles, proof) -> "VerifiedClaim | Rejection":
    """Advisor API shape. The proof object may carry .profile (identification);
    authorization is decided HERE, from caller_accepted_profiles."""
    try:
        pis = validate_public_inputs(expected_statement_id, **expected_public_inputs)
    except StatementKernelError as e:
        return Rejection(f"statement kernel: {e}")
    accepted = set(caller_accepted_profiles or ())
    unknown = accepted - REGISTERED_PROFILES
    if unknown:
        return Rejection(f"caller accepts unregistered profile(s): {sorted(unknown)}")
    proof_profile = getattr(proof, "profile", None)
    if proof_profile is None:
        return Rejection("proof does not identify a profile")
    if proof_profile not in REGISTERED_PROFILES:
        return Rejection(f"proof identifies unregistered profile: {proof_profile!r}")
    # AUTHORIZATION IS THE CALLER'S, EXERCISED THROUGH THE REGISTRY:
    if proof_profile not in accepted:
        return Rejection(
            f"proof identifies profile {proof_profile!r} which the caller "
            f"does not accept — identification is not authorization")
    if expected_statement_id not in PROFILE_STATEMENT_ALLOWLIST[proof_profile]:
        return Rejection(
            f"profile {proof_profile!r} is not yet allowlisted for statement "
            f"{expected_statement_id!r}")
    # Dispatch: only KUN-REF has a live verifier today (honest scope).
    if proof_profile == KUN_REF:
        from harmos.lib.kun.recursion import verify_inner
        cert = getattr(proof, "certificate", None)
        if cert is None:
            return Rejection("KUN-REF proof carries no certificate")
        ok, why = verify_inner(cert)
        if not ok:
            return Rejection(f"KUN-REF verifier: {why}")
        return VerifiedClaim(statement_id=expected_statement_id,
                             profile=KUN_REF, detail=why)
    return Rejection(
        f"profile {proof_profile!r} is registered but its verifier gate is "
        f"not yet implemented — explicit non-implementation, not a silent pass")
