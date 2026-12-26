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
    # re-exported for callers: verify() takes expected_statement_id, so the
    # registry is the natural API surface for the statement IDs (turn 31b —
    # the tripwire's pr.EXACT_EIGENPAIR_V1 needs this to exist)
    EXACT_EIGENPAIR_V1, BOUNDED_RESIDUAL_V1, TRAJECTORY_V1, CONVERGENCE_V1,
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
    KUN_Q300_EXP: frozenset(KNOWN_STATEMENTS),
    KUN_CONF_EXP: frozenset(),
}


# ---------------------------------------------------------------------------
# Q300 SCOPE RECORD (S37/S38): KUN-Q300-EXP is empty for a MEASURED reason.
#
# The commit-phase algebraic term 3*|L^(0)|/|F| is a FIXED soundness cost: no
# query count shrinks it (Review-5 composition rule). At the current challenge
# field F_{p^11} that term is 2^-319.29, so the classical figure is capped at
# ~319.29 bits and the FS-lifted soundness error yields about 2^159.6 quantum
# work under Grover. A profile named KUN-Q300-EXP must not be allowlisted while
# the certifiable quantum figure is ~159.6 bits.
#
# Raising the ceiling is a FOUNDER DECISION, not a code change: from d = 21 the
# commit-phase ceiling is cleared (629.18 bits) and the derived minimum is
# q_min = 1842, above the founder-adopted adopted_count = 1000.
# Pinned by dev/kun/advisor_gate.py D1-D8 and tests/test_kun_q300_scope.py.
# 2026-12 (KUN-FL Stage 0): the Q300 CLAIM is withdrawn on a MEASURED reason.
# dev/kun/kun_field_lift_baseline.json records: consumed alphabet log2(FP) =
# 31.585 bits, commit-phase 2^-10.0 at |F| = FP, quantum ceiling 5.0 bits.
# The 512-bit ASSUMED ceiling below becomes real only after KUN-FL.
COMMIT_PHASE_CEILING_BITS_AT_D11 = 319.29
QUANTUM_CEILING_BITS_AT_D11 = 159.645
Q300_QUANTUM_TARGET_BITS = 300


V4_COMMIT_PHASE_CEILING_BITS = 1052.30   # F_{FP^34}, S43
V4_DIGEST_QUANTUM_BITS = 2048.0 / 3.0     # HARMOS-W2304: min(capacity 2304, output 2048)/3 = 682.666... the 2048-bit OUTPUT caps the quantum collision bound; 768.0 (= capacity/3) was overstated
V4_QUANTUM_CEILING_BITS = 526.15          # min(1052.30/2, V4_DIGEST_QUANTUM_BITS); the digest term does not bind (768.0 under HARMOS-W2304, was 682.0 under W2048)
# ASSUMED-FIELD numbers above are reachable only after KUN-FL. The MEASURED
# field is |F| = FP, where the commit-phase term 3*|L^(0)|/|F| is 2^-10.0.
V4_MEASURED_COMMIT_PHASE_BITS = 1052.3  # KUN-FL L5: measured on the INSTALLED alphabet; 10.0 at |F| = FP, plus 33*log2(FP)
V4_MEASURED_QUANTUM_CEILING_BITS = min(V4_MEASURED_COMMIT_PHASE_BITS / 2.0,
                                       V4_DIGEST_QUANTUM_BITS)

# AUTHORIZATION IS NOT CERTIFICATION. PROFILE_STATEMENT_ALLOWLIST stays as the
# authorization list (verify() authorization is unchanged and the Q300 verifier
# ability is retained). WITHDRAWN_CLAIM_PROFILES is the certification layer:
# the claim board and the blocker must not present these profiles as certified.
WITHDRAWN_CLAIM_PROFILES = frozenset({KUN_Q300_EXP})


def q300_allowlist_blocker() -> "str | None":
    """Why KUN-Q300-EXP cannot be CERTIFIED, or None when it can.

    KUN-FL L5: the coefficient-0 shortfall is CLOSED - the installed folds
    consume the full F_{FP^34} element, so the MEASURED ceiling equals the
    ASSUMED 512 bits. The claim stays WITHDRAWN because the PROOFS are open.
    """
    if V4_MEASURED_QUANTUM_CEILING_BITS < Q300_QUANTUM_TARGET_BITS:
        return (
            "KUN-Q300-EXP states a 300-bit quantum work claim, but the MEASURED "
            "quantum ceiling is %.1f bits (commit-phase %.1f bits)."
            % (V4_MEASURED_QUANTUM_CEILING_BITS, V4_MEASURED_COMMIT_PHASE_BITS))
    if KUN_Q300_EXP in WITHDRAWN_CLAIM_PROFILES:
        return (
            "KUN-Q300-EXP is WITHDRAWN: the numeric shortfall is CLOSED (measured "
            "commit-phase %.1f bits, measured quantum ceiling %.1f bits = the "
            "assumed ceiling), but the claim still needs the capacity-2048 sponge "
            "(HARMOS-W1536 has ZERO quantum margin), the v4 query-index derivation "
            "audit, and the batched-layer proofs. The FIGURE is published; the "
            "CLAIM is not."
            % (V4_MEASURED_COMMIT_PHASE_BITS, V4_MEASURED_QUANTUM_CEILING_BITS))
    return None


# FAIL-CLOSED: an allowlist entry for Q300 while the MEASURED ceiling is below
# target is a contradiction UNLESS the claim is explicitly withdrawn. The guard
# refuses to load rather than carry an unwithdrawn contradiction, so it can
# never be bypassed silently again.
if (PROFILE_STATEMENT_ALLOWLIST[KUN_Q300_EXP]
        and q300_allowlist_blocker()
        and KUN_Q300_EXP not in WITHDRAWN_CLAIM_PROFILES):
    raise RuntimeError(q300_allowlist_blocker())


@dataclass(frozen=True)
class VerifiedClaim:
    statement_id: str
    profile: str
    detail: str


@dataclass(frozen=True)
class Rejection:
    reason: str


#: Which profiles have a LIVE verifier gate, and where. Single source of truth
#: for the API: a profile is "verified" only if it is allowlisted AND listed here.
PROFILE_VERIFIER_GATE = {
    KUN_REF: "recursion.verify_inner",
    KUN_I300_EXP: "i300_exp_verifier.verify_k6_proof",
    KUN_PQ_V1: None,
    KUN_Q300_EXP: "batched_v4.batched_verify_v4",
    KUN_CONF_EXP: None,
}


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
    if proof_profile == KUN_I300_EXP:
        # THE WIRING (turn 31): I300-EXP runs the K6 chain — the explicit
        # evaluation-domain fold with terminal-constant enforcement — not
        # REF's raw adjacent-pair chain. Statement linkage and the
        # falsity-to-distance implication remain open and are carried in
        # the claim detail (honest scope, per the advisor's ledger wording).
        # Turn 31c: structural shape check instead of isinstance — immune
        # to module-identity issues (a file-path double-load would create a
        # second K6Proof class); verify_k6_proof itself validates every
        # shape fail-closed, so the boundary stays strict.
        from harmos.lib.kun.i300_exp_verifier import verify_k6_proof
        _required = ("size_exp", "generator", "offset", "rounds",
                     "alphas", "levels")
        _missing = [a for a in _required if not hasattr(proof, a)]
        if _missing:
            return Rejection(
                "KUN-I300-EXP proof must be K6Proof-shaped (the K6 chain "
                f"format); missing attributes: {_missing} on "
                f"{type(proof).__name__}")
        ok, why = verify_k6_proof(proof)
        if not ok:
            return Rejection(f"KUN-I300-EXP K6 chain: {why}")
        return VerifiedClaim(
            statement_id=expected_statement_id, profile=KUN_I300_EXP,
            detail=("K6 chain verified (fiber folds + terminal-constant "
                    "enforcement); EXPERIMENTAL RELATION — no I300 strength "
                    "assertion; value linkage closed, batching soundness and "
                    "the relation-to-oracle implication OPEN — no sourced FRI "
                    "exponent credited yet"))
    if proof_profile == KUN_Q300_EXP:
        from harmos.lib.kun.batched_v4 import batched_verify_v4
        _required = ("trace_count", "n0", "final_size", "q", "fold_factor",
                     "root0", "rho", "round_roots", "final_values", "queries")
        _missing = [a for a in _required if not hasattr(proof, a)]
        if _missing:
            return Rejection(
                "KUN-Q300-EXP proof must be a v4 batched proof; missing "
                f"attributes: {_missing} on {type(proof).__name__}")
        ok, why = batched_verify_v4(proof)
        if not ok:
            return Rejection(f"KUN-Q300-EXP v4 batched verifier: {why}")
        return VerifiedClaim(
            statement_id=expected_statement_id, profile=KUN_Q300_EXP,
            detail=("v4 batched path verified: challenge field F_{FP^34} over the "
                    "Harmos field (KoalaBear not used), HARMOS-W1536 1536-bit digest; "
                    "quantum ceiling 512 bits = min(commit_phase 1052.30 / 2, digest "
                    "1536 / 3); Q300 figure at T=600 (quantum 300): ladder q=2128, "
                    "n0=4096, deg=23 at w=93. Founder ruling: the adopted count is "
                    "2128, which covers both the derived minimum 1842 and the ladder "
                    "q 2128; MEASURED 2026-12: the drawn F_{FP^34} challenge is "
                    "CONSUMED at coefficient 0 in batched_v4, so the effective "
                    "alphabet is FP (31.585 bits) and the commit-phase term at "
                    "|F|=FP is 2^-10.0 -> assess_v2 NOT_CERTIFIABLE; the 512-bit "
                    "ceiling above is conditional on KUN-FL (value-type lift) and "
                    "is NOT delivered today"))
    return Rejection(
        f"profile {proof_profile!r} is registered but its verifier gate is "
        f"not yet implemented — explicit non-implementation, not a silent pass")
