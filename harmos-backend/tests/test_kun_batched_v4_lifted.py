"""KUN-FL Stage 2-A: the lifted batched v4 round-trips and rejects tampering.

The decisive tests are the PROJECTION ones: a value that matches only at
coefficient 0 must be rejected, because the lifted path compares elements.
"""
import copy
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, ".."))
for _p in (os.path.join(_ROOT, "src"), _ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from harmos.lib.kun import batched_v4_lifted as B  # noqa: E402
from harmos.lib.kun import ext_field34 as ef  # noqa: E402

P = ef.FP
DEG = ef.DEG
N0, FS, Q, F, T = 64, 8, 2, 2, 2


def _traces():
    return [[(t + 1) * (i * i % 97) % B.P for i in range(N0)] for t in range(T)]


def _proof():
    return B.batched_prove_v4_lifted(_traces(), n0=N0, final_size=FS, q=Q, fold_factor=F)


def test_roundtrip_verifies():
    ok, why = B.batched_verify_v4_lifted(_proof())
    assert ok is True and why == "ok"


def test_rho_and_openings_are_full_elements():
    p = _proof()
    assert isinstance(p.rho, tuple) and len(p.rho) == DEG
    for qp in p.queries:
        assert all(isinstance(v, tuple) and len(v) == DEG for v in qp.terminal_values)
        assert all(isinstance(v, tuple) and len(v) == DEG for v in qp.last_level)
    assert all(isinstance(v, tuple) and len(v) == DEG for v in p.final_values)


def test_honest_combined_value_is_not_its_projection():
    p = _proof()
    qp = p.queries[0]
    rho_q = B.draw_rho(p.root0, qp.idx0)
    combined = B._combine(rho_q, qp.group0[0])
    assert combined != B._embed(combined[0])


def test_projected_terminal_value_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    qp = bad.queries[0]
    v = qp.terminal_values[0]
    qp.terminal_values[0] = B._embed(v[0])
    ok, why = B.batched_verify_v4_lifted(bad)
    assert ok is False and why == "fold_full_tail"


def test_projected_final_value_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    v = bad.final_values[0]
    bad.final_values[0] = B._embed(v[0])
    ok, why = B.batched_verify_v4_lifted(bad)
    assert ok is False and why in ("final_root", "final_range")


def test_projected_rho_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    bad.rho = B._embed(bad.rho[0])
    ok, why = B.batched_verify_v4_lifted(bad)
    assert ok is False and why == "rho"


def test_projected_level_value_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    qp = bad.queries[0]
    if qp.levels:
        v = qp.levels[0].values[0]
        qp.levels[0].values[0] = B._embed(v[0])
        ok, _ = B.batched_verify_v4_lifted(bad)
        assert ok is False
    else:
        ok, why = B.batched_verify_v4_lifted(bad)
        assert ok is True and why == "ok"


def test_tampered_root0_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    bad.root0 = bytes([bad.root0[0] ^ 0xFF]) + bad.root0[1:]
    ok, _ = B.batched_verify_v4_lifted(bad)
    assert ok is False


def test_tampered_group0_value_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    bad.queries[0].group0[0][0] = (bad.queries[0].group0[0][0] + 1) % B.P
    ok, _ = B.batched_verify_v4_lifted(bad)
    assert ok is False


def test_tampered_path0_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    side, sib = bad.queries[0].path0[0]
    bad.queries[0].path0[0] = (side, bytes([sib[0] ^ 0xFF]) + sib[1:])
    ok, why = B.batched_verify_v4_lifted(bad)
    assert ok is False and why == "path0"


def test_tampered_last_level_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    v = list(bad.queries[0].last_level[0])
    v[0] = (v[0] + 1) % B.P
    bad.queries[0].last_level[0] = tuple(v)
    ok, _ = B.batched_verify_v4_lifted(bad)
    assert ok is False


def test_tampered_terminal_coefficient_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    v = list(bad.queries[0].terminal_values[0])
    v[5] = (v[5] + 1) % B.P
    bad.queries[0].terminal_values[0] = tuple(v)
    ok, why = B.batched_verify_v4_lifted(bad)
    assert ok is False and why == "fold_full_tail"


def test_duplicate_index_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    bad.queries[1].idx0 = bad.queries[0].idx0
    ok, why = B.batched_verify_v4_lifted(bad)
    assert ok is False and why == "idx_duplicate"


def test_wrong_query_count_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    bad.queries = bad.queries[:-1]
    ok, why = B.batched_verify_v4_lifted(bad)
    assert ok is False and why == "query_count"


def test_wrong_final_size_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    bad.final_values = bad.final_values[:-1]
    ok, why = B.batched_verify_v4_lifted(bad)
    assert ok is False and why == "final_size"


def test_non_element_opening_is_rejected():
    p = _proof()
    bad = copy.deepcopy(p)
    bad.queries[0].terminal_values[0] = 12345
    ok, why = B.batched_verify_v4_lifted(bad)
    assert ok is False and why == "tail_range"


def test_shape_guards():
    """Only genuinely invalid shapes must raise.

    (n0=64, final_size=2 is VALID: 64/2 = 32 = 2^5 -> r = 5 >= 2.)
    """
    for bad in ({"fold_factor": 3},
                {"n0": 8, "final_size": 8},
                {"n0": 64, "final_size": 32}):
        kwargs = {"n0": N0, "final_size": FS, "q": Q, "fold_factor": F}
        kwargs.update(bad)
        try:
            B.batched_prove_v4_lifted(_traces(), **kwargs)
            raise AssertionError("bad shape must raise: %r" % (bad,))
        except ValueError:
            pass
    try:
        B.batched_prove_v4_lifted(_traces(), n0=32, final_size=8, q=Q, fold_factor=F)
        raise AssertionError("trace length mismatch must raise")
    except ValueError:
        pass
