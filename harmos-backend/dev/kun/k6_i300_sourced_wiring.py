"""I300 sourced wiring — connects the sourced Theorem-2 constants and our
measured/internal results to the ledger's three named bound categories.

Doctrine honored: the ledger refuses clean bit figures while anything is
unresolved (build-order item 3A). This module does NOT close that gate.
It wires the sourced terms into the ledger's category structure and emits
the honest provisional assessment: which categories are sourced-and-
sufficient, which remain open, and the union-bound arithmetic over the
sourced terms ONLY. Status stays "provisional research arithmetic; not a
security proof" until the advisor/founder rule on the assembled figure.
"""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]

KOALABEAR_P = 2130706433
DEGREE_K = 11
MAX_DEGREE_D = 2 ** 16
EVENT_COUNT = 3  # research_report().actual_protocol_categories.event_count


def _load_theorem12():
    p = BACKEND / "dev" / "kun" / "k6_i300_theorem12.py"
    spec = importlib.util.spec_from_file_location("k6t12_wiring", p)
    M = importlib.util.module_from_spec(spec)
    sys.modules["k6t12_wiring"] = M
    spec.loader.exec_module(M)
    return M


def algebraic_reduction_bound() -> dict:
    """Category 1 — the algebraic reduction term, from OUR degree-11 result.

    A check with proved error d/p^k, uniform degree-11 challenge sampling,
    and d <= 2^16 has error <= 2^-(11*log2(p) - 16) ~= 2^-324.88
    (advisor i300-headroom, now wired)."""
    log2_p = math.log2(KOALABEAR_P)
    bits = DEGREE_K * log2_p - math.log2(MAX_DEGREE_D)
    return {
        "category": "algebraic_reduction",
        "per_check_bits": round(bits, 2),
        "expression": f"d/p^{DEGREE_K} with d <= 2^{int(math.log2(MAX_DEGREE_D))}, "
                      f"uniform degree-{DEGREE_K} challenge sampling",
        "provenance": "KUN degree-11 prototype + parameter extractor; challenge "
                      "support 11*log2(p) ~= 340.88 bits (advisor i300-headroom)",
        "status": "sourced-internal",
    }


def fri_proximity_bound() -> dict:
    """Category 2 — the FRI proximity term, from the SOURCED Theorem 2.

    HONEST SPLIT: the ICALP main theorem gives the CONSTANT-soundness base
    (rejection >= min{delta*(1-o(1)), delta_0}, delta_0 >= (1/4)(1-3rho) -
    1/sqrt(N)) — it does NOT state a per-query a^q decay. The amplified
    per-query analysis lives in the full version [10] (ECCC 2017/134,
    Theorem 1.2 in its numbering). Both halves are recorded with provenance;
    the numeric per-query constant is wired only when sourced from [10]."""
    thm = _load_theorem12()
    sv = thm.SOURCED_VALUES
    return {
        "category": "fri_proximity",
        "base_constant_soundness": sv.get("proximity_parameter_delta", ("", ""))[0],
        "delta_0_lower_bound": sv.get("additive_field_size_term",
                                      ("", ""))[0] if False else
                               "(1/4)*(1-3*rho) - 1/sqrt(N)",
        "domain_condition": sv.get("domain_condition", ("", ""))[0],
        "base_provenance": "docs/refs/fri_icalp2018.txt Theorem 2 verbatim "
                           "(sourced, gate-closing transcription on record)",
        "amplification": "SOURCED (turn 24b, founder-scraped ECCC rev2): "
                         "Theorem 3.3 eq. (8)-(10) — repetition parameter l gives "
                         "acceptance <= (1-min{delta,(1-3rho-2^eta/sqrt(N))/4})^l; "
                         "excerpts: docs/refs/fri_eccc2017_134_rev2_excerpts.md; "
                         "numeric table: dev/kun/k6_i300_fri_sourced_soundness.py",
        "status": "PROVEN bound sourced (Theorem 3.3): per-chain rejection >= "
              "min{delta, (1-3rho-2^eta/sqrt(N))/4} ~= 0.203 at rho=1/16 -> "
              "~2^-10.8 at 33 queries; the repo 132-bit convention is "
              "CONJECTURE 3.4 at maximal distance, not the proven theorem; "
              "paths: ~404 queries proven | conjecture ruling | modern "
              "analyses (DEEP-FRI/Proximity-Gaps) as a new sourcing task",
    }


def other_interactive_events_bound() -> dict:
    """Category 3 — grinding + Fiat-Shamir transcript terms.

    Grinding 24 bits is the DEPLOYED config (fri_config CURRENT; the advisor
    ruled 93-bit grinding non-deployable). The FS reduction's formal argument
    (transcript order, retry structure, classical/quantum split) is the
    advisor's open noninteractive item — recorded, not claimed."""
    return {
        "category": "other_interactive_events",
        "grinding_bits_deployed": 24,
        "grinding_provenance": "fri_config CURRENT.grinding_bits; advisor "
                               "grinding-rule (93 non-deployable) honored",
        "fs_reduction": "formal transcript/retry argument OPEN (advisor "
                        "noninteractive item); transcript-mode probes on record",
        "status": "config-sourced; FS formal argument open",
    }


def provisional_assessment(target_bits: int = 300) -> dict:
    """The honest assembly: union-bound over the SOURCED numeric terms only;
    the open categories are named, never silently assumed."""
    alg = algebraic_reduction_bound()
    fri = fri_proximity_bound()
    oth = other_interactive_events_bound()
    # Union bound over the algebraic events (the only numeric category):
    alg_total_bits = alg["per_check_bits"] - math.log2(EVENT_COUNT)
    meets = alg_total_bits >= target_bits
    return {
        "status": "provisional research arithmetic; not a security proof",
        "target_bits": target_bits,
        "categories": {
            "algebraic_reduction": {
                **alg,
                "union_over_events_bits": round(alg_total_bits, 2),
                "event_count": EVENT_COUNT,
                "individually_meets_target": meets,
            },
            "fri_proximity": fri,
            "other_interactive_events": oth,
        },
        "assembly": {
            "sourced_numeric_terms": ["algebraic_reduction"],
            "provisional_algebraic_bits": round(alg_total_bits, 2),
            "algebraic_alone_ge_target": meets,
            "remaining_gaps": [
                "fri_proximity numeric amplification (full version [10], "
                "ECCC 2017/134 Theorem 1.2)",
                "fiat_shamir formal reduction (advisor noninteractive item)",
            ],
            "gate_verdict": ("I300 figure CANNOT be claimed end-to-end; the "
                             "algebraic category is sourced and sufficient on "
                             "its own; the two named gaps carry the remainder"),
        },
    }


if __name__ == "__main__":
    import json
    print(json.dumps(provisional_assessment(), indent=1))
