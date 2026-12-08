"""K6 low-degree-test candidate — one-round fixture tests (turn 29).

The advisor's "smallest useful K6 commit": explicit KoalaBear coset,
bit-reversal index map, fiber equation, and the three polynomial fixtures
(P=1 -> 1, P=X -> alpha, P=X^2 -> Y). Plus the ordering-independent
two-challenge regression: the production raw fold FAILS it on P=X, the
K6 fiber fold PASSES it.
"""
import importlib.util
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


def _load():
    p = BACKEND / "src" / "harmos" / "lib" / "kun" / "k6_low_degree_fixture.py"
    spec = importlib.util.spec_from_file_location("k6ldt", p)
    M = importlib.util.module_from_spec(spec)
    sys.modules["k6ldt"] = M
    spec.loader.exec_module(M)
    return M


def _domain():
    M = _load()
    P = M.KOALABEAR_P
    gen = pow(3, (P - 1) // 256, P)
    return M.CosetDomain(8, gen, 5)


def test_fiber_pairs_are_x_minus_x():
    dom = _domain()
    for x, y in dom.fiber_pairs()[:10]:
        assert (x + y) % dom.p == 0, f"fiber broken at {x},{y}"


def test_fixture_P1_child_is_constant_1():
    M = _load()
    dom = _domain()
    vals = [1] * dom.size
    for (x, y) in dom.fiber_pairs():
        u = vals[dom.points.index(x)]
        v = vals[dom.points.index(y)]
        assert M.fri_fold_child(u, v, x, 123456789) == 1


def test_fixture_PX_child_is_constant_alpha():
    M = _load()
    dom = _domain()
    vals = [x for x in dom.points]
    for (x, y) in dom.fiber_pairs():
        u = vals[dom.points.index(x)]
        v = vals[dom.points.index(y)]
        assert M.fri_fold_child(u, v, x, 123456789) == 123456789 % dom.p


def test_fixture_PX2_child_is_Y():
    M = _load()
    dom = _domain()
    vals = [(x * x) % dom.p for x in dom.points]
    child = dom.child_domain()
    for (x, y), yc in zip(dom.fiber_pairs(), child.points):
        u = vals[dom.points.index(x)]
        v = vals[dom.points.index(y)]
        assert M.fri_fold_child(u, v, x, 123456789) == yc, (
            "child coordinate check failed — weights right, coordinate wrong")


def test_raw_fold_fails_two_challenge_on_PX():
    M = _load()
    dom = _domain()
    vals = [x for x in dom.points]
    reg = M.two_challenge_regression(dom, vals, (123456789, 987654321))
    constants = [v["constant_across_fibers"] for v in reg.values()]
    assert not all(constants), (
        "raw fold unexpectedly constant across fibers for two challenges — "
        "contradicts the advisor's ordering-independent argument")


def test_k6_fold_passes_two_challenge_on_PX():
    M = _load()
    dom = _domain()
    vals = [x for x in dom.points]
    for alpha in (123456789, 987654321):
        children = [M.fri_fold_child(vals[dom.points.index(x)],
                                     vals[dom.points.index(y)], x, alpha)
                    for (x, y) in dom.fiber_pairs()]
        assert all(c == alpha % dom.p for c in children), (
            f"K6 fold not constant at alpha={alpha}")
