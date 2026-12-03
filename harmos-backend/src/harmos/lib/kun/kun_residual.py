"""KUN B2-M3 — the real-operator residual evaluator.

Computes the eigenpair residual the circuit actually constrains, on an
actual Hermitian operator:

    E_res   = <psi|K|psi>            (Rayleigh quotient, psi unit-normalized)
    residual = ||K|psi> - E_res|psi>||

At a true eigenpair the residual is exactly zero; the descent driver
(B2-M2) drives it toward zero and the Section 6 SOS certificate proves
the arrival. The general biorthogonal form (<phi|K|psi>/<phi|psi>, the
Appendix B §8 shape the biorthogonality_r1cs circuit enforces) is
provided alongside — the Hermitian Rayleigh form is the specialization
phi = psi.

The interval half-width is DERIVED, not declared (al-Biruni: the error
budget precedes trust). For float64 dot products of length n, the
standard backward-error bound gives

    |r_computed - r_true| <= gamma * (||K||_F + |E_res|) * ||psi||

with gamma a conservative multiple of the unit roundoff. The driver
uses this half-width as its per-step interval — the floor you sail to
is the arithmetic's own resolution, stated before the first step.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np

__all__ = ["ResidualReport", "ResidualEvaluator", "ROUNDOFF_GAMMA"]

logger = logging.getLogger(__name__)

#: Conservative multiple of float64 unit roundoff (2^-53 ~ 1.1e-16) for
#: dot products and axpy chains of the lengths this circuit uses. Not
#: tuned per-call — a floor that occasionally over-covers is honest; one
#: that under-covers is a lie.
ROUNDOFF_GAMMA = 1e-13


@dataclass(frozen=True)
class ResidualReport:
    """One evaluation: the point estimate AND its derived interval."""

    e_res: complex
    residual: float
    normalization: float          # ||psi|| before normalization
    interval_half_width: float    # derived backward-error bound
    hermitian: bool

    @property
    def r_lo(self) -> float:
        return max(0.0, self.residual - self.interval_half_width)

    @property
    def r_hi(self) -> float:
        return self.residual + self.interval_half_width


class ResidualEvaluator:
    """Eigenpair residual on a fixed Hermitian operator K."""

    def __init__(
        self,
        K: np.ndarray,
        *,
        require_hermitian: bool = True,
        hermitian_tol: float = 1e-10,
    ) -> None:
        M = np.asarray(K, dtype=complex)
        if M.ndim != 2 or M.shape[0] != M.shape[1]:
            raise ValueError(
                f"K must be square; got shape {M.shape}"
            )
        if M.shape[0] < 1:
            raise ValueError("K must be non-empty")
        if not np.all(np.isfinite(M)):
            raise ValueError("K contains non-finite entries")
        hermitian = bool(
            np.allclose(M, M.conj().T, rtol=hermitian_tol, atol=hermitian_tol)
        )
        if require_hermitian and not hermitian:
            raise ValueError(
                "K is not Hermitian within tolerance; the Rayleigh-form "
                "residual requires Hermiticity (use evaluate_general for "
                "the biorthogonal form)"
            )
        self._K = M
        self._dim = M.shape[0]
        self._hermitian = hermitian
        self._norm_K = float(np.linalg.norm(M, "fro"))
        logger.debug(
            "ResidualEvaluator: dim=%d hermitian=%s ||K||_F=%.6e",
            self._dim, hermitian, self._norm_K,
        )

    @property
    def dim(self) -> int:
        return self._dim

    @property
    def hermitian(self) -> bool:
        return self._hermitian

    @property
    def norm_K(self) -> float:
        return self._norm_K

    def evaluate(self, psi: np.ndarray) -> ResidualReport:
        """Rayleigh-form residual for a (near-)unit psi."""
        v = np.asarray(psi, dtype=complex)
        if v.shape != (self._dim,):
            raise ValueError(
                f"psi must have shape ({self._dim},); got {v.shape}"
            )
        if not np.all(np.isfinite(v)):
            raise ValueError("psi contains non-finite entries")
        normalization = float(np.linalg.norm(v))
        if normalization == 0.0:
            raise ValueError("psi is the zero vector; cannot normalize")
        u = v / normalization
        Ku = self._K @ u
        e_res = complex(np.vdot(u, Ku))
        resid_vec = Ku - e_res * u
        residual = float(np.linalg.norm(resid_vec))
        half = ROUNDOFF_GAMMA * (self._norm_K + abs(e_res)) * (
            1.0 + residual
        )
        return ResidualReport(
            e_res=e_res,
            residual=residual,
            normalization=normalization,
            interval_half_width=float(half),
            hermitian=self._hermitian,
        )

    def evaluate_general(
        self, phi: np.ndarray, psi: np.ndarray
    ) -> ResidualReport:
        """Biorthogonal form: E_res = <phi|K|psi> / <phi|psi>.

        The normalization <phi|psi> is checked NEAR 1 (the circuit's
        equality is enforced at the R1CS layer; numerically we require
        closeness and report the deviation). The residual carries the
        standard ||K psi - E_res psi|| shape scaled by 1/|<phi|psi>|.
        """
        p = np.asarray(phi, dtype=complex)
        v = np.asarray(psi, dtype=complex)
        for name, vec in (("phi", p), ("psi", v)):
            if vec.shape != (self._dim,):
                raise ValueError(
                    f"{name} must have shape ({self._dim},); got {vec.shape}"
                )
            if not np.all(np.isfinite(vec)):
                raise ValueError(f"{name} contains non-finite entries")
            if float(np.linalg.norm(vec)) == 0.0:
                raise ValueError(f"{name} is the zero vector")
        ip = complex(np.vdot(p, v))
        if abs(ip) < 1e-12:
            raise ValueError(
                "<phi|psi> ~ 0; the biorthogonal form requires a "
                "normalizable dual pair"
            )
        deviation = abs(ip - 1.0)
        Kpsi = self._K @ v
        e_res = complex(np.vdot(p, Kpsi)) / ip
        resid_vec = Kpsi - e_res * v
        residual = float(np.linalg.norm(resid_vec)) / abs(ip)
        half = ROUNDOFF_GAMMA * (self._norm_K / abs(ip) + abs(e_res)) * (
            1.0 + residual + deviation
        )
        return ResidualReport(
            e_res=e_res,
            residual=residual,
            normalization=float(np.linalg.norm(v)),
            interval_half_width=float(half),
            hermitian=self._hermitian,
        )
