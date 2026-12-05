"""K1 step 2.0 — Python vs Rust differential for the cipher layer.

Skips if the Rust binaries are not built (same pattern as
test_kun_circuit_composition_rust.py). Build with:
    cd harmos-kun-rs && cargo build --release
"""
from __future__ import annotations
import os, pathlib, secrets, subprocess
import pytest

from harmos.lib.kun.blake3_reference import blake3, derive_key, mac
from harmos.lib.kun.poseidon2_hb import hash_pair, hash_elems
from harmos.lib.kun.transcript import Transcript

_ROOT = pathlib.Path(__file__).resolve().parents[1]


def _rust_bin(name):
    for sub in ("debug", "release"):
        p = _ROOT.parent / "harmos-kun-rs" / "target" / sub / name
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


HASH_BIN = _rust_bin("kun_hash_diff")
FOLD_BIN = _rust_bin("kun_fold_diff")


def _run(exe, payload):
    return subprocess.run([str(exe)], input=payload, capture_output=True,
                          text=True, check=True).stdout.strip()


@pytest.mark.skipif(HASH_BIN is None, reason="kun_hash_diff not built")
def test_blake3_differential():
    cases = [b"", b"a", b"x"*1024, b"y"*1025, secrets.token_bytes(3000)]
    for d in cases:
        assert _run(HASH_BIN, f"blake3:{d.hex()}") == blake3(d).hex()


@pytest.mark.skipif(HASH_BIN is None, reason="kun_hash_diff not built")
def test_poseidon2_pair_differential():
    for a, b in [(11, 22), (0, 0), (1, 2), (P-1, P-2)]:
        assert _run(HASH_BIN, f"poseidon2:{a},{b}") == f"{hash_pair(a, b):08x}"


@pytest.mark.skipif(HASH_BIN is None, reason="kun_hash_diff not built")
def test_poseidon2_elems_differential():
    for elems in ([1,2,3,4,5,6,7,8], [42], [0]*12, [i*7 % P for i in range(20)]):
        payload = "poseidon2_elems:" + ",".join(str(e) for e in elems)
        assert _run(HASH_BIN, payload) == f"{hash_elems(elems):08x}"


@pytest.mark.skipif(HASH_BIN is None, reason="kun_hash_diff not built")
def test_transcript_differential():
    domain = b"kun/k1/fold-test/v1"
    label = b"witness"
    msg = b"\x01" * 64
    py = Transcript(domain); py.absorb(label, msg)
    py_c = py.challenge(32).hex()
    payload = f"transcript:{domain.hex()}:{label.hex()}:{msg.hex()}:32"
    assert _run(HASH_BIN, payload) == py_c


from harmos.lib.kun.poseidon2_hb import P


@pytest.mark.skipif(HASH_BIN is None, reason="kun_hash_diff not built")
def test_blake3_keyed_official_vectors():
    """The official keyed vectors — the only test that catches the
    parent-CV bug (unkeyed multi-chunk masks it: key == IV)."""
    import json
    vec = _ROOT / "dev" / "kun" / "blake3_official_vectors.json"
    if not vec.exists():
        pytest.skip("official vectors absent")
    d = json.loads(vec.read_text())
    key = d["key"].encode("ascii")
    for case in d["cases"]:
        inp = bytes(i % 251 for i in range(case["input_len"]))
        payload = f"blake3_keyed:{key.hex()}:{inp.hex()}"
        assert _run(HASH_BIN, payload) == mac(key, inp).hex(), (
            f"keyed input_len={case['input_len']}")


@pytest.mark.skipif(HASH_BIN is None, reason="kun_hash_diff not built")
def test_blake3_derive_official_vectors():
    import json
    vec = _ROOT / "dev" / "kun" / "blake3_official_vectors.json"
    if not vec.exists():
        pytest.skip("official vectors absent")
    d = json.loads(vec.read_text())
    context = d["context_string"].encode("ascii")
    for case in d["cases"]:
        inp = bytes(i % 251 for i in range(case["input_len"]))
        payload = f"blake3_derive:{context.hex()}:{inp.hex()}"
        assert _run(HASH_BIN, payload) == derive_key(context, inp).hex(), (
            f"derive input_len={case['input_len']}")
