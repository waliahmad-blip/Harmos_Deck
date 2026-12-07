"""Field bridge tests — the P/FP distinct-prime boundary (Lane B)."""
import pytest

from harmos.lib.kun.field_bridge import (
    bridge_consistent, crt_gap_size, lift_p_to_fp, reduce_fp_to_p,
)
from harmos.lib.kun.integration import P
from harmos.lib.kun.fri import FP


def test_primes_are_distinct_as_probed():
    assert P != FP
    assert P < FP


def test_lift_is_lossless_for_canonical_p_elements():
    for v in (0, 1, P - 1, P // 2, 12345):
        assert lift_p_to_fp(v) == v


def test_lift_rejects_non_canonical():
    with pytest.raises(ValueError):
        lift_p_to_fp(P)
    with pytest.raises(ValueError):
        lift_p_to_fp(-1)


def test_reduce_identity_below_p():
    for w in (0, 1, P - 1, 999):
        assert reduce_fp_to_p(w) == w


def test_reduce_wraps_above_p():
    assert reduce_fp_to_p(P) == 0
    assert reduce_fp_to_p(FP - 1) == (FP - 1) % P


def test_bridge_consistent_marks_the_gap():
    assert bridge_consistent(0)
    assert bridge_consistent(P - 1)
    assert not bridge_consistent(P)


def test_crt_gap_size_matches_prime_difference():
    assert crt_gap_size() == FP - P
