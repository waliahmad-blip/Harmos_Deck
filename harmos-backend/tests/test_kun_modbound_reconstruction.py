"""Turn-10 regression: modbound shares must reconstruct.

The modbound split (split_mode='modbound') produces shares with
s1 + s2 = v or v + FIELD_BOUND. Reconstruction MUST reduce modulo
FIELD_BOUND before the bound check, or perfect-secrecy shares raise
ValueError. A6 shares (s1+s2=v) are unaffected. This test freezes the
fix so the two split modes stay interoperable with reconstruct().
"""
import random

from harmos.lib.kun import zk_blinding as Z


def test_a6_reconstruction_unchanged():
    r = random.Random(1)
    for _ in range(100):
        v = r.randrange(0, 2 ** 64)
        s1, s2 = Z.split(v, r)
        assert Z.reconstruct(s1, s2) == v


def test_modbound_reconstruction_reduces_the_wrap():
    r = random.Random(2)
    for _ in range(300):
        v = r.randrange(0, 2 ** 64)
        s1, s2 = Z.split(v, r, split_mode="modbound")
        rec = Z.reconstruct(s1, s2)
        assert rec == v, (
            f"modbound reconstruction broken: v={v}, got {rec}")


def test_modbound_raw_sum_overflows_bound_by_construction():
    # The hazard is structural: with s1 uniform on [0, B), the raw sum
    # exceeds B roughly half the time. This documents WHY the reduction
    # is mandatory, not incidental.
    r = random.Random(3)
    overflows = 0
    for _ in range(100):
        v = r.randrange(0, 2 ** 64)
        s1, s2 = Z.split(v, r, split_mode="modbound")
        if s1.value + s2.value >= Z.FIELD_BOUND:
            overflows += 1
    assert overflows > 0, "expected structural wrap cases; if none, revisit"


def test_gate_opens_modbound_shares_end_to_end():
    r = random.Random(4)
    for _ in range(50):
        va = r.randrange(0, 2 ** 64)
        vb = r.randrange(0, 2 ** 64)
        a = tuple(Z.split(va, r, split_mode="modbound"))
        b = tuple(Z.split(vb, r, split_mode="modbound"))
        ch = r.randbytes(16)
        oa, ob = Z.blind_open_gate(0, a, b, ch)
        got = {oa, ob}
        assert got == {va, vb} or got == {vb, va}

def test_a6_negative_v_reconstructs_exactly():
    # The signed-reduction fix (turn-10c): Python's % maps negatives to
    # positives, which silently turned reconstruct(-v) into B-v. The a6
    # negative path must reconstruct the exact signed value.
    r = random.Random(7)
    for _ in range(100):
        v = -r.randrange(1, 2 ** 64)
        s1, s2 = Z.split(v, r)
        rec = Z.reconstruct(s1, s2)
        assert rec == v, f"negative-v a6 broken: v={v}, got {rec}"


def test_modbound_negative_v_reconstructs_canonical_residue():
    # Documented semantics: modbound shares live in Z_FIELD_BOUND, so a
    # negative v reconstructs to its canonical residue v mod B, not the
    # signed value. Callers needing signed semantics use a6.
    r = random.Random(8)
    B = Z.FIELD_BOUND
    for _ in range(100):
        v = -r.randrange(1, 2 ** 64)
        s1, s2 = Z.split(v, r, split_mode="modbound")
        rec = Z.reconstruct(s1, s2)
        assert rec == v % B, f"modbound residue semantics violated: v={v}, got {rec}"
