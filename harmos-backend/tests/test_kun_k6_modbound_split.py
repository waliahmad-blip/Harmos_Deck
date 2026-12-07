"""Lane A — mod-bound (perfect-secrecy) split regression tests.

split_mode="modbound": bounded shares, modular reconstruction, adversary
accuracy at chance. The legacy a6 split leaks magnitude (measured 0.645-0.703
in the distinguisher Monte Carlo); mod-bound must not leak.
"""
import random

from harmos.lib.kun import zk_blinding as Z


def _vals(res):
    a, b = res
    return getattr(a, "value", a), getattr(b, "value", b)


def test_a6_default_unchanged():
    r = random.Random(1)
    for _ in range(100):
        v = r.randrange(1, 2 ** 64)
        s1, s2 = _vals(Z.split(v, r))
        assert 0 <= s1 <= v
        assert s1 + s2 == v


def test_modbound_bounds_and_reconstruction():
    r = random.Random(2)
    B = Z.SPLIT_BOUND
    for _ in range(200):
        v = r.randrange(0, B)
        s1, s2 = _vals(Z.split(v, r, split_mode="modbound"))
        assert 0 <= s1 < B and 0 <= s2 < B
        assert (s1 + s2) % B == v % B


def test_modbound_negative_v_reconstructs():
    r = random.Random(4)
    B = Z.SPLIT_BOUND
    for _ in range(50):
        v = -r.randrange(0, B)
        s1, s2 = _vals(Z.split(v, r, split_mode="modbound"))
        assert (s1 + s2) % B == v % B


def test_modbound_unknown_mode_raises():
    try:
        Z.split(5, split_mode="bogus")
        raised = False
    except ValueError:
        raised = True
    assert raised


def test_modbound_adversary_at_chance():
    r = random.Random(3)
    t = 2 ** 16
    correct = 0
    for _ in range(400):
        hi = r.random() < 0.5
        v = r.randrange(t, 2 * t) if hi else r.randrange(0, t)
        s1, _s2 = _vals(Z.split(v, r, split_mode="modbound"))
        correct += (s1 >= t) == hi
    rate = correct / 400
    assert 0.35 <= rate <= 0.65, f"mod-bound leaked: accuracy {rate:.3f}"
