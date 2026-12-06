"""Research-only canonical byte-to-field packing.

This module is not used by the deployed transcript. It does not establish
hash collision resistance, transcript security, domain separation, or
verifier equivalence.

Wire format:
- unsigned eight-byte big-endian byte length;
- the input bytes;
- zero padding to a multiple of three bytes;
- each three-byte chunk interpreted little-endian as one field element.
"""

from harmos.lib.kun.section1_operator import KOALABEAR_P

CHUNK_BYTES = 3
LENGTH_BYTES = 8
CHUNK_LIMIT = 1 << (8 * CHUNK_BYTES)


def pack_bytes(data: bytes) -> tuple[int, ...]:
    if not isinstance(data, bytes):
        raise TypeError("data must be bytes")
    if len(data) >= 1 << (8 * LENGTH_BYTES):
        raise ValueError("data is too long")
    if CHUNK_LIMIT > KOALABEAR_P:
        raise ValueError("chunk space does not fit in the base field")

    frame = len(data).to_bytes(LENGTH_BYTES, "big") + data
    frame += bytes((-len(frame)) % CHUNK_BYTES)

    return tuple(
        int.from_bytes(frame[index:index + CHUNK_BYTES], "little")
        for index in range(0, len(frame), CHUNK_BYTES)
    )


def unpack_bytes(elements) -> bytes:
    values = tuple(elements)

    if not values:
        raise ValueError("empty encoding")
    if any(type(value) is not int or not 0 <= value < CHUNK_LIMIT for value in values):
        raise ValueError("noncanonical chunk")

    frame = b"".join(
        value.to_bytes(CHUNK_BYTES, "little")
        for value in values
    )

    if len(frame) < LENGTH_BYTES:
        raise ValueError("truncated length")

    length = int.from_bytes(frame[:LENGTH_BYTES], "big")
    payload_end = LENGTH_BYTES + length
    padding = (-payload_end) % CHUNK_BYTES

    if len(frame) != payload_end + padding:
        raise ValueError("inconsistent encoded length")
    if any(frame[payload_end:]):
        raise ValueError("nonzero padding")

    return frame[LENGTH_BYTES:payload_end]
