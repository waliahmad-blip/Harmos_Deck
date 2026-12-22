"""K4 — CUDA FRI kernels, byte-identical to CPU.

Skips if the CUDA extension is not built.
"""
from __future__ import annotations
import secrets
import pytest

from harmos.lib.kun import fri
from harmos.lib.kun import cuda_fri


pytestmark = pytest.mark.skipif(
    not cuda_fri.available(), reason="CUDA extension not built")


def test_fold_round_matches_cpu():
    for size in (16, 64, 256, 1024):
        evals = [secrets.randbelow(fri.FP) for _ in range(size)]
        dom = fri.domain(size)
        alpha = secrets.randbelow(fri.FP)
        cpu = [fri._fold(evals[i], evals[i + size//2], dom[i], alpha)
               for i in range(size//2)]
        gpu = cuda_fri.fold_round(evals, dom, alpha)
        assert gpu == cpu, f"fold mismatch at size {size}"


def test_leaf_hash_matches_cpu():
    values = [secrets.randbelow(fri.FP) for _ in range(256)]
    cpu = [fri.leaf_hash_r4(v) for v in values]
    gpu = cuda_fri.leaf_hash(values)
    assert gpu == cpu


def test_merkle_root_matches_cpu():
    for size in (16, 64, 256, 1024):
        values = [secrets.randbelow(fri.FP) for _ in range(size)]
        leaves = [fri.leaf_hash_r4(v) for v in values]
        cpu = fri.merkle_root_r4(leaves)
        gpu = cuda_fri.merkle_root(leaves)
        assert gpu == cpu, f"merkle mismatch at size {size}"
