"""K3 — the Lean formalization matches the Python implementation.

The Lean Bridge.lean asserts the same test vectors; this test computes
them in Python. Both are checked independently, so a divergence in either
is caught.
"""
from __future__ import annotations

from harmos.lib.kun.folding import Instance, fold, satisfies
from harmos.lib.kun.poseidon2_hb import P


def test_bridge_vector_1():
    i1 = Instance(az=(1, 2, 3, 4), bz=(5, 6, 7, 8), cz=(5, 12, 21, 32), x=(1,))
    i2 = Instance(az=(2, 3, 4, 5), bz=(7, 8, 9, 10), cz=(14, 24, 36, 50), x=(2,))
    f = fold(i1, i2, 12345)
    assert f.az == ((1 + 12345 * 2) % P, (2 + 12345 * 3) % P,
                    (3 + 12345 * 4) % P, (4 + 12345 * 5) % P)
    assert f.bz == ((5 + 12345 * 7) % P, (6 + 12345 * 8) % P,
                    (7 + 12345 * 9) % P, (8 + 12345 * 10) % P)
    assert satisfies(f)


def test_bridge_completeness():
    """The Lean theorem fold_completeness asserts this for all r."""
    i1 = Instance(az=(1, 2, 3, 4), bz=(5, 6, 7, 8), cz=(5, 12, 21, 32), x=(1,))
    i2 = Instance(az=(2, 3, 4, 5), bz=(7, 8, 9, 10), cz=(14, 24, 36, 50), x=(2,))
    for r in (0, 1, 12345, P - 1):
        assert satisfies(fold(i1, i2, r))


def test_bridge_soundness():
    """The Lean theorem fold_soundness asserts this for all r ≠ 0."""
    i1 = Instance(az=(1, 2, 3, 4), bz=(5, 6, 7, 8), cz=(5, 12, 21, 32), x=(1,))
    # i2 is bad: cz[0] = 15, but az[0]*bz[0] = 2*7 = 14
    i2_bad = Instance(az=(2, 3, 4, 5), bz=(7, 8, 9, 10),
                      cz=(15, 24, 36, 50), x=(2,))
    for r in (1, 12345, P - 1):
        assert not satisfies(fold(i1, i2_bad, r))
    # at r = 0, the fold reduces to i1, which satisfies
    assert satisfies(fold(i1, i2_bad, 0))
