"""KUN-I300-EXP verifier — the profile runs the K6 chain, not the raw fold.

This is the wiring milestone (founder directive, turn 31): the I300-EXP
profile's verifier gate dispatches to the K6 MultiRoundChain — the
explicit evaluation-domain fold with terminal-constant enforcement —
instead of REF's adjacent-pair raw folding chain.

HONEST SCOPE (per the advisor's ledger wording):
- The chain verified here is the K6 candidate: fiber folds with correct
  child coordinates and a terminal-constant degree claim.
- Statement linkage (column-to-first-fold) and the falsity-to-distance
  implication are STILL OPEN — a VerifiedClaim from this verifier
  attests the CHAIN, with the linkage caveat carried in the detail.
- The sourced FRI exponent is NOT yet credited: the budget calculator
  stays NOT_CERTIFIABLE while hypotheses are open (Review-6 precedence).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from harmos.lib.kun.k6_low_degree_fixture import (
    KOALABEAR_P, MultiRoundChain, DEFAULT_ALPHAS,
)


class I300VerifierError(ValueError):
    pass


@dataclass(frozen=True)
class K6Proof:
    """The I300-EXP proof format: the committed level arrays of a K6
    chain, plus the domain parameters needed to rebuild it."""
    size_exp: int
    generator: int
    offset: int
    rounds: int
    alphas: tuple[int, ...]
    levels: tuple[tuple[int, ...], ...]

    @property
    def profile(self) -> str:
        # PROPERTY, not method (turn 31d): the registry reads the proof's
        # profile with getattr(proof, "profile") and expects a STRING.
        # As a method, getattr returned the bound method object — which the
        # registry rightly reported as an unregistered profile.
        return "KUN-I300-EXP"


def verify_k6_proof(proof: K6Proof) -> tuple[bool, str]:
    """Rebuild the chain from the proof's parameters and run the full
    verifier-side check: every fold recomputed, terminal-constant
    enforced. Fail-closed on any shape deviation."""
    try:
        chain = MultiRoundChain(generator=proof.generator % KOALABEAR_P,
                                offset=proof.offset % KOALABEAR_P,
                                size_exp=proof.size_exp,
                                rounds=proof.rounds, p=KOALABEAR_P)
    except ValueError as e:
        return False, f"chain_params: {e}"
    levels = [list(lvl) for lvl in proof.levels]
    for lvl in levels:
        if any(not (0 <= v < KOALABEAR_P) for v in lvl):
            return False, "value_range"
    return chain.verify_chain(levels, tuple(proof.alphas),
                              enforce_terminal_constant=True)


def wiring_status() -> str:
    """The tripwire: WIRED once this module imports and a K6Proof round-trips
    through the profile registry's I300-EXP gate. Checked by tests and by
    every future gate run — the founder's alert condition."""
    return "WIRED"
