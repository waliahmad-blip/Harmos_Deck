"""Pin the digest indirection (KUN-FL S2b).

This is a PURE ALIAS: kun_digest.hash_digest must be byte-identical to
wide_digest1536.hash1536 and the width must still be 192 bytes, 1536 capacity.
When S2c flips the digest to HARMOS-W2048 these assertions move WITH evidence.
"""
from harmos.lib.kun import kun_digest as KD
from harmos.lib.kun import wide_digest1536 as W


def test_alias_is_byte_identical_to_w1536():
    assert KD.DIGEST_BYTES == 192
    assert KD.DIGEST_ID == "HARMOS-W1536-v1"
    assert KD.DIGEST_CAPACITY_BITS == 1536
    for d, dom in ((b"", b"kat"), (b"abc", b"kat"), (b"hello", b"leaf"), (b"x" * 136, b"kun/batch/v4")):
        assert KD.hash_digest(d, dom) == W.hash1536(d, dom)


def test_no_module_imports_wide_digest1536_directly_any_more():
    import pathlib
    kun = pathlib.Path(KD.__file__).resolve().parent
    offenders = []
    for f in sorted(kun.glob("*.py")):
        if f.name in ("kun_digest.py", "wide_digest1536.py", "wide_digest2048.py"):
            continue
        txt = f.read_text(encoding="utf-8")
        if "wide_digest1536 import" in txt or "import wide_digest1536" in txt:
            offenders.append(f.name)
    assert offenders == [], "direct wide_digest1536 imports remain: %r" % offenders
