"""KUN-FL Stage 1c-A: the lifted plain FRI round-trips and rejects tampering.

No pinned golden values: every assertion is a property of the lifted path.
"""
import copy
import os
import random
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, ".."))
for _p in (os.path.join(_ROOT, "src"), _ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from harmos.lib.kun import ext_field34 as ef  # noqa: E402
from harmos.lib.kun import fri as F  # noqa: E402
from harmos.lib.kun import fri_ext as X  # noqa: E402
from harmos.lib.kun import fri_lifted as L  # noqa: E402

FP = ef.FP
DEG = ef.DEG


def _witness(n0: int, seed: int):
    """A genuine codeword: random coefficients evaluated over the domain."""
    rng = random.Random(seed)
    coeffs = [rng.randrange(FP) for _ in range(n0)]
    return F.poly_evals(coeffs, n0)


def _proof(n0=16, q=4, seed=7):
    return L.prove_ext(_witness(n0, seed), q)


def test_roundtrip_verifies():
    p = _proof()
    assert L.verify_ext(p) is True
    assert L.verify_ext(p, min_queries=4) is True


def test_min_queries_is_enforced():
    p = _proof(q=4)
    assert L.verify_ext(p, min_queries=5) is False


def test_openings_and_finals_are_full_elements():
    p = _proof()
    for chain in p.queries:
        for qr in chain:
            assert isinstance(qr.v1, tuple) and len(qr.v1) == DEG
            assert isinstance(qr.v2, tuple) and len(qr.v2) == DEG
    for e in p.final_values:
        assert isinstance(e, tuple) and len(e) == DEG


def test_honest_fold_is_not_its_own_projection():
    """If the lifted path were projecting, the honest folded value would be
    indistinguishable from a coefficient-0 embedding. Assert it is not."""
    p = _proof()
    alpha = L.fs_alpha(0, p.roots[0])
    qr = p.queries[0][0]
    ni = p.n0
    half = ni // 2
    x = F.domain(ni)[qr.idx % half]
    first, second = (qr.v1, qr.v2) if qr.idx < half else (qr.v2, qr.v1)
    predicted = X.fold_ext(first, second, x, alpha)
    assert predicted != X.embed(predicted[0])


def test_tampered_value_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    v = list(bad.queries[0][0].v1)
    v[3] = (v[3] + 1) % FP
    bad.queries[0][0].v1 = tuple(v)
    assert L.verify_ext(bad) is False


def test_tampered_path_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    path = list(bad.queries[0][0].path1)
    path[0] = bytes([path[0][0] ^ 0xFF]) + path[0][1:]
    bad.queries[0][0].path1 = path
    assert L.verify_ext(bad) is False


def test_tampered_root_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    bad.roots[0] = bytes([bad.roots[0][0] ^ 0xFF]) + bad.roots[0][1:]
    assert L.verify_ext(bad) is False


def test_tampered_final_value_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    f = list(bad.final_values[0])
    f[0] = (f[0] + 1) % FP
    bad.final_values[0] = tuple(f)
    assert L.verify_ext(bad) is False


def test_tampered_index_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    bad.queries[0][0].idx2 = (bad.queries[0][0].idx2 + 1) % p.n0
    assert L.verify_ext(bad) is False


def test_dropping_a_query_breaks_the_fs_binding():
    p = _proof(q=4)
    bad = copy.deepcopy(p)
    bad.queries = bad.queries[:-1]
    assert L.verify_ext(bad) is False


def test_merkle_path_and_verify_are_consistent():
    rng = random.Random(3)
    leaves = [X.leaf_hash(X.embed(rng.randrange(FP))) for _ in range(8)]
    root = X.merkle_root(leaves)
    for i in range(8):
        assert L.merkle_verify(leaves[i], L.merkle_path(leaves, i), i, root) is True
    assert L.merkle_verify(leaves[0], L.merkle_path(leaves, 1), 0, root) is False


def test_shape_guards():
    try:
        L.prove_ext([1, 2, 3], 1)
        raise AssertionError("non-power-of-two must raise")
    except ValueError:
        pass
    try:
        L.prove_ext([1, 2], 0)
        raise AssertionError("zero queries must raise")
    except ValueError:
        pass


def test_prove_binds_the_query_count_and_n0():
    p = _proof(n0=16, q=4)
    s1 = L.query_seed(p.roots, p.final_values, p.n0, 4)
    s2 = L.query_seed(p.roots, p.final_values, p.n0, 5)
    assert s1 != s2 and len(s1) == 256
