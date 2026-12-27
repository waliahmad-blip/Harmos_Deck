"""Pin ext_field34: degree-34 field over the Harmos field FP.

If an axiom fails here the 512-bit QUANTUM target is not expressible: do not
relax the test.
"""
import json
import math
import pathlib

from harmos.lib.kun import ext_field34 as F


def test_modulus_is_x34_plus_x_plus_106():
    assert F.DEG == 34
    assert len(F.MOD) == 35
    assert F.MOD[34] == 1 and F.MOD[1] == 1 and F.MOD[0] == 106  # irreducible modulus, 2026-12-27
    assert F.FP == 3221225473


def test_reduction_x34_equals_minus_x_minus_106():
    x = (0, 1) + (0,) * 32
    x34 = F.ONE
    for _ in range(34):
        x34 = F.mul(x34, x)
    assert x34 == F.neg((106, 1) + (0,) * 32)


def test_field_axioms_on_sample_elements():
    a = tuple((i * i + 3 * i + 7) % F.FP for i in range(F.DEG))
    b = tuple((5 * i + 11) % F.FP for i in range(F.DEG))
    c = tuple((7 * i * i + 1) % F.FP for i in range(F.DEG))
    assert F.mul(a, b) == F.mul(b, a)
    assert F.mul(F.mul(a, b), c) == F.mul(a, F.mul(b, c))
    assert F.mul(a, F.add(b, c)) == F.add(F.mul(a, b), F.mul(a, c))
    assert F.mul(F.ONE, a) == a
    assert F.mul(F.ZERO, a) == F.ZERO
    assert F.add(a, F.neg(a)) == F.ZERO
    assert F.mul(a, F.inv(a)) == F.ONE
    assert F.mul(b, F.inv(b)) == F.ONE
    assert F.scalar(F.FP - 1, a) == F.neg(a)


def test_order_matches_the_calculator_sweep():
    assert abs(F.log2_order() - 34 * math.log2(3221225473)) < 1e-9
    p = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "ext_field34_record.json"
    rec = json.loads(p.read_text())
    assert rec["all_axioms_hold"] is True
    assert abs(rec["log2_order"] - F.log2_order()) < 1e-9
    assert "KoalaBear NOT used" in rec["field"]
