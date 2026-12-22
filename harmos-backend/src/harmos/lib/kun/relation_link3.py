"""
Link 3: Proximity linkage processor
Implements proximity verification for constraint polynomials with
correct L-parameter semantics: l = T-1 (T = column count), NOT domain-derived.
"""

from typing import NamedTuple, List

class ProximityLinkage(NamedTuple):
    """Proximity verification data with correct L-parameter semantics"""
    trace_count: int  # Number of batched columns
    l_parameter: int  # = trace_count - 1 (curve degree)
    domain_size: int  # Separate field for domain size
    constraint_polynomials: List[List[int]]  # Simplified type
    commitment: bytes

def create_proximity_linkage(
    trace_count: int,
    domain_size: int,
    constraint_polynomials: List[List[int]],
    commitment: bytes
) -> ProximityLinkage:
    """
    Create proximity linkage with correct L-parameter computation
    l_parameter = trace_count - 1 (NOT domain_size - 1)
    l = T-1 (T = column count), NOT domain-derived
    """
    l_parameter = trace_count - 1
    return ProximityLinkage(
        trace_count=trace_count,
        l_parameter=l_parameter,
        domain_size=domain_size,
        constraint_polynomials=constraint_polynomials,
        commitment=commitment
    )


def link3_record(trace_count: int = 4, n0: int = 256, final_size: int = 16,
                 fold_factor: int = 2, q: int = 8) -> dict:
    """Execute the correlated-agreement mapping on ONE real batched proof.

    Mirrors link1_record() / the Link-2 record: a small-instance execution,
    not a claim. l = T - 1 with T = trace_count (number of batched columns)
    and NOT domain-derived.

    The delta conclusion ("the accepted combined word is delta-close to SOME
    degree-<k codeword") is NOT delivered by the sampled profile; this record
    says so in machine-readable form (docs/DECISIONS/KUN-LINK3-PREP.md).
    """
    from harmos.lib.kun import batched as kb

    traces = [[((t + 1) * ((i * i) % 97)) % kb.P for i in range(n0)]
              for t in range(trace_count)]
    pr = kb.batched_prove_v3(traces, n0=n0, final_size=final_size, q=q,
                          fold_factor=fold_factor)
    linkage = create_proximity_linkage(
        trace_count=pr.trace_count, domain_size=pr.n0,
        constraint_polynomials=traces, commitment=pr.root0)
    rho_rederived = kb._challenge(b"kun/batch/rho", pr.root0)
    # pr.rho is stored as an int: the coeff-0 projection of the F_{p^11} draw.
    # batched_verify re-derives the full 11-tuple (batched.py:421). Comparing the
    # stored int against the tuple is a type mismatch, NOT a failed binding.
    try:
        rho_same = bool(pr.rho == rho_rederived[0])
    except Exception:
        rho_same = None
    try:
        verify_ok, verify_why = kb.batched_verify_v3(pr)
    except Exception as exc:
        verify_ok, verify_why = False, "batched_verify raised: %r" % (exc,)
    rounds = kb._decompose(pr.n0, pr.final_size, pr.fold_factor)
    return {
        "instance": {"trace_count": pr.trace_count, "n0": pr.n0,
                     "final_size": pr.final_size, "fold_factor": pr.fold_factor,
                     "q": pr.q, "rounds_decomposed": rounds},
        "trace_count": linkage.trace_count,
        "domain_size": linkage.domain_size,
        "l_parameter": linkage.l_parameter,
        "l_equals_T_minus_1": linkage.l_parameter == linkage.trace_count - 1,
        "domain_derived_l_would_be": linkage.domain_size - 1,
        "l_is_domain_derived": linkage.l_parameter == linkage.domain_size - 1,
        "curve_degree": linkage.l_parameter,
        "rho_rederived_matches": rho_same,
        "rho_source": "batched.batched_prove: rho = _challenge(b'kun/batch/rho', root0)",
        "rho_ext11_draw_len": (len(rho_rederived) if hasattr(rho_rederived, "__len__") else None),
        "rho_projection": ("pr.rho (int) is the coeff-0 projection of the F_{p^11} "
                           "draw; batched_verify re-derives the full 11-tuple "
                           "(batched.py:421)"),
        "batched_verify_ok": verify_ok,
        "batched_verify_why": verify_why,
        "calculator_l_sum_at_bci20_defaults": 40,
        "calculator_l_sum_source": ("dev/kun/k6_i300_budget_calculator.py:350 "
                                    "l_sum = 2 * rounds (rounds default 20); the "
                                    "mapping l_sum <-> curve degree l = T-1 is NOT "
                                    "established by this record"),
        "preconditions": {
            "curve_structure": {
                "status": "STRUCTURAL",
                "detail": "rho-combined word is a degree-(T-1) parameterized curve: "
                          "T=%d, l=%d" % (linkage.trace_count, linkage.l_parameter),
            },
            "coefficient_distribution_fs_binding": {
                "status": "ENFORCED" if rho_same else "UNVERIFIED_IN_THIS_RUN",
                "detail": "rho coeff-0 projection re-derived from root0: matches=%r; batched_verify=%r" % (rho_same, verify_ok),
            },
            "field_size": {
                "status": "MEASURED",
                "detail": "F_{p^11}, log2 = 340.875531561941898 bits",
            },
            "per_column_conclusions": {
                "status": "NOT_DELIVERED",
                "detail": "per-query sampled path only; the level-wide proximity "
                          "conclusion needs the full-opening profile",
            },
        },
        "delta_conclusion_delivered": False,
        "delta_conclusion_reason": (
            "a single sampled path per query cannot bound the global distance of "
            "the level; the full-opening batched profile (all final_size terminal "
            "values opened plus a whole-level proximity argument, the shape of "
            "985b571) is required -- KUN-LINK3-PREP.md"),
        "figure_or_gate_change": "none",
        "scope": "small-instance execution record; NO verdict, figure or gate "
                 "change; NO_I300_END_TO_END_FIGURE_ESTABLISHED stands",
    }


def full_opening_record(trace_count: int = 4, n0: int = 256,
                        final_size: int = 16, fold_factor: int = 2,
                        q: int = 8) -> dict:
    """Measure the Phase-1 full-opening tail on ONE real batched proof.

    Link 3 needs (a) all final_size terminal values opened and (b) a proximity
    argument over the whole level. This record measures (a) as production
    executes it today (batched_prove/verify Phase 1: the FULL last two levels)
    and shows the opening is LOAD-BEARING: five tamper cases must be rejected
    by batched_verify. (b) is NOT delivered.
    """
    import copy
    from harmos.lib.kun import batched as kb

    traces = [[((t + 1) * ((i * i) % 97)) % kb.P for i in range(n0)]
              for t in range(trace_count)]
    pr = kb.batched_prove_v3(traces, n0=n0, final_size=final_size, q=q,
                          fold_factor=fold_factor)
    ok_honest, why_honest = kb.batched_verify_v3(pr)
    r = kb._decompose(n0, final_size, fold_factor)
    qp0 = pr.queries[0]
    f = fold_factor
    per_query = {
        "rounds": r,
        "group0_values": len(qp0.group0) * (len(qp0.group0[0]) if qp0.group0 else 0),
        "sampled_levels": len(qp0.levels),
        "sampled_level_values": len(qp0.levels) * f,
        "last_level_values": len(qp0.last_level),
        "terminal_values": len(qp0.terminal_values),
        "expected_last_level_values": final_size * f,
        "expected_terminal_values": final_size,
    }
    per_query["total_opened_values_per_query"] = (
        per_query["group0_values"] + per_query["sampled_level_values"]
        + per_query["last_level_values"] + per_query["terminal_values"])
    per_query["total_opened_values_all_queries"] = (
        per_query["total_opened_values_per_query"] * pr.q)

    cases = {}

    def _tamper(name, fn):
        bad = copy.deepcopy(pr)
        fn(bad)
        try:
            ok, why = kb.batched_verify_v3(bad)
        except Exception as exc:
            ok, why = False, "raised: %r" % (exc,)
        cases[name] = {"rejected": (not ok), "reason": str(why)}

    _tamper("terminal_value_flip",
            lambda p: p.queries[0].terminal_values.__setitem__(
                0, (p.queries[0].terminal_values[0] + 1) % kb.P))
    _tamper("last_level_value_flip",
            lambda p: p.queries[0].last_level.__setitem__(
                0, (p.queries[0].last_level[0] + 1) % kb.P))
    _tamper("final_value_flip",
            lambda p: p.final_values.__setitem__(0, (p.final_values[0] + 1) % kb.P))
    _tamper("terminal_truncated", lambda p: p.queries[0].terminal_values.pop())
    _tamper("last_level_truncated", lambda p: p.queries[0].last_level.pop())

    all_rej = all(c["rejected"] for c in cases.values())
    live = (ok_honest
            and per_query["terminal_values"] == final_size
            and per_query["last_level_values"] == final_size * f
            and cases["terminal_value_flip"]["rejected"]
            and cases["last_level_value_flip"]["rejected"])
    return {
        "instance": {"trace_count": trace_count, "n0": n0,
                     "final_size": final_size, "fold_factor": f, "q": q,
                     "rounds_decomposed": r},
        "honest_verify": {"ok": ok_honest, "why": why_honest},
        "full_terminal_opening_live": live,
        "per_query_opening": per_query,
        "tamper_cases": cases,
        "all_tamper_cases_rejected": all_rej,
        "proximity_argument_delivered": False,
        "proximity_argument_reason": (
            "the full terminal opening and the full last-level fold are "
            "enforced, but the step to 'the accepted combined word is "
            "delta-close to SOME degree-<k codeword' (proximity gaps / "
            "correlated agreement over the whole level) is NOT delivered by "
            "this record"),
        "figure_or_gate_change": "none",
        "scope": "measurement of the Phase-1 full-opening tail; NO verdict, "
                 "figure or gate change; NO_I300_END_TO_END_FIGURE_ESTABLISHED stands",
    }
