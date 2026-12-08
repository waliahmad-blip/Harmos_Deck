"""Sourced FRI soundness arithmetic — Theorem 3.3 (ECCC TR17-134 rev2).

Implements the PROVEN per-query bound exactly as stated (eq. 8-10) and
exposes the honest comparison against the repo's blowup^-n_q convention.
Doctrine: the 132-bit convention corresponds to Conjecture 3.4 at maximal
distance — a CONJECTURE. This module never presents it as proven.
"""
from __future__ import annotations

import math

KOALABEAR_P = 2130706433


def sourced_fri_soundness(eta: int, log2_n: int, log2_f: float,
                          ell: int = 33, rho_num: int = 1, rho_den: int = 16,
                          target_bits: int = 300) -> dict:
    rho = rho_num / rho_den
    n = 2.0 ** log2_n
    f = 2.0 ** log2_f
    delta0_prime = (1 - 3 * rho - (2 ** eta) / math.sqrt(n)) / 4
    a = 1 - delta0_prime
    query_bits = -ell * math.log2(a)
    commit_frac = 3 * n / f
    commit_bits = -math.log2(commit_frac) if commit_frac < 1 else float("-inf")
    total_frac = commit_frac + a ** ell
    total_bits = -math.log2(total_frac) if 0 < total_frac < 1 else float("-inf")
    return {
        "eta": eta,
        "log2_n": log2_n,
        "log2_f": round(log2_f, 2),
        "delta0_prime": delta0_prime,
        "per_chain_acceptance_a": a,
        "bits_at_ell_queries": query_bits,
        "commit_term_bits": commit_bits,
        "total_proven_bits": total_bits,
        "domain_condition_met": (n / f) < 0.001,
        "queries_needed_for_target": math.ceil(target_bits / (-math.log2(a))),
        "provenance": "Theorem 3.3 items 1-2, eq. (8)-(10), ECCC TR17-134 "
                      "rev2 (docs/refs/fri_eccc2017_134_rev2_excerpts.md); "
                      "ICALP 2018 eq. (9) identical",
    }


def repo_convention_vs_proven(ell: int = 33) -> dict:
    repo_bits = ell * math.log2(16)
    proven = sourced_fri_soundness(eta=1, log2_n=20, log2_f=math.log2(KOALABEAR_P),
                                   ell=ell)
    return {
        "repo_convention_bits": repo_bits,
        "repo_convention_status": "CONJECTURE (Conjecture 3.4 at maximal "
                                  "distance delta = 1-rho), not the proven theorem",
        "proven_bits_same_params": proven["bits_at_ell_queries"],
        "shortfall_bits": repo_bits - proven["bits_at_ell_queries"],
        "proven_queries_for_repo_bits": proven["queries_needed_for_target"],
    }

def sourced_fri_soundness_256(ell: int = 1000) -> dict:
    """Review-6 R3 correction: the 256-point benchmark fixture has its OWN
    theorem parameters — it cannot inherit the N=2^20 row. At N=256,
    eta=1, rho=1/16: cap = (1 - 3/16 - 2/16)/4 = 11/64, a = 53/64
    (IF the required distance reaches that cap — conditional on the
    falsity-to-distance leg)."""
    cap = (1 - 3 / 16 - 2 / 16) / 4
    a = 1 - cap
    bits = ell * (-math.log2(a))
    return {
        "domain_points": 256,
        "eta": 1,
        "rho": "1/16",
        "cap": cap,
        "a": a,
        "a_exact": "53/64",
        "bits_at_ell_queries": round(bits, 2),
        "conditional_on": "distance delta >= cap (falsity-to-distance leg open)",
        "provenance": "Review-6 R3 correction; Theorem 3.3 cap formula at N=256",
    }
