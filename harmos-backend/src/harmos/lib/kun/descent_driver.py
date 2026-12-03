"""KUN B2-M2 — the descent driver (Method of Ascending Certificate).

Chains the certificate finder (sos_prover, M1) and the Section 6 circuit
into the descent loop. Per §82.2, five phases; this driver implements the
executable skeleton of phases 1-4 and emits the phase-5 arrival
certificate:

    1. Floor (Biruni): the numerical slack is declared up front — every
       interval bound carries it; you sail to R_floor, not to 0.
    2. Axes (Ibn al-Haytham): coordinate descent, one parameter per step.
    3. Verifiable increments (al-Khwarizmi): EVERY step emits a record
       with its interval; the muqabala residue is the recorded gap.
    4. Per-step bounds (al-Kashi): R_hi must shrink MONOTONICALLY. The
       residual only ever decreases (accepted steps strictly improve;
       plateaus hold), so the interval — whose half-width scales with the
       residual — is non-increasing by construction.
    5. Arrival (Thabit + Khayyam + Karaji): when R_tilde <= tau, the SOS
       certificate is found via M1 and verified through the Section 6
       circuit. That identity IS the proof of arrival.

STEP-SIZE POLICY — per-axis adaptive, and why it matters:

    The Rayleigh residual is INVARIANT to the phase of psi, so roughly
    half the parameter axes are flat directions. A single GLOBAL step
    size collapses on them: every flat-axis visit fails both directions
    and halves the global step, starving the productive axes (observed:
    residual crawled 0.51 -> 0.34 over 2000 steps). The fix is the
    classic adaptive coordinate descent:

        success -> grow THIS axis's step (x1.6, capped)
        double failure -> shrink THIS axis's step (x0.5, floored)

    Flat axes starve themselves to the floor and stop consuming budget;
    productive axes keep large steps. An axis at the floor is skipped;
    when EVERY axis is exhausted the driver stops honestly — a stall is
    reported, never papered over.

Honest boundaries:
- The descent is derivative-free coordinate search — simple by design.
  The CERTIFICATES are the contribution; the heuristic stays off-circuit
  (§85.2).
- The interval slack is numerical; it is declared, not discovered.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys
from dataclasses import dataclass, field


def _load(name: str, attr: str):
    # Reuse a cached instance when present: two executions of the same
    # file yield distinct class objects, and isinstance across those
    # instances is always False (the dual-instance bug).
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


_prover = _load("sos_prover", "find_polynomial_sos")
_sos_r1cs = _load("section6_sos_r1cs", "build_sos_r1cs")

SosCertificate = _prover.SosCertificate
scalar_certificate = _prover.scalar_certificate
verify_certificate = _prover.verify_certificate
verify_sos_witness = _sos_r1cs.verify_witness
certificate_witness = _sos_r1cs.certificate_witness

#: Adaptive-step constants. GROW/SHRINK are the classic 1.6/0.5 pair;
#: MIN_STEP is the per-axis exhaustion floor; the cap bounds growth at
#: 8x the initial step so an early lucky direction cannot outrun the
#: landscape's curvature.
GROW = 1.6
SHRINK = 0.5
MIN_STEP = 1e-12
MAX_STEP_FACTOR = 8.0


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
    axis_steps_final: tuple[float, ...] = field(default_factory=tuple)

    @property
    def monotone(self) -> bool:
        """al-Kashi: R_hi never increases across the recorded trajectory."""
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
    if step_size <= 0:
        raise ValueError(f"step_size must be > 0; got {step_size}")

    tau_scaled = int(round(tau * scale))
    params = [float(p) for p in params0]
    n_axes = len(params)
    if n_axes < 1:
        raise ValueError("params0 must carry at least one axis")

    def evaluate(p: list[float]) -> float:
        r = residual_fn(list(p))
        if r < 0:
            raise ValueError(f"residual_fn returned negative {r}")
        return r

    axis_steps = [float(step_size)] * n_axes
    step_cap = step_size * MAX_STEP_FACTOR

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

    for step in range(1, max_steps + 1):
        if converged:
            break
        if all(s < MIN_STEP for s in axis_steps):
            break  # every axis exhausted — honest stall, recorded by absence

        axis = (step - 1) % n_axes
        s = axis_steps[axis]
        if s < MIN_STEP:
            continue  # this axis is spent; budget goes to the living

        improved = False
        for direction in (+1.0, -1.0):
            trial = list(params)
            trial[axis] += direction * s
            r_trial = evaluate(trial)
            if r_trial < r_prev:
                params = trial
                r_prev = r_trial
                improved = True
                break

        r_tilde = int(round(r_prev * scale))
        slack = max(slack_abs, abs(r_prev) * 1e-9) * scale
        r_lo = max(0, r_tilde - int(round(slack)))
        r_hi = r_tilde + int(round(slack))

        if improved:
            axis_steps[axis] = min(s * GROW, step_cap)
            prev_hi = steps[-1].r_hi
            tag = "improved" if r_hi <= prev_hi else "plateau"
            steps.append(DescentStep(
                step=step, param_index=axis, r_tilde=r_tilde,
                r_lo=r_lo, r_hi=r_hi, direction=tag,
            ))
            converged = r_tilde <= tau_scaled
        else:
            axis_steps[axis] = s * SHRINK
            steps.append(DescentStep(
                step=step, param_index=axis, r_tilde=r_tilde,
                r_lo=r_lo, r_hi=r_hi, direction="plateau",
            ))

    # ---- phase 5: arrival certificate ------------------------------------
    certificate: SosCertificate | None = None
    circuit_verified = False
    final_r_tilde = steps[-1].r_tilde
    if final_r_tilde <= tau_scaled:
        delta = tau_scaled - final_r_tilde
        certificate = scalar_certificate(delta)
        w = certificate_witness(tau_scaled, final_r_tilde, 4, 0)
        circuit_verified = verify_sos_witness(4, 0, w)
        circuit_verified = circuit_verified and verify_certificate(certificate)

    return DescentResult(
        steps=steps,
        converged=converged,
        tau_scaled=tau_scaled,
        final_r_tilde=final_r_tilde,
        certificate=certificate,
        circuit_verified=circuit_verified,
        params_final=tuple(params),
        axis_steps_final=tuple(axis_steps),
    )
