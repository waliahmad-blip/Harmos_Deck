"""KUN statement kernel — named statement identifiers (advisor Review-3,
proposed architecture). Every claim KUN can prove gets ONE id, and the id
carries its public-input contract. A proof never authorizes itself; the
CALLER names the statement id it will accept.

Statements (advisor-authored names, reserved verbatim):
  kun-exact-eigenpair-v1   bound matrix + NONZERO vector satisfy Mv = lv exactly
  kun-bounded-residual-v1  stated residual threshold; tau bounds the SQUARED
                           norm (documented choice; equality is accepting)
  kun-trajectory-v1        named operator, specified steps, bound input -> bound output
  kun-convergence-v1       RESERVED until an explicit real-domain theorem
                           connects the certificate to convergence (advisor rule)

KUN-specific honesty note (advisor): for the 2x2 construction v=(b, l-a),
one residual coordinate vanishes by construction and the other is the
negative characteristic polynomial at l. If the spectrum check enforces
that polynomial, the residual check is NOT an independent approximate-
eigenpair test — fine for the EXACT statement provided the vector is
nonzero; a different product from checking a separately supplied
approximate vector. Both products are preserved under distinct ids.
"""
from __future__ import annotations

from dataclasses import dataclass, field


class StatementKernelError(ValueError):
    pass


EXACT_EIGENPAIR_V1 = "kun-exact-eigenpair-v1"
BOUNDED_RESIDUAL_V1 = "kun-bounded-residual-v1"
TRAJECTORY_V1 = "kun-trajectory-v1"
CONVERGENCE_V1 = "kun-convergence-v1"

KNOWN_STATEMENTS = {
    EXACT_EIGENPAIR_V1,
    BOUNDED_RESIDUAL_V1,
    TRAJECTORY_V1,
    CONVERGENCE_V1,
}


@dataclass(frozen=True)
class PublicInputs:
    """Validated public inputs for one statement claim."""
    statement_id: str
    matrix: tuple[tuple[float, ...], ...] | None = None
    eigenvalue: float | None = None
    vector: tuple[float, ...] | None = None
    tau: float | None = None
    operator_steps: int | None = None
    extras: dict = field(default_factory=dict)


def _require_matrix(m) -> tuple[tuple[float, ...], ...]:
    if not m or not all(isinstance(r, (tuple, list)) and r for r in m):
        raise StatementKernelError("matrix must be a nonempty list of nonempty rows")
    w = len(m[0])
    if any(len(r) != w for r in m):
        raise StatementKernelError("matrix rows must be rectangular")
    return tuple(tuple(float(x) for x in r) for r in m)


def validate_public_inputs(statement_id: str, **kwargs) -> PublicInputs:
    """Validate the public-input contract for ONE named statement.
    Raises StatementKernelError on any contract violation; the zero-vector
    and threshold-equality edges have EXPLICIT verdicts (build-order item 2)."""
    if statement_id not in KNOWN_STATEMENTS:
        raise StatementKernelError(f"unknown statement id: {statement_id!r}")
    if statement_id == EXACT_EIGENPAIR_V1:
        m = _require_matrix(kwargs.get("matrix"))
        ev = kwargs.get("eigenvalue")
        vec = kwargs.get("vector")
        if ev is None or vec is None:
            raise StatementKernelError("exact-eigenpair requires eigenvalue and vector")
        vec = tuple(float(x) for x in vec)
        if len(vec) != len(m):
            raise StatementKernelError("vector length must equal matrix order")
        # EXPLICIT zero-vector verdict: the EXACT statement requires NONZERO.
        if all(x == 0.0 for x in vec):
            raise StatementKernelError(
                "zero vector rejected: kun-exact-eigenpair-v1 requires a NONZERO vector")
        return PublicInputs(statement_id=statement_id, matrix=m,
                            eigenvalue=float(ev), vector=vec)
    if statement_id == BOUNDED_RESIDUAL_V1:
        m = _require_matrix(kwargs.get("matrix"))
        tau = kwargs.get("tau")
        vec = kwargs.get("vector")
        ev = kwargs.get("eigenvalue")
        if tau is None or tau < 0:
            raise StatementKernelError("bounded-residual requires tau >= 0")
        if vec is None or ev is None:
            raise StatementKernelError("bounded-residual requires eigenvalue and vector")
        vec = tuple(float(x) for x in vec)
        if len(vec) != len(m):
            raise StatementKernelError("vector length must equal matrix order")
        # Threshold-equality edge: tau bounds the SQUARED norm; equality ACCEPTS.
        # Documented here so the fixture has an explicit, tested verdict.
        return PublicInputs(statement_id=statement_id, matrix=m,
                            eigenvalue=float(ev), vector=vec, tau=float(tau))
    if statement_id == TRAJECTORY_V1:
        steps = kwargs.get("operator_steps")
        if steps is None or steps < 1:
            raise StatementKernelError("trajectory requires operator_steps >= 1")
        return PublicInputs(statement_id=statement_id,
                            operator_steps=int(steps),
                            extras={k: v for k, v in kwargs.items()
                                    if k != "operator_steps"})
    # CONVERGENCE_V1: reserved — accepts nothing yet by advisor rule.
    raise StatementKernelError(
        "kun-convergence-v1 is RESERVED until an explicit real-domain theorem "
        "connects the certificate to convergence; no public-input contract yet")


def residual_squared(m, vec, ev) -> float:
    """Squared Euclidean residual norm ||Mv - l*v||^2^ (helper for the
    bounded-residual verdict; kept in the kernel so the tau semantics and
    the arithmetic live in the same audited place)."""
    n = len(m)
    res = 0.0
    for i in range(n):
        row = m[i]
        mv = sum(row[j] * vec[j] for j in range(len(row)))
        d = mv - ev * vec[i]
        res += d * d
    return res
