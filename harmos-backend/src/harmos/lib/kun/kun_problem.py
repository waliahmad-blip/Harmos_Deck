"""KUN B2-M3 — the descent problem over the eigenvector manifold.

Couples ResidualEvaluator (kun_residual) to the B2-M2 driver: the search
parameters are the real and imaginary parts of psi (2d reals); every
evaluation re-normalizes onto the unit sphere (the manifold projection),
so the descent moves on the space the Rayleigh quotient lives on.

Non-finite parameter vectors are handled by a BARRIER — a large finite
penalty residual, the standard exterior-penalty shape — so the driver's
plateau machinery absorbs bad regions instead of crashing. A zero
projection (all parameters collapsing to zero) is likewise a barrier
point. Both are counted and reported in DescentStats.
"""

from __future__ import annotations

import importlib.util
import logging
import pathlib
import sys
from dataclasses import dataclass

import numpy as np

__all__ = ["KunDescentProblem", "DescentStats"]

logger = logging.getLogger(__name__)


def _load(name: str, attr: str):
    # Reuse a cached instance when present: two executions of the same
    # file yield distinct class objects, and an isinstance check across
    # those instances is always False (the dual-instance bug that broke
    # KunDescentProblem's evaluator type check).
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


ResidualEvaluator = _load("kun_residual", "ResidualEvaluator").ResidualEvaluator
ResidualReport = _load("kun_residual", "ResidualReport")

#: Exterior-penalty magnitude. Large enough that any plateau-halving
#: descent prefers literally any feasible direction; finite so the
#: driver's arithmetic never sees inf/nan.
BARRIER = 1e12


@dataclass(frozen=True)
class DescentStats:
    """Bookkeeping from one driver run through this problem."""

    evaluations: int
    barrier_hits: int
    projection_failures: int
    final_normalization: float
    final_e_res: complex
    final_interval_half_width: float


class KunDescentProblem:
    """residual_fn over the unit-sphere manifold for a fixed operator."""

    def __init__(self, evaluator: ResidualEvaluator) -> None:
        if not isinstance(evaluator, ResidualEvaluator):
            raise TypeError(
                "evaluator must be a ResidualEvaluator; got "
                f"{type(evaluator).__name__}"
            )
        self._ev = evaluator
        self._d = evaluator.dim
        self._n_params = 2 * self._d
        self._evaluations = 0
        self._barrier_hits = 0
        self._projection_failures = 0
        self.last_report: ResidualReport | None = None

    # ---- introspection ---------------------------------------------------
    @property
    def n_params(self) -> int:
        return self._n_params

    @property
    def dim(self) -> int:
        return self._d

    def stats(self) -> DescentStats:
        lr = self.last_report
        return DescentStats(
            evaluations=self._evaluations,
            barrier_hits=self._barrier_hits,
            projection_failures=self._projection_failures,
            final_normalization=lr.normalization if lr else 0.0,
            final_e_res=lr.e_res if lr else 0j,
            final_interval_half_width=(
                lr.interval_half_width if lr else 0.0
            ),
        )

    # ---- the manifold ------------------------------------------------------
    def to_psi(self, params: list[float]) -> np.ndarray | None:
        """Project 2d reals onto a unit complex psi, or None if degenerate."""
        if len(params) != self._n_params:
            raise ValueError(
                f"expected {self._n_params} params; got {len(params)}"
            )
        arr = np.asarray(params, dtype=float)
        if not np.all(np.isfinite(arr)):
            return None
        psi = arr[: self._d] + 1j * arr[self._d:]
        nrm = float(np.linalg.norm(psi))
        if nrm < 1e-300:  # underflow-level collapse: a barrier point
            self._projection_failures += 1
            return None
        return psi / nrm

    def residual_fn(self, params: list[float]) -> float:
        """The driver-facing residual: barrier-guarded, manifold-projected."""
        self._evaluations += 1
        psi = self.to_psi(params)
        if psi is None:
            self._barrier_hits += 1
            return BARRIER
        try:
            report = self._ev.evaluate(psi)
        except ValueError as exc:
            # only reachable on pathological projections; the barrier
            # absorbs it and the plateau machinery records the region
            logger.debug("barrier via evaluator: %s", exc)
            self._barrier_hits += 1
            return BARRIER
        self.last_report = report
        return report.residual
