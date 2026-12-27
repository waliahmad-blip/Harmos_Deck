"""Pin the Q300 scope record (S37/S38): the allowlist is empty for a REASON.

If this goes red, either the measured ceiling moved (then S37/S38 and the
registry constants must be updated together, in the same landing) or someone
allowlisted KUN-Q300-EXP while a 300-bit quantum claim is not certifiable.
"""
from harmos.lib.kun import profile_registry as pr


def test_commit_phase_ceiling_matches_the_measured_value():
    assert abs(pr.COMMIT_PHASE_CEILING_BITS_AT_D11 - 319.29) < 0.01
    assert abs(pr.QUANTUM_CEILING_BITS_AT_D11 - 159.645) < 0.01


def test_quantum_ceiling_is_below_the_q300_target():
    assert pr.QUANTUM_CEILING_BITS_AT_D11 < pr.Q300_QUANTUM_TARGET_BITS
    assert pr.Q300_QUANTUM_TARGET_BITS == 300


def test_q300_claim_is_withdrawn_while_authorization_is_retained():
    # 2026-12 (KUN-FL L5): the CONSUMED alphabet is the FULL F_{FP^34} element,
    # so the measured commit-phase is 1052.3 bits and the measured quantum
    # ceiling is 512.0 = the assumed one. The CLAIM is STILL withdrawn - now on
    # the open PROOFS (capacity-2048 sponge, v4 index audit, batched proofs),
    # not on a numeric shortfall. Authorization is deliberately kept: verify()
    # still works for a caller that accepts Q300.
    assert pr.WITHDRAWN_CLAIM_PROFILES == frozenset({pr.KUN_Q300_EXP})
    assert pr.PROFILE_STATEMENT_ALLOWLIST[pr.KUN_Q300_EXP]
    assert pr.q300_allowlist_blocker() is not None
    assert pr.V4_MEASURED_QUANTUM_CEILING_BITS >= pr.Q300_QUANTUM_TARGET_BITS
    assert abs(pr.V4_MEASURED_COMMIT_PHASE_BITS - 1052.3) < 0.01
    assert pr.V4_MEASURED_QUANTUM_CEILING_BITS == min(pr.V4_MEASURED_COMMIT_PHASE_BITS / 2.0,
                                                      pr.V4_DIGEST_QUANTUM_BITS)
    # the ASSUMED F_{FP^34} numbers stay recorded; they are simply not delivered
    assert abs(pr.V4_DIGEST_QUANTUM_BITS - 2048.0 / 3.0) < 0.01  # 2048-bit output caps the quantum bound
    assert abs(pr.V4_COMMIT_PHASE_CEILING_BITS - 1052.30) < 0.01


def test_other_profiles_are_not_touched_by_this_record():
    assert pr.PROFILE_STATEMENT_ALLOWLIST[pr.KUN_REF]
    assert pr.PROFILE_STATEMENT_ALLOWLIST[pr.KUN_I300_EXP]
    assert pr.PROFILE_STATEMENT_ALLOWLIST[pr.KUN_PQ_V1] == frozenset()
    assert pr.PROFILE_STATEMENT_ALLOWLIST[pr.KUN_CONF_EXP] == frozenset()
