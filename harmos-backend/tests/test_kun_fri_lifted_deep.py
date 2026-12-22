"""KUN-FL Stage 1c-C: the lifted DEEP path round-trips and rejects tampering."""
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
from harmos.lib.kun import fri_lifted_deep as M  # noqa: E402

FP = ef.FP
DEG = ef.DEG
N0, S, Q = 8, 4, 3


def _witness(n0=N0, seed=7):
    rng = random.Random(seed)
    return F.poly_evals([rng.randrange(FP) for _ in range(n0)], n0)


def _proof(with_root=False):
    ev = _witness()
    root = M.deep_statement_commitment_ext(ev) if with_root else None
    return M.prove_deep_ext(ev, Q, s=S, statement_root=root), ev, root


def test_roundtrip_verifies():
    p, _, _ = _proof()
    assert M.verify_deep_ext(p) is True
    assert M.verify_deep_ext(p, min_queries=Q) is True


def test_roundtrip_with_statement_root():
    p, _, root = _proof(with_root=True)
    assert M.verify_deep_ext(p, statement_root=root) is True


def test_wrong_statement_root_is_rejected():
    p, _, root = _proof(with_root=True)
    bad = bytes([root[0] ^ 0xFF]) + root[1:]
    assert M.verify_deep_ext(p, statement_root=bad) is False


def test_statement_binding_cannot_be_bypassed():
    """The binding must hold in BOTH directions: a bound proof may not verify
    for a caller that omits the root, and an unbound proof may not verify
    against a caller-provided root. An empty root is malformed, not 'no root'."""
    p_plain, _, _ = _proof(with_root=False)
    p_bound, _, root = _proof(with_root=True)
    assert M.verify_deep_ext(p_plain) is True
    assert M.verify_deep_ext(p_bound, statement_root=root) is True
    assert M.verify_deep_ext(p_bound) is False
    assert M.verify_deep_ext(p_plain, statement_root=root) is False
    assert M.verify_deep_ext(p_plain, statement_root=b"") is False


def test_min_queries_is_enforced():
    p, _, _ = _proof()
    assert M.verify_deep_ext(p, min_queries=Q + 1) is False


def test_root_count_is_fold_rounds_plus_one():
    p, _, _ = _proof()
    m = p.deep_s * p.n0
    fold_rounds = m.bit_length() - p.deep_s.bit_length() + 1
    assert len(p.roots) == fold_rounds + 1
    assert len(p.queries[0]) == fold_rounds


def test_openings_and_folded_column_are_full_elements():
    p, _, _ = _proof()
    for chain in p.queries:
        for qr in chain:
            assert isinstance(qr.v1, tuple) and len(qr.v1) == DEG
            assert isinstance(qr.v2, tuple) and len(qr.v2) == DEG
    for e in p.folded_values:
        assert isinstance(e, tuple) and len(e) == DEG


def test_folded_column_is_constant():
    p, _, _ = _proof()
    assert all(v == p.folded_values[0] for v in p.folded_values)


def test_mid_layer_value_is_not_its_own_projection():
    p, _, _ = _proof()
    mid = p.queries[0][1].v1
    assert mid != X.embed(mid[0])


def test_tampered_deep_evals_are_rejected():
    p, _, _ = _proof()
    bad = copy.deepcopy(p)
    ev = list(bad.deep_evals)
    ev[0] = (ev[0] + 1) % FP
    bad.deep_evals = tuple(ev)
    assert M.verify_deep_ext(bad) is False


def test_tampered_final_value_is_rejected():
    p, _, _ = _proof()
    bad = copy.deepcopy(p)
    bad.final_values = list(bad.final_values)
    bad.final_values[0] = (bad.final_values[0] + 1) % FP
    assert M.verify_deep_ext(bad) is False


def test_nonconstant_folded_column_is_rejected():
    p, _, _ = _proof()
    bad = copy.deepcopy(p)
    fv = list(bad.folded_values)
    v = list(fv[1])
    v[0] = (v[0] + 1) % FP
    fv[1] = tuple(v)
    bad.folded_values = tuple(fv)
    assert M.verify_deep_ext(bad) is False


def test_tampered_root_is_rejected():
    p, _, _ = _proof()
    bad = copy.deepcopy(p)
    bad.roots = list(bad.roots)
    bad.roots[0] = bytes([bad.roots[0][0] ^ 0xFF]) + bad.roots[0][1:]
    assert M.verify_deep_ext(bad) is False


def test_tampered_mid_opening_is_rejected():
    p, _, _ = _proof()
    bad = copy.deepcopy(p)
    v = list(bad.queries[0][1].v1)
    v[0] = (v[0] + 1) % FP
    bad.queries[0][1].v1 = tuple(v)
    assert M.verify_deep_ext(bad) is False


def test_tampered_round0_opening_is_rejected():
    p, _, _ = _proof()
    bad = copy.deepcopy(p)
    v = list(bad.queries[0][0].v1)
    v[0] = (v[0] + 1) % FP
    bad.queries[0][0].v1 = tuple(v)
    assert M.verify_deep_ext(bad) is False


def test_terminal_pair_must_agree():
    p, _, _ = _proof()
    bad = copy.deepcopy(p)
    last = bad.queries[0][-1]
    v = list(last.v2)
    v[0] = (v[0] + 1) % FP
    last.v2 = tuple(v)
    assert M.verify_deep_ext(bad) is False


def test_dropping_a_query_breaks_the_fs_binding():
    p, _, _ = _proof()
    bad = copy.deepcopy(p)
    bad.queries = bad.queries[:-1]
    assert M.verify_deep_ext(bad) is False


def test_shape_guards():
    for bad_evals in ([1, 2, 3], [1]):
        try:
            M.prove_deep_ext(bad_evals, Q, s=S)
            raise AssertionError("bad n0 must raise")
        except ValueError:
            pass
    try:
        M.prove_deep_ext(_witness(), Q, s=3)
        raise AssertionError("bad s must raise")
    except ValueError:
        pass
    try:
        M.prove_deep_ext(_witness(), 0, s=S)
        raise AssertionError("zero queries must raise")
    except ValueError:
        pass
