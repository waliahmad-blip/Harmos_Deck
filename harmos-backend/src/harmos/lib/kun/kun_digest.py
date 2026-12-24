"""The single place that names the KUN digest.

KUN-FL W2304-flip: HARMOS-W2304 (capacity 2304, output 256 B, quantum BHT 768).
Predecessors: HARMOS-W2048 (capacity 2048, quantum 682) and HARMOS-W1536
(capacity 1536, quantum 512, zero margin).
"""
from harmos.lib.kun import wide_digest2304 as _impl

DIGEST_ID = _impl.HASH_ID.decode()
DIGEST_BYTES = _impl.OUT_BYTES
DIGEST_CAPACITY_BITS = _impl.CAPACITY_BITS


def hash_digest(data: bytes, domain: bytes = b"") -> bytes:
    return _impl.hash2304(data, domain)
