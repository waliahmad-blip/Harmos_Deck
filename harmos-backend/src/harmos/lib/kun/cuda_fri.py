"""K4 — CUDA acceleration for the FRI hot paths.

Governing spec: docs/STACK-STRENGTH.md §6.2 and the K4 recon (§127).
The FRI fold rounds are ~80% of prove time; the Merkle tree ~18%. Both
are embarrassingly parallel. This module accelerates them on GPU, with a
CPU fallback when CUDA is unavailable.

The differential test proves GPU output == CPU output byte-for-byte.
"""
from __future__ import annotations
import pathlib
import sys

from harmos.lib.kun import fri

_CUDA = None
_CUDA_ERR = None


def _load():
    global _CUDA, _CUDA_ERR
    if _CUDA is not None or _CUDA_ERR is not None:
        return _CUDA
    try:
        import harmos_cuda  # type: ignore
        _CUDA = harmos_cuda
    except Exception as e:
        _CUDA_ERR = str(e)
        _CUDA = None
    return _CUDA


def available() -> bool:
    return _load() is not None


def fold_round(evals: list[int], domain: list[int], alpha: int) -> list[int]:
    """One FRI fold round. GPU when available, CPU otherwise.

    The GPU kernel takes inv2x = 1/(2*domain[i]) precomputed on the host.
    The first landing passed the raw domain and exponentiated per thread —
    62 modular inverses per thread, which made the GPU 3x SLOWER than the
    CPU at 1024 elements. Precomputing here removes all of it.
    """
    lib = _load()
    if lib is None:
        half = len(evals) // 2
        return [fri._fold(evals[i], evals[i + half], domain[i], alpha)
                for i in range(half)]
    import numpy as np
    half = len(evals) // 2
    inv2x = [fri.fp_inv(fri.fp_mul(2, domain[i])) for i in range(half)]
    e = np.array(evals, dtype=np.uint32)
    ix = np.array(inv2x, dtype=np.uint32)
    out = lib.fold_round(e, ix, alpha)
    return out.tolist()


def merkle_root(leaves: list[bytes]) -> bytes:
    """Merkle root over HARMOS-W2304 256-byte leaves. GPU when available, CPU otherwise."""
    lib = _load()
    if lib is None:
        return fri.merkle_root(leaves)
    import numpy as np
    arr = np.frombuffer(b"".join(leaves), dtype=np.uint8).reshape(len(leaves), 256)
    out = lib.merkle_root(arr)
    return bytes(out.tobytes())


def leaf_hash(values: list[int]) -> list[bytes]:
    """Batch leaf hashing. GPU when available, CPU otherwise."""
    lib = _load()
    if lib is None:
        return [fri.leaf_hash(v) for v in values]
    import numpy as np
    arr = np.array(values, dtype=np.uint32)
    out = lib.leaf_hash(arr)
    return [bytes(out[i].tobytes()) for i in range(len(values))]
