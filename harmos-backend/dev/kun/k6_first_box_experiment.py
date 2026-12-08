"""First-box convergence experiment (advisor Route B, K6) — rerunnable.

Runs the measured box/contraction analysis on the ACTUAL nine-term KUN
operator (via kun_operator_adapter.build_kun_operator) and persists the
numbers. This is EVIDENCE, not proof: the advisor's Route A proof
(A^T P A <= q^2 P over the reals) and Route B order-preservation proof
are separate deliverables; this module measures the terrain so the proof
targets the right box and metric.
"""
from __future__ import annotations

import json


def run_experiment(n: int = 8, seed: int = 20261208) -> dict:
    import numpy as np
    from harmos.lib.kun.kun_operator_adapter import build_kun_operator

    bundle = build_kun_operator(n)
    A = None
    for name in ("dense", "matrix", "matrix_dense", "operator", "K"):
        obj = getattr(bundle, name, None)
        if isinstance(obj, np.ndarray) and obj.ndim == 2:
            A = np.asarray(obj)  # keep complex dtype — no lossy cast
            break
        if obj is not None and hasattr(obj, "toarray"):
            A = np.asarray(obj.toarray())
            break
    if A is None:
        raise ValueError("no dense matrix attribute found on the operator bundle")
    sv = np.linalg.svd(A, compute_uv=False)
    # order-preservation is measured on the standard REAL embedding
    # [[Re, -Im], [Im, Re]] — monotonicity is undefined over C directly.
    A_re = np.vstack([np.hstack([A.real, -A.imag]),
                      np.hstack([A.imag,  A.real])]) if np.iscomplexobj(A) else A
    return {
        "n": int(A.shape[0]),
        "dtype": str(A.dtype),
        "sigma_max": float(sv[0]),
        "spectral_radius": float(max(abs(np.linalg.eigvals(A)))),
        "route_a_contraction_P_I": bool(sv[0] < 1.0),
        "order_preserving_global": bool((A_re >= 0).all()),
        "negative_entries": int((A_re < 0).sum()),
    }


if __name__ == "__main__":
    r = run_experiment()
    print(json.dumps(r, indent=1))
