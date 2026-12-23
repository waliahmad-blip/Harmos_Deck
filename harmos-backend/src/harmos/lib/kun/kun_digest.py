"""The single place that names the KUN digest.

KUN-FL S2b: every call site goes through this module instead of importing
wide_digest1536 directly, so the digest can be SWAPPED (S2c) without touching
seven modules again.

VALUES ARE UNCHANGED HERE: this is a pure alias for HARMOS-W1536, and
test_kun_kun_digest.py pins that hash_digest is byte-identical to hash1536.
"""
from harmos.lib.kun import wide_digest1536 as _impl

DIGEST_ID = _impl.HASH_ID.decode()
DIGEST_BYTES = _impl.OUT_BYTES
DIGEST_CAPACITY_BITS = _impl.CAPACITY_BITS


def hash_digest(data: bytes, domain: bytes = b"") -> bytes:
    return _impl.hash1536(data, domain)
