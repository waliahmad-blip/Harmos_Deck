from __future__ import annotations

import dataclasses
import json
import os
import pathlib
import subprocess

import pytest

from harmos.lib.kun import fri
from harmos.lib.kun.raw_config import CURRENT_RAW

_ROOT = pathlib.Path(__file__).resolve().parents[1]


def _rust_bin():
    for sub in ("debug", "release"):
        p = _ROOT.parent / "harmos-kun-rs" / "target" / sub / "kun_fri"
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


RUST_BIN = _rust_bin()
needs_rust = pytest.mark.skipif(RUST_BIN is None, reason="kun_fri binary not built")


def _run_configured(*args):
    return subprocess.run(
        [str(RUST_BIN), *[str(a) for a in args]],
        capture_output=True,
        text=True,
        timeout=120,
    )


def _proof_dict_configured(proof):
    return {
        "n0": proof.n0,
        "roots": [r.hex() for r in proof.roots],
        "final_values": list(proof.final_values),
        "queries": [
            [
                {
                    "idx": r.idx,
                    "idx2": r.idx2,
                    "v1": r.v1,
                    "v2": r.v2,
                    "path1": [x.hex() for x in r.path1],
                    "path2": [x.hex() for x in r.path2],
                }
                for r in query
            ]
            for query in proof.queries
        ],
        "accept": fri.verify_configured(proof, CURRENT_RAW),
    }


def _first_diff(a, b, path="$"):
    if type(a) is not type(b):
        return f"{path}: Rust type {type(a)} != Python type {type(b)}"
    if isinstance(a, dict):
        if a.keys() != b.keys():
            return f"{path}: dictionary keys differ"
        for key in a:
            diff = _first_diff(a[key], b[key], f"{path}.{key}")
            if diff:
                return diff
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: Rust length {len(a)} != Python length {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            diff = _first_diff(x, y, f"{path}[{i}]")
            if diff:
                return diff
        return None
    if a != b:
        return f"{path}: Rust={a!r} Python={b!r}"
    return None


@needs_rust
def test_configured_full_proof_differential_current_raw():
    evals = fri.poly_evals([1, 2, 3, 5], 256)
    result = _run_configured("configured", 256, 51, 16, 16, *evals)
    assert result.returncode == 0, result.stderr
    rust = json.loads(result.stdout)
    python = _proof_dict_configured(fri.prove_configured(evals, CURRENT_RAW))
    diff = _first_diff(rust, python)
    assert diff is None, f"CURRENT_RAW configured differential: {diff}"


@needs_rust
def test_configured_drop_query_rejected_both_sides():
    evals = fri.poly_evals([1, 2, 3, 5], 256)
    result = _run_configured(
        "configured-mutate", 256, 51, 16, 16, "drop-query", *evals
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "0"
    proof = fri.prove_configured(evals, CURRENT_RAW)
    shortened = dataclasses.replace(proof, queries=proof.queries[:-1])
    assert not fri.verify_configured(shortened, CURRENT_RAW)


@needs_rust
def test_configured_high_degree_rejected_by_rust():
    evals = fri.poly_evals(list(range(1, 65)), 256)
    result = _run_configured("configured", 256, 51, 16, 16, *evals)
    assert result.returncode != 0
    assert result.stderr.strip() != ""
