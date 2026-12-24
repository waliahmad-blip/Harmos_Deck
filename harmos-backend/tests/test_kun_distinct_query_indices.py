"""Deterministic distinct query sampling (H2b): q distinct indices, always."""
import pytest
from harmos.lib.kun import fri_lifted as L
from harmos.lib.kun import fri_lifted_deep as D


def test_shallow_indices_are_pairwise_distinct():
    seed = bytes(range(32))
    idxs = L.query_indices(seed, 130, 4096)
    assert len(idxs) == 130
    assert len(set(idxs)) == 130


def test_shallow_collisions_are_resolved_by_attempt():
    seed = b"collision-seed"
    idxs = L.query_indices(seed, 16, 16)
    assert sorted(idxs) == list(range(16)), idxs


def test_attempt_zero_is_the_bare_draw():
    seed = bytes(range(32))
    for t in (0, 1, 7, 129):
        assert L.query_index_attempt(seed, t, 4096, 0) == L.query_index(seed, t, 4096)


def test_deep_indices_are_pairwise_distinct():
    seed = bytes(range(32))
    idxs = D._indices(seed, 130, 65536)
    assert len(set(idxs)) == 130


def test_q_above_domain_size_raises():
    with pytest.raises(ValueError):
        L.query_indices(b"x", 17, 16)
    with pytest.raises(ValueError):
        D._indices(b"x", 17, 16)
