"""KUN B2-M4 — bridge the founder's assembled operator into the descent.

assemble_operator(n, params) builds the nine-term KUN operator over
KoalaBear integers (terms 2, 3, 4, 7, 8 wired; 1, 5, 6, 9 live in the
threshold/scaling layers per the architecture). This module:

    1. discovers the params keys AND typed example values from the
       module's own AST — the __main__ block's params dict literal is
       the assembler's own documented smoke configuration, lifted
       verbatim (no guessed names, no regex fragility),
    2. falls back to KeyError probing — calling assemble_operator with
       a progressively filled dict and reading the missing key from
       each KeyError — when the AST path yields nothing,
    3. provisions founder slots (D97: dt) LOUDLY if they ever appear,
    4. densifies the SparseMatrix into a complex numpy array,
    5. hands it to ResidualEvaluator with the Hermitian guard relaxed
       per the MEASURED Hermiticity (term 4's free evolution makes K
       non-Hermitian in general) and reports the measurement honestly.

Every default_params() result is self-validated: it must assemble
without KeyError before it is returned.
"""

from __future__ import annotations

import ast
import importlib.util
import logging
import pathlib
import sys
from dataclasses import dataclass

import numpy as np

__all__ = [
    "discover_param_keys",
    "default_params",
    "sparse_to_dense",
    "build_kun_operator",
    "make_evaluator",
    "OperatorBundle",
]

logger = logging.getLogger(__name__)


def _load(name: str, attr: str):
    cached = sys.modules.get(name)
    if cached is not None and hasattr(cached, attr):
        return cached
    here = pathlib.Path(__file__).parent
    spec = importlib.util.spec_from_file_location(name, here / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    if not hasattr(mod, attr):
        raise ImportError(f"{name}.{attr} not found")
    return mod


_s1 = _load("section1_operator", "assemble_operator")
assemble_operator = _s1.assemble_operator
SparseMatrix = _s1.SparseMatrix

_kr = _load("kun_residual", "ResidualEvaluator")
ResidualEvaluator = _kr.ResidualEvaluator

#: D97 founder slots — provisionally filled, LOUDLY. If a key appears
#: here, the adapter logs that its value is a placeholder awaiting the
#: founder's signed ruling.
FOUNDER_SLOT_DEFAULTS: dict[str, float] = {
    "dt": 1.0,
}

_PARAM_TYPES: dict[str, object] = {
    "free_entries": [],          # term 4 iterates the list
}
_GENERIC_DEFAULT = 1

_HERE = pathlib.Path(__file__).parent


def _params_from_main_block() -> dict[str, object] | None:
    """Lift the params dict literal from the module's __main__ block.

    The assembler's own `if __name__ == "__main__"` carries a fully
    populated, type-correct example configuration. ast.literal_eval
    extracts it exactly — ints stay ints, free_entries stays a list.
    """
    src_path = _HERE / "section1_operator.py"
    try:
        tree = ast.parse(src_path.read_text())
    except (OSError, SyntaxError) as exc:
        logger.debug("AST parse of %s failed: %s", src_path, exc)
        return None

    for node in ast.walk(tree):
        if not isinstance(node, ast.If):
            continue
        test = node.test
        is_main_guard = (
            isinstance(test, ast.Compare)
            and isinstance(test.left, ast.Name)
            and test.left.id == "__name__"
        )
        if not is_main_guard:
            continue
        for stmt in ast.walk(node):
            if not isinstance(stmt, (ast.Assign, ast.AnnAssign)):
                continue
            targets = (
                stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
            )
            value = stmt.value
            if value is None or not isinstance(value, ast.Dict):
                continue
            for target in targets:
                if isinstance(target, ast.Name) and target.id == "params":
                    try:
                        out: dict[str, object] = {}
                        for k_node, v_node in zip(value.keys, value.values):
                            if not isinstance(k_node, ast.Constant):
                                return None  # non-literal key: bail honestly
                            out[k_node.value] = ast.literal_eval(v_node)
                        return out
                    except (ValueError, TypeError) as exc:
                        logger.debug("literal_eval failed: %s", exc)
                        return None
    return None


def _params_by_probe(n: int) -> dict[str, object]:
    """Ask assemble_operator what it needs, one KeyError at a time.

    Bounded: at most 64 discovery rounds, then a hard failure. Each
    round assembles with the current dict; a KeyError names the next
    required key. The loop terminates when the operator assembles.
    """
    params: dict[str, object] = {}
    for _ in range(64):
        try:
            assemble_operator(n, dict(params))  # type: ignore[arg-type]
            return params
        except KeyError as exc:
            key = str(exc.args[0])
            params[key] = _PARAM_TYPES.get(key, _GENERIC_DEFAULT)
        except TypeError:
            # a value of the wrong shape (e.g. int where a list is
            # iterated) — promote the most recently added int to a list
            for k in reversed(list(params)):
                if params[k] == _GENERIC_DEFAULT:
                    params[k] = []
                    break
            else:
                raise
    raise RuntimeError(
        "KeyError probing did not converge in 64 rounds; "
        "assemble_operator's parameter surface is not finitely "
        "discoverable by probe"
    )


def discover_param_keys() -> list[str]:
    """The assembler's parameter keys, from AST with probe fallback."""
    example = _params_from_main_block()
    if example:
        return sorted(example)
    return sorted(_params_by_probe(3))


def default_params(n: int) -> dict[str, object]:
    """Canonical smoke params: the assembler's own example configuration.

    Self-validating — the returned dict must assemble without KeyError.
    Founder slots (D97 dt) are provisionally 1 and logged if present.
    """
    example = _params_from_main_block()
    if example is None:
        example = _params_by_probe(n)
    params: dict[str, object] = dict(example)

    for k in FOUNDER_SLOT_DEFAULTS:
        if k in params:
            logger.warning(
                "F6/D97 founder slot: params[%r] provisionally %r — "
                "awaiting signed ruling",
                k, FOUNDER_SLOT_DEFAULTS[k],
            )
            params[k] = FOUNDER_SLOT_DEFAULTS[k]

    # self-validation: the dict must actually assemble
    try:
        assemble_operator(n, dict(params))  # type: ignore[arg-type]
    except KeyError as exc:
        raise RuntimeError(
            f"default_params produced a non-assembling dict "
            f"(missing {exc}); discovery is broken"
        ) from exc
    return params


def _matrix_dim(sm, n: int) -> int:
    for attr in ("n", "dim", "size", "rows_count"):
        v = getattr(sm, attr, None)
        if isinstance(v, int) and v > 0:
            return v
    return n


def sparse_to_dense(sm, n: int) -> np.ndarray:
    """Densify the SparseMatrix into a complex array.

    Handles the representation shapes the class actually uses and
    refuses with a named error otherwise — never a silently empty
    matrix.
    """
    dim = _matrix_dim(sm, n)
    M = np.zeros((dim, dim), dtype=complex)

    entries = getattr(sm, "entries", None)
    if isinstance(entries, dict):
        for key, v in entries.items():
            i, j = key
            M[i, j] = complex(v)
        if dim := M.shape[0]:
            _ = dim
        return M

    data = getattr(sm, "data", None) or getattr(sm, "cells", None)
    if isinstance(data, (list, tuple)) and data:
        for item in data:
            i, j, v = item[0], item[1], item[2]
            M[i, j] = complex(v)
        return M

    rows = getattr(sm, "rows", None)
    if isinstance(rows, dict):
        for i, row in rows.items():
            it = row.items() if isinstance(row, dict) else enumerate(row)
            for j, v in it:
                if v:
                    M[i, j] = complex(v)
        return M

    raise TypeError(
        f"SparseMatrix representation unrecognized: attrs="
        f"{[a for a in dir(sm) if not a.startswith('_')]}"
    )


@dataclass(frozen=True)
class OperatorBundle:
    """The assembled operator plus its honest metadata."""

    dense: np.ndarray
    dim: int
    hermitian: bool
    params: dict[str, object]
    frobenius: float


def build_kun_operator(
    n: int,
    params: dict[str, object] | None = None,
    *,
    normalize: bool = True,
) -> OperatorBundle:
    """Assemble, densify, and report. Hermiticity is MEASURED, not assumed.

    normalize=True divides the dense matrix by its Frobenius norm. The
    Rayleigh quotient and eigenvectors are scale-invariant, so this
    changes no physics — but the RESIDUAL is not scale-invariant, and
    the raw KoalaBear integer coefficients put ||K||_F at ~1e9, making
    an absolute tau meaningless (it would demand fifteen orders of
    magnitude below the operator's own scale). Normalized, the residual
    measures RELATIVE error: 1.0 means "as large as the operator",
    1e-6 means "a millionth of it". The unnormalized Frobenius norm is
    preserved in the bundle for provenance.
    """
    if params is None:
        params = default_params(n)
    sm = assemble_operator(n, dict(params))  # type: ignore[arg-type]
    dense = sparse_to_dense(sm, n)
    if not np.all(np.isfinite(dense)):
        raise ValueError("assembled operator contains non-finite entries")
    if not dense.any():
        raise ValueError(
            "assembled operator is entirely zero; params are degenerate"
        )
    hermitian = bool(np.allclose(dense, dense.conj().T, rtol=1e-10, atol=1e-10))
    fro = float(np.linalg.norm(dense, "fro"))
    if normalize:
        dense = dense / fro
        fro_eff = 1.0
    else:
        fro_eff = fro
    logger.info(
        "KUN operator assembled: dim=%d hermitian=%s ||K||_F=%.6e "
        "(normalized=%s, raw=%.6e) params=%s",
        dense.shape[0], hermitian, fro_eff, normalize, fro, params,
    )
    return OperatorBundle(
        dense=dense,
        dim=dense.shape[0],
        hermitian=hermitian,
        params=dict(params),
        frobenius=fro,
    )


def make_evaluator(bundle: OperatorBundle) -> ResidualEvaluator:
    """Evaluator on the assembled operator; guard per measured Hermiticity."""
    return ResidualEvaluator(bundle.dense, require_hermitian=bundle.hermitian)
