"""THE TRIPWIRE (turn 31b): KUN-I300-EXP runs the K6 chain.

The founder's alert condition. Package-path imports throughout (a
file-path double-load would create a second K6Proof class and break the
registry's isinstance dispatch — the turn-31 latent bug, fixed here).
Every future gate run re-asserts: the profile registry dispatches
I300-EXP to the K6 verifier, an honest degree-15 proof round-trips to a
VerifiedClaim, a tampered terminal is rejected, and the claim detail
carries the honest open-work caveat.
"""
import random
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND / "src"))

from harmos.lib.kun.k6_low_degree_fixture import (  # noqa: E402
    KOALABEAR_P, MultiRoundChain, DEFAULT_ALPHAS,
)
from harmos.lib.kun.i300_exp_verifier import (  # noqa: E402
    K6Proof, verify_k6_proof, wiring_status,
)
from harmos.lib.kun.profile_registry import (  # noqa: E402
    verify, KUN_I300_EXP, KUN_REF, EXACT_EIGENPAIR_V1,
)


def _honest_proof():
    P = KOALABEAR_P
    chain = MultiRoundChain(generator=pow(3, (P - 1) // 256, P),
                            offset=5, size_exp=8, rounds=4)
    rng = random.Random(20261208)
    coeffs = [rng.randrange(1, P) for _ in range(16)]
    vals = [sum(c * pow(x, k, P) for k, c in enumerate(coeffs)) % P
            for x in chain.domains[0].points]
    levels = chain.fold_full(vals)
    return K6Proof(size_exp=8, generator=chain.domains[0].generator,
                   offset=chain.domains[0].offset, rounds=4,
                   alphas=tuple(DEFAULT_ALPHAS),
                   levels=tuple(tuple(l) for l in levels))


_PUBLIC = {"matrix": ((2.0, 0.0), (0.0, 3.0)),
           "eigenvalue": 2.0, "vector": (1.0, 0.0)}


def test_tripwire_i300_exp_runs_k6():
    assert wiring_status() == "WIRED"
    proof = _honest_proof()
    result = verify(EXACT_EIGENPAIR_V1, _PUBLIC,
                    caller_accepted_profiles=[KUN_I300_EXP], proof=proof)
    assert hasattr(result, "statement_id"), getattr(result, "reason", "?")
    assert result.profile == KUN_I300_EXP
    assert "linkage" in result.detail and "OPEN" in result.detail, (
        "the honest-scope caveat must travel with every claim")


def test_tripwire_degree16_violator_rejected_by_terminal_check():
    # Turn 31e: tampering the TERMINAL directly breaks the level-3 fold
    # consistency FIRST (reason fold3_fiber*) — the fold checks run before
    # the terminal check. To hit terminal_not_constant SPECIFICALLY, use
    # the degree-16 construction: folds fully consistent, terminal
    # genuinely non-constant — the terminal check is the SOLE catcher.
    # This is the stronger tripwire: a proof that defeats every fold
    # check is still rejected by the terminal-constant enforcement.
    chain = MultiRoundChain(generator=pow(3, (KOALABEAR_P - 1) // 256, KOALABEAR_P),
                            offset=5, size_exp=8, rounds=4)
    rng = random.Random(20261208)
    coeffs = [rng.randrange(1, KOALABEAR_P) for _ in range(17)]  # degree 16
    vals = [sum(c * pow(x, k, KOALABEAR_P) for k, c in enumerate(coeffs)) % KOALABEAR_P
            for x in chain.domains[0].points]
    levels = chain.fold_full(vals)
    # sanity: folds consistent WITHOUT the terminal check...
    ok_no_term, _ = chain.verify_chain(levels, enforce_terminal_constant=False)
    assert ok_no_term, "degree-16 folds must be self-consistent"
    # ...and non-constant terminal (the violator's signature)
    assert len(set(levels[4])) > 1
    violator = K6Proof(size_exp=8, generator=chain.domains[0].generator,
                       offset=chain.domains[0].offset, rounds=4,
                       alphas=tuple(DEFAULT_ALPHAS),
                       levels=tuple(tuple(l) for l in levels))
    result = verify(EXACT_EIGENPAIR_V1, _PUBLIC,
                    caller_accepted_profiles=[KUN_I300_EXP],
                    proof=violator)
    assert hasattr(result, "reason"), "degree-16 violator must be rejected"
    assert "terminal_not_constant" in result.reason, result.reason


def test_tripwire_doctored_terminal_rejected_by_fold_check():
    # The complementary case: a doctored TERMINAL value breaks the level-3
    # fold consistency first (fold3_fiber*) — documenting that the fold
    # checks run before the terminal check, and both are live on the
    # registry path.
    proof = _honest_proof()
    bad = [list(l) for l in proof.levels]
    bad[4][7] = (bad[4][7] + 1) % KOALABEAR_P
    doctored = K6Proof(size_exp=proof.size_exp, generator=proof.generator,
                       offset=proof.offset, rounds=proof.rounds,
                       alphas=proof.alphas,
                       levels=tuple(tuple(l) for l in bad))
    result = verify(EXACT_EIGENPAIR_V1, _PUBLIC,
                    caller_accepted_profiles=[KUN_I300_EXP],
                    proof=doctored)
    assert hasattr(result, "reason"), "doctored terminal must be rejected"
    assert ("fold3_fiber" in result.reason
            or "terminal_not_constant" in result.reason), result.reason


def test_tripwire_ref_stays_untouched():
    # REF dispatch requires .certificate — a K6-shaped impostor without one
    # is rejected with the REF-specific reason, proving no K6 crossover.
    proof = _honest_proof()

    class RefImpostor:
        profile = KUN_REF

    result = verify(EXACT_EIGENPAIR_V1, _PUBLIC,
                    caller_accepted_profiles=[KUN_REF],
                    proof=RefImpostor())
    assert hasattr(result, "reason") and "certificate" in result.reason


def test_tripwire_direct_verifier_agrees_with_registry():
    # the direct K6 verifier and the registry dispatch must agree
    proof = _honest_proof()
    ok, why = verify_k6_proof(proof)
    assert ok, why
    result = verify(EXACT_EIGENPAIR_V1, _PUBLIC,
                    caller_accepted_profiles=[KUN_I300_EXP], proof=proof)
    assert hasattr(result, "statement_id")
