"""Statement kernel + profile registry tests (advisor architecture, turn 19).

Covers the build-order item-2 explicit edges: zero-vector rejection for the
exact-eigenpair statement, threshold-equality acceptance for the bounded-
residual statement, and the authorization rule: a proof that IDENTIFIES a
profile the caller does not accept is REJECTED.
"""
import pytest

from harmos.lib.kun.statement_kernel import (
    StatementKernelError, validate_public_inputs, residual_squared,
    EXACT_EIGENPAIR_V1, BOUNDED_RESIDUAL_V1, CONVERGENCE_V1,
)
from harmos.lib.kun.profile_registry import (
    verify, KUN_REF, KUN_I300_EXP, KUN_Q300_EXP, KUN_CONF_EXP,
)


M = ((2.0, 0.0), (0.0, 3.0))


def test_unknown_statement_id_rejected():
    with pytest.raises(StatementKernelError):
        validate_public_inputs("kun-mystery-v9", matrix=M)


def test_zero_vector_explicitly_rejected_for_exact_eigenpair():
    with pytest.raises(StatementKernelError, match="NONZERO"):
        validate_public_inputs(EXACT_EIGENPAIR_V1, matrix=M,
                               eigenvalue=2.0, vector=(0.0, 0.0))


def test_exact_eigenpair_happy_path():
    pis = validate_public_inputs(EXACT_EIGENPAIR_V1, matrix=M,
                                 eigenvalue=2.0, vector=(1.0, 0.0))
    assert pis.statement_id == EXACT_EIGENPAIR_V1


def test_threshold_equality_accepts_documented_semantics():
    # v=(1,0), ev=2 -> residual = 0 exactly; ANY tau >= 0 accepts, and the
    # equality edge (residual == tau) is accepting by the documented <= rule.
    pis = validate_public_inputs(BOUNDED_RESIDUAL_V1, matrix=M,
                                 eigenvalue=2.0, vector=(1.0, 0.0), tau=0.0)
    rs = residual_squared(pis.matrix, pis.vector, pis.eigenvalue)
    assert rs == 0.0 and rs <= pis.tau


def test_convergence_v1_reserved_accepts_nothing():
    with pytest.raises(StatementKernelError, match="RESERVED"):
        validate_public_inputs(CONVERGENCE_V1, operator_steps=3)


class _Proof:
    def __init__(self, profile):
        self.profile = profile


def test_identification_is_not_authorization():
    # Proof SAYS KUN-I300-EXP; caller only accepts KUN-REF -> rejected.
    r = verify(EXACT_EIGENPAIR_V1, {"matrix": M, "eigenvalue": 2.0,
                                    "vector": (1.0, 0.0)},
               caller_accepted_profiles=[KUN_REF],
               proof=_Proof(KUN_I300_EXP))
    assert hasattr(r, "reason") and "does not accept" in r.reason


def test_unregistered_profile_rejected_both_sides():
    r = verify(EXACT_EIGENPAIR_V1, {"matrix": M, "eigenvalue": 2.0,
                                    "vector": (1.0, 0.0)},
               caller_accepted_profiles=["ACME-PQ"],
               proof=_Proof("ACME-PQ"))
    assert hasattr(r, "reason") and "unregistered" in r.reason


def test_ref_profile_without_live_verifier_gate_is_explicit():
    # KUN-CONF-EXP is registered but allowlists nothing yet: the rejection
    # must NAME the non-implementation, never pass silently.
    # KUN-Q300-EXP now HAS a live v4 verifier, so it is no longer the vehicle
    # for this check; a bare Q300 proof must still be rejected on SHAPE.
    r = verify(EXACT_EIGENPAIR_V1, {"matrix": M, "eigenvalue": 2.0,
                                    "vector": (1.0, 0.0)},
               caller_accepted_profiles=[KUN_CONF_EXP],
               proof=_Proof(KUN_CONF_EXP))
    assert hasattr(r, "reason") and "allowlist" in r.reason
    r2 = verify(EXACT_EIGENPAIR_V1, {"matrix": M, "eigenvalue": 2.0,
                                     "vector": (1.0, 0.0)},
                caller_accepted_profiles=[KUN_Q300_EXP],
                proof=_Proof(KUN_Q300_EXP))
    assert hasattr(r2, "reason") and "v4 batched proof" in r2.reason
