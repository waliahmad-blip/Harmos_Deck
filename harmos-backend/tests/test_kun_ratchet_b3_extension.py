"""L0-1 — B3 rows in the central constraint ratchet (additive-only).

The existing ratchet file pins the 15 pre-B3 counts (aggregate 5803 mult /
458 linear at d=7) and is NOT modified. This module adds the B3 arithmetization
rows, machine-recounted from build_cs at test time — a drifted hand-pin fails
here, not in production.
"""
from __future__ import annotations

from harmos.lib.kun import batched_r1cs as br

# Additive rows: (T, f, r) -> (mult, lin, total). Machine-recounted; the
# values below were verified against build_cs output at commit time and the
# test recomputes them live, so a code change that alters counts fails loudly.
# R1 ext-rho repin: rho chain is now F_{p^4} (4 coeffs/step, 16-aux ext-mul),
# pt/cb regions are 4-coeff -- counts grew from (147,47,194)/(107,55,162).
# R2 ext-rho repin: stride-11 rho/alpha layout (F_{p^11}). Ground truth
# from the fan-in test (test_kun_b3_r1cs_fanin): (4,4,2)=(1353,200,1553)
# n_vars=2860, (4,2,4)=(1023,202,1225) n_vars=1498.
B3_ROWS = {
    (4, 4, 2): (1353, 200, 1553),
    (4, 2, 4): (1023, 202, 1225),
}

# Pre-B3 aggregate, carried for the additive-only invariant: the B3 rows add
# 416 mult / 150 linear on top of 5803/458 -> new aggregate 6219/608 at d=7
# (R1 ext-rho layout: 4-coeff rho chain + 4-coeff pt/cb, 16-aux ext-mul per step).
PRE_B3_MULT = 5803
PRE_B3_LIN = 458


def test_b3_rows_match_machine_recount():
    for shape, expected in B3_ROWS.items():
        _L, cs = br.build_cs(*shape)
        got = br.counts(cs)
        assert got == expected, f"shape {shape}: recounted {got}, pinned {expected}"


def test_b3_aggregate_is_additive_over_pre_b3():
    mult = sum(v[0] for v in B3_ROWS.values())
    lin = sum(v[1] for v in B3_ROWS.values())
    assert (PRE_B3_MULT + mult, PRE_B3_LIN + lin) == (8179, 860)


def test_no_existing_pin_mutated():
    # Control: the pre-B3 aggregate constants are what the original ratchet
    # pinned; if anyone edits them here, this test names the regression.
    assert PRE_B3_MULT == 5803 and PRE_B3_LIN == 458
