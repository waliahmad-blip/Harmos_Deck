"""2.7 differential: Rust kun_batched_v4_diff must equal the Python serialization."""
import pathlib
import shutil
import subprocess

import pytest

from harmos.lib.kun import batched_v4 as V

ROOT = pathlib.Path(__file__).resolve().parents[1]
CRATE = ROOT.parent / "harmos-kun-rs"
BIN = CRATE / "target" / "debug" / "kun_batched_v4_diff"
CARGO = pathlib.Path("/home/harmos/.cargo/bin/cargo")


def _ensure_bin():
    if BIN.exists():
        return BIN
    cargo = str(CARGO) if CARGO.exists() else shutil.which("cargo")
    if not cargo:
        pytest.skip("cargo not available")
    r = subprocess.run([cargo, "build", "--bin", "kun_batched_v4_diff"],
                       cwd=str(CRATE), capture_output=True, text=True, timeout=900)
    if r.returncode != 0 or not BIN.exists():
        pytest.fail("cargo build failed: " + r.stderr[-2000:])
    return BIN


def _stdin_and_traces():
    P = V.P
    traces = [[(t + 1) * (i * i % 97) % P for i in range(64)] for t in range(2)]
    lines = ["2 64 8 2 2"] + [",".join(str(x) for x in tr) for tr in traces]
    return "\n".join(lines) + "\n", traces


def test_rust_bin_matches_python_serialization():
    binary = _ensure_bin()
    stdin_text, traces = _stdin_and_traces()
    r = subprocess.run([str(binary)], input=stdin_text, capture_output=True,
                       text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    pr = V.batched_prove_v4(traces, n0=64, final_size=8, q=2, fold_factor=2)
    assert r.stdout.strip() == V.serialize_v4(pr).hex()


def test_rust_bin_reproduces_the_committed_kat():
    binary = _ensure_bin()
    stdin_text, _ = _stdin_and_traces()
    r = subprocess.run([str(binary)], input=stdin_text, capture_output=True,
                       text=True, timeout=300)
    kat = (ROOT / "dev" / "kun" / "batched_v4_wire_kat.hex").read_text().strip()
    assert r.stdout.strip() == kat
