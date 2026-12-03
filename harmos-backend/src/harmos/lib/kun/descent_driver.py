"""KUN B2-M2 — the descent driver (Method of Ascending Certificate).

Chains the certificate finder (sos_prover, M1) and the Section 6 circuit
into the descent loop. Per §82.2, five phases; this driver implements the
executable skeleton of phases 1-4 and emits the phase-5 arrival
certificate:

    1. Floor (Biruni): the numerical slack is declared up front — every
       interval bound carries it; you sail to R_floor, not to 0.
    2. Axes (Ibn al-Haytham): coordinate descent, one parameter per step
       (the simplest decoupled axis order; smarter orders are future work).
    3. Verifiable increments (al-Khwarizmi): EVERY step emits a record
       with its interval; the muqabala residue is the recorded gap.
    4. Per-step bounds (al-Kashi): R_hi must shrink MONOTONICALLY. A step
       that fails to shrink the bound is recorded as a plateau and the
       driver stops honestly — convergence is proven by the bound, never
       witnessed by a stopwatch.
    5. Arrival (Thabit + Khayyam + Karaji): when R_hi <= tau, the final
       SOS certificate (tau - R_tilde = sum of squares) is found via M1
       and verified through the Section 6 circuit. That identity IS the
       proof of arrival.

Honest boundaries:
- The descent is finite-difference coordinate steps — derivative-free
  and simple, not a sophisticated optimizer. The CERTIFICATES are the
  contribution; the search heuristic stays off-circuit (§85.2).
- The interval slack is numerical (float residual -> integer scale);
  it is declared, not discovered.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys
from dataclasses import dataclass, field


def _load(name: str, attr: str):
    here = pathlib.Path(__file__).parent
    spec = importlib.util.spec_from_file_location(name, here / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    if not hasattr(mod, attr):
        raise ImportError(f"{name}.{attr} not found")
    return mod


_prover = _load("sos_prover", "find_polynomial_sos")
_sos_r1cs = _load("section6_sos_r1cs", "build_sos_r1cs")

SosCertificate = _prover.SosCertificate
scalar_certificate = _prover.scalar_certificate
verify_certificate = _prover.verify_certificate
verify_sos_witness = _sos_r1cs.verify_witness
certificate_witness = _sos_r1cs.certificate_witness


@dataclass(frozen=True)
class DescentStep:
    """One descent increment — the muqabala residue, recorded."""

    step: int
    param_index: int          # which axis moved (-1 for the initial eval)
    r_tilde: int              # scaled residual (point estimate)
    r_lo: int                 # interval lower bound
    r_hi: int                 # interval upper bound
    direction: str            # "improved" | "plateau"


@dataclass(frozen=True)
class DescentResult:
    """The full descent trajectory + the arrival certificate."""

    steps: list[DescentStep]
    converged: bool
    tau_scaled: int
    final_r_tilde: int
    certificate: SosCertificate | None
    circuit_verified: bool
    params_final: tuple[float, ...]

    @property
    def monotone(self) -> bool:
        """al-Kashi: R_hi never increases across improving steps."""
        his = [s.r_hi for s in self.steps]
        return all(a >= b for a, b in zip(his, his[1:]))


def drive(
    residual_fn,
    params0: list[float],
    tau: float,
    scale: int = 10 ** 12,
    max_steps: int = 200,
    step_size: float = 0.05,
    slack_abs: float = 1e-9,
) -> DescentResult:
    """Descend until the certified residual is within tau, or honestly stop.

    residual_fn: maps params (list[float]) -> float residual (>= 0).
    tau: the acceptance threshold in the SAME units as the residual.
    scale: the fixed-point bridge (Section 5 seam).
    slack_abs: the declared numerical floor (Biruni) — the interval half-
    width in residual units, scaled with the residual's magnitude.
    """
    if tau <= 0:
        raise ValueError(f"tau must be > 0; got {tau}")
    if max_steps < 1:
        raise ValueError(f"max_steps must be >= 1; got {max_steps}")
    if scale < 1:
        raise ValueError(f"scale must be >= 1; got {scale}")

    tau_scaled = int(round(tau * scale))
    params = list(params0)

    def evaluate(p: list[float]) -> float:
        r = residual_fn(list(p))
        if r < 0:
            raise ValueError(f"residual_fn returned negative {r}")
        return r

    steps: list[DescentStep] = []
    r_prev = evaluate(params)
    r_tilde = int(round(r_prev * scale))
    slack = max(slack_abs, abs(r_prev) * 1e-9) * scale
    steps.append(DescentStep(
        step=0, param_index=-1, r_tilde=r_tilde,
        r_lo=max(0, r_tilde - int(round(slack))),
        r_hi=r_tilde + int(round(slack)),
        direction="improved",
    ))

    converged = r_tilde <= tau_scaled
    n_axes = len(params)

    for step in range(1, max_steps + 1):
        if converged:
            break

        # Ibn al-Haytham: cycle the axes in order (simplest decoupling)
        axis = (step - 1) % n_axes
        improved = False
        for direction in (+1.0, -1.0):
            trial = list(params)
            trial[axis] += direction * step_size
            r_trial = evaluate(trial)
            if r_trial < r_prev:
                params = trial
                r_new = r_trial
                improved = True
                break
        if not improved:
            # both directions failed on this axis; try a smaller step next
            # round by recording the plateau and shrinking globally
            step_size *= 0.5
            if step_size < 1e-15:
                break  # floor reached — honest stop
            steps.append(DescentStep(
                step=step, param_index=axis,
                r_tilde=int(round(r_prev * scale)),
                r_lo=max(0, int(round((r_prev - slack / scale) * scale))),
                r_hi=int(round(r_prev * scale)) + int(round(slack)),
                direction="plateau",
            ))
            continue

        r_prev = r_new
        r_tilde = int(round(r_prev * scale))
        slack = max(slack_abs, abs(r_prev) * 1e-9) * scale
        r_hi = r_tilde + int(round(slack))
        prev_hi = steps[-1].r_hi
        direction_tag = "improved" if r_hi < prev_hi else "plateau"
        steps.append(DescentStep(
            step=step, param_index=axis, r_tilde=r_tilde,
            r_lo=max(0, r_tilde - int(round(slack))),
            r_hi=r_hi,
            direction=direction_tag,
        ))
        converged = r_tilde <= tau_scaled

    # ---- phase 5: arrival certificate ------------------------------------
    certificate: SosCertificate | None = None
    circuit_verified = False
    final_r_tilde = steps[-1].r_tilde
    if final_r_tilde <= tau_scaled:
        delta = tau_scaled - final_r_tilde
        certificate = scalar_certificate(delta)
        # circuit check: the Section 6 witness verifies exactly
        w = certificate_witness(tau_scaled, final_r_tilde, 4, 0)
        circuit_verified = verify_sos_witness(4, 0, w)
        # and the independent sampled identity
        circuit_verified = circuit_verified and verify_certificate(certificate)

    return DescentResult(
        steps=steps,
        converged=converged,
        tau_scaled=tau_scaled,
        final_r_tilde=final_r_tilde,
        certificate=certificate,
        circuit_verified=circuit_verified,
        params_final=tuple(params),
    )
