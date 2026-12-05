"""K2 — Go second implementation, byte-identical differential (E13).

Skips if the Go binary is not built. Build with:
    cd harmos-kun-go && go build -o kun_hash_diff .
"""
from __future__ import annotations
import os, pathlib, secrets, subprocess
import pytest

from harmos.lib.kun.blake3_reference import blake3, derive_key, mac
from harmos.lib.kun.poseidon2_hb import hash_pair, hash_elems, P
from harmos.lib.kun.transcript import Transcript

_ROOT = pathlib.Path(__file__).resolve().parents[1]


def _go_bin():
    p = _ROOT.parent / "harmos-kun-go" / "kun_hash_diff"
    if p.is_file() and os.access(p, os.X_OK):
        return p
    return None


GO_BIN = _go_bin()


def _run(payload):
    return subprocess.run([str(GO_BIN)], input=payload, capture_output=True,
                          text=True, check=True).stdout.strip()


@pytest.mark.skipif(GO_BIN is None, reason="Go binary not built")
def test_blake3_go_differential():
    cases = [b"", b"a", b"x" * 1024, b"y" * 1025, secrets.token_bytes(3000)]
    for d in cases:
        assert _run(f"blake3:{d.hex()}") == blake3(d).hex()


@pytest.mark.skipif(GO_BIN is None, reason="Go binary not built")
def test_poseidon2_pair_go_differential():
    for a, b in [(11, 22), (0, 0), (1, 2), (P - 1, P - 2)]:
        assert _run(f"poseidon2:{a},{b}") == f"{hash_pair(a, b):08x}"


@pytest.mark.skipif(GO_BIN is None, reason="Go binary not built")
def test_poseidon2_elems_go_differential():
    for elems in ([1, 2, 3, 4, 5, 6, 7, 8], [42], [0] * 12,
                  [i * 7 % P for i in range(20)]):
        payload = "poseidon2_elems:" + ",".join(str(e) for e in elems)
        assert _run(payload) == f"{hash_elems(elems):08x}"


@pytest.mark.skipif(GO_BIN is None, reason="Go binary not built")
def test_transcript_go_differential():
    domain, label, msg = b"kun/k1/fold-test/v1", b"witness", b"\x01" * 64
    t = Transcript(domain); t.absorb(label, msg)
    payload = f"transcript:{domain.hex()}:{label.hex()}:{msg.hex()}:32"
    assert _run(payload) == t.challenge(32).hex()


@pytest.mark.skipif(GO_BIN is None, reason="Go binary not built")
def test_blake3_keyed_go_official_vectors():
    import json
    vec = _ROOT / "dev" / "kun" / "blake3_official_vectors.json"
    if not vec.exists():
        pytest.skip("official vectors absent")
    d = json.loads(vec.read_text())
    key = d["key"].encode("ascii")
    for case in d["cases"]:
        inp = bytes(i % 251 for i in range(case["input_len"]))
        payload = f"blake3_keyed:{key.hex()}:{inp.hex()}"
        assert _run(payload) == mac(key, inp).hex(), (
            f"keyed input_len={case['input_len']}")


@pytest.mark.skipif(GO_BIN is None, reason="Go binary not built")
def test_blake3_derive_go_official_vectors():
    import json
    vec = _ROOT / "dev" / "kun" / "blake3_official_vectors.json"
    if not vec.exists():
        pytest.skip("official vectors absent")
    d = json.loads(vec.read_text())
    context = d["context_string"].encode("ascii")
    for case in d["cases"]:
        inp = bytes(i % 251 for i in range(case["input_len"]))
        payload = f"blake3_derive:{context.hex()}:{inp.hex()}"
        assert _run(payload) == derive_key(context, inp).hex(), (
            f"derive input_len={case['input_len']}")
