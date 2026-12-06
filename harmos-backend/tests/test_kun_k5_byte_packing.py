"""Tests for research-only canonical byte-to-field packing."""

from pathlib import Path
from random import Random
from runpy import run_path

import pytest

from harmos.lib.kun.section1_operator import KOALABEAR_P

PACKER = run_path(
    str(Path(__file__).resolve().parents[1] / "dev/kun/k5_byte_packing.py")
)
pack_bytes = PACKER["pack_bytes"]
unpack_bytes = PACKER["unpack_bytes"]


def test_empty_and_short_round_trips():
    values = (b"", b"\x00", b"\x00\x00", b"\x00\x01", bytes(range(16)))

    for value in values:
        assert unpack_bytes(pack_bytes(value)) == value


def test_all_two_byte_values_round_trip():
    for value in range(1 << 16):
        data = value.to_bytes(2, "little")
        assert unpack_bytes(pack_bytes(data)) == data


def test_deterministic_varied_lengths_round_trip():
    rng = Random(905)

    for length in range(128):
        data = bytes(rng.randrange(256) for _ in range(length))
        assert unpack_bytes(pack_bytes(data)) == data


def test_observed_distinct_byte_pair_has_distinct_packings():
    left = (0).to_bytes(4, "little")
    right = KOALABEAR_P.to_bytes(4, "little")

    assert left != right
    assert pack_bytes(left) != pack_bytes(right)
    assert unpack_bytes(pack_bytes(left)) == left
    assert unpack_bytes(pack_bytes(right)) == right


def test_every_chunk_fits_in_the_base_field():
    values = pack_bytes(bytes(range(256)))

    assert all(0 <= value < KOALABEAR_P for value in values)


def test_noncanonical_encodings_are_rejected():
    encoded = pack_bytes(b"abc")

    with pytest.raises(ValueError):
        unpack_bytes(())
    with pytest.raises(ValueError):
        unpack_bytes(encoded + (0,))
    with pytest.raises(ValueError):
        unpack_bytes((1 << 24,))
    with pytest.raises(ValueError):
        unpack_bytes((-1,))
    with pytest.raises(ValueError):
        unpack_bytes((True,))
    with pytest.raises(TypeError):
        pack_bytes("abc")
