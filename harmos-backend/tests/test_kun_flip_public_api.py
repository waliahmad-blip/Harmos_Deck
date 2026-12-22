"""The flip: the public batched API is v4; the legacy aliases are still v3."""
from harmos.lib.kun import batched as B


def _traces(n0=64, T=2, P=3221225473):
    return [[(t + 1) * (i * i % 97) % P for i in range(n0)] for t in range(T)]


def test_public_api_is_v4():
    pr = B.batched_prove(_traces(), n0=64, final_size=8, q=2, fold_factor=2)
    assert len(pr.root0) == 192, "the flipped public API must produce 192-byte HARMOS-W1536 roots"
    ok, why = B.batched_verify(pr)
    assert ok is True and why == "ok"


def test_legacy_aliases_are_still_v3():
    pr = B.batched_prove_v3(_traces(64, 2, B.P), n0=64, final_size=8, q=2, fold_factor=2)
    assert len(pr.root0) == 128, "the v3 alias must keep the 128-byte R4 root"
    ok, why = B.batched_verify_v3(pr)
    assert ok is True and why == "ok"
