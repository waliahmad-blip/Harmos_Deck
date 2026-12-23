"""Pin the digest indirection (KUN-FL S2c-flip-1).

The live digest is HARMOS-W2048: 256-byte output, capacity 2048, quantum 682.
"""
from harmos.lib.kun import kun_digest as KD
from harmos.lib.kun import wide_digest2048 as W


def test_digest_is_w2048():
    assert KD.DIGEST_BYTES == 256
    assert KD.DIGEST_ID == "HARMOS-W2048-v1"
    assert KD.DIGEST_CAPACITY_BITS == 2048
    for d, dom in ((b"", b"kat"), (b"abc", b"kat"), (b"hello", b"leaf")):
        assert KD.hash_digest(d, dom) == W.hash2048(d, dom)


def test_no_module_imports_a_digest_directly_any_more():
    import pathlib
    kun = pathlib.Path(KD.__file__).resolve().parent
    offenders = []
    for f in sorted(kun.glob("*.py")):
        if f.name in ("kun_digest.py", "wide_digest1536.py", "wide_digest2048.py"):
            continue
        txt = f.read_text(encoding="utf-8")
        if "wide_digest1536 import" in txt or "wide_digest2048 import" in txt:
            offenders.append(f.name)
    assert offenders == [], "direct digest imports remain: %r" % offenders
