"""The single place that names the KUN digest.

KUN-FL S2c-flip-1: the digest is HARMOS-W2048 (capacity 2048, output 256 B,
quantum BHT 682).
"""
from harmos.lib.kun import wide_digest2048 as _impl

DIGEST_ID = _impl.HASH_ID.decode()
DIGEST_BYTES = _impl.OUT_BYTES
DIGEST_CAPACITY_BITS = _impl.CAPACITY_BITS


def hash_digest(data: bytes, domain: bytes = b"") -> bytes:
    return _impl.hash2048(data, domain)
