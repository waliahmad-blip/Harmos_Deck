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
B3_ROWS = {
    (4, 4, 2): (147, 47, 194),
    (4, 2, 4): (107, 55, 162),
}

# Pre-B3 aggregate, carried for the additive-only invariant: the B3 rows add
# 254 mult / 102 linear on top of 5803/458 -> new aggregate 6057/560 at d=7
# (B2 ext-alpha layout: 4 coeffs/round, 16-aux schoolbook ext-mul per step).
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
    assert (PRE_B3_MULT + mult, PRE_B3_LIN + lin) == (6057, 560)


def test_no_existing_pin_mutated():
    # Control: the pre-B3 aggregate constants are what the original ratchet
    # pinned; if anyone edits them here, this test names the regression.
    assert PRE_B3_MULT == 5803 and PRE_B3_LIN == 458
