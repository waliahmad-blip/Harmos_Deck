"""K6 / I300 — the comparison gadget: sigma <= tau_sq in-circuit.

Research prototype. Part of the I300 research statement's constraint
system. NOT the deployed verifier; establishes no end-to-end security.

Closes the FIRST of the four obligations declared by
k6_i300_residual_r1cs: enforce sigma <= tau_sq inside the constraint
system, accepting equality (the founder's non-strict decision, 453596f).

THE CONSTRUCTION (single-sided bit decomposition):

    variables: one, sigma, tau, diff, and K bits each for sigma, tau, diff
    constraints:
      1. sigma = sum_i 2^i * s_i          (reconstruction = range check)
      2. tau   = sum_i 2^i * t_i
      3. diff  = tau - sigma              (field linear form)
      4. diff  = sum_i 2^i * d_i
      5. b * b = b for every bit cell     (booleanity, 3K+0 constraints)

    K = 24, sized by a THEOREM, not a guess:

      Acceptance iff there exist K-bit d with d == (tau - sigma) mod p.
      The alias d = tau - sigma + p requires sigma - tau = p - d
      > p - 2^K; but sigma - tau < 2^K (both decomposed), and
      2^K < p - 2^K  <=>  2^(K+1) < p.  For K = 24:
      2^25 = 33,554,432 < p = 2,130,706,433.  The alias is impossible.
      Hence d = tau - sigma exactly, so sigma <= tau. Equality gives
      d = 0: accepted. QEDA (quoted-enough, dense, and auditable).

      A 2^K-slack (z-bit) variant was considered and REJECTED: over
      KoalaBear with 2^K > p/2 the z=1 branch admits a K-bit
      decomposition for EVERY sigma > tau gap — a systematic
      false-accept. The rejected design is documented here so it is
      not reinvented.

OPERATING DOMAIN: sigma and tau are KoalaBear BASE-FIELD integers in
[0, 2^2^). The fixed-point threshold of scaling.py lives in the base
field, so this is the natural home; integrating the extension-valued
residual row (whose sigma generically has nonzero higher coefficients)
requires the base-field projection to be justified — a named open
obligation, handled honestly by to_base_checked below which REFUSES
extension-magnitude values rather than silently truncating.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

# ---------------------------------------------------------------------------
# KoalaBear base field (self-contained; no import coupling).
# ---------------------------------------------------------------------------

KOALABEAR_P = 2**31 - 2**24 + 1        # 2,130,706,433
K_BITS = 24
VALUE_MAX = 1 << K_BITS                # exclusive upper bound for sigma, tau

# Sizing theorem pin: the no-false-accept condition.
assert (1 << (K_BITS + 1)) < KOALABEAR_P, (
    "K sizing broken: 2^(K+1) must be < p for the wraparound proof")


def fp_add(a: int, b: int) -> int:
    return (a + b) % KOALABEAR_P


def fp_sub(a: int, b: int) -> int:
    return (a - b) % KOALABEAR_P


def fp_mul(a: int, b: int) -> int:
    return (a * b) % KOALABEAR_P


# ---------------------------------------------------------------------------
# Variable layout.
# ---------------------------------------------------------------------------

IDX_ONE = 0
IDX_SIGMA = 1
IDX_TAU = 2
IDX_DIFF = 3
IDX_S_BITS = 4                                   # s_0 .. s_{K-1}
IDX_T_BITS = IDX_S_BITS + K_BITS                 # t_0 .. t_{K-1}
IDX_D_BITS = IDX_T_BITS + K_BITS                 # d_0 .. d_{K-1}
NUM_VARS = IDX_D_BITS + K_BITS                   # 4 + 3K = 76

BIT_WEIGHTS: List[int] = [(1 << i) for i in range(K_BITS)]

LinComb = Dict[int, int]


def _lc(*pairs: Tuple[int, int]) -> LinComb:
    return dict(pairs)


class Constraint:
    __slots__ = ("a", "b", "c", "label")

    def __init__(self, a: LinComb, b: LinComb, c: LinComb, label: str):
        self.a = a
        self.b = b
        self.c = c
        self.label = label


def build_constraints() -> Tuple[Constraint, ...]:
    """The 3K + 4 constraints of the comparison gadget (K=24 -> 76):
    three reconstructions plus diff_definition, plus 3K booleanity."""
    one = _lc((IDX_ONE, 1))
    cons: List[Constraint] = []

    # Reconstructions (each doubles as the range check < 2^K).
    cons.append(Constraint(
        _lc(*[(IDX_S_BITS + i, BIT_WEIGHTS[i]) for i in range(K_BITS)]),
        one, _lc((IDX_SIGMA, 1)), "sigma_reconstruct"))
    cons.append(Constraint(
        _lc(*[(IDX_T_BITS + i, BIT_WEIGHTS[i]) for i in range(K_BITS)]),
        one, _lc((IDX_TAU, 1)), "tau_reconstruct"))

    # diff = tau - sigma (field linear form).
    cons.append(Constraint(
        _lc((IDX_TAU, 1), (IDX_SIGMA, KOALABEAR_P - 1)),
        one, _lc((IDX_DIFF, 1)), "diff_definition"))

    # diff reconstruction.
    cons.append(Constraint(
        _lc(*[(IDX_D_BITS + i, BIT_WEIGHTS[i]) for i in range(K_BITS)]),
        one, _lc((IDX_DIFF, 1)), "diff_reconstruct"))

    # Booleanity: b * b = b for z-free bit cells (3K constraints).
    for base, name in ((IDX_S_BITS, "s"), (IDX_T_BITS, "t"),
                       (IDX_D_BITS, "d")):
        for i in range(K_BITS):
            idx = base + i
            cons.append(Constraint(
                _lc((idx, 1)), _lc((idx, 1)), _lc((idx, 1)),
                f"bool_{name}{i}"))

    return tuple(cons)


# ---------------------------------------------------------------------------
# Witness construction.
# ---------------------------------------------------------------------------

def _bits_of(value: int) -> List[int]:
    if value >= VALUE_MAX:
        raise ValueError(
            f"value {value} exceeds the gadget domain [0, 2^{K_BITS}); "
            "in-circuit this manifests as an unsatisfiable reconstruction")
    return [(value >> i) & 1 for i in range(K_BITS)]


def build_witness(sigma: int, tau: int) -> List[int]:
    """Honest witness for sigma <= tau. Raises ValueError when sigma or
    tau is outside [0, 2^K) — the build-time face of the range check."""
    sigma %= KOALABEAR_P
    tau %= KOALABEAR_P
    s_bits = _bits_of(sigma)
    t_bits = _bits_of(tau)
    diff = fp_sub(tau, sigma)
    d_bits = _bits_of(diff)   # raises when diff >= 2^K (i.e. sigma > tau)
    w: List[int] = [1, sigma, tau, diff]
    w += s_bits + t_bits + d_bits
    assert len(w) == NUM_VARS
    return w


def try_build_witness(sigma: int, tau: int) -> Tuple[bool, str, List[int]]:
    """(accepted, reason, witness-or-[]) — the circuit-facing verdict."""
    try:
        w = build_witness(sigma, tau)
    except ValueError as exc:
        return False, str(exc), []
    ok, why = satisfy(w)
    return ok, why, (w if ok else [])


def _dot(lc: LinComb, w: List[int]) -> int:
    acc = 0
    for idx, coeff in lc.items():
        acc = (acc + coeff * w[idx]) % KOALABEAR_P
    return acc


def satisfy(w: List[int]) -> Tuple[bool, str]:
    """Check every constraint. Returns (ok, first_failed_label or 'ok')."""
    if len(w) != NUM_VARS:
        return False, "witness_len"
    if w[IDX_ONE] != 1:
        return False, "one_not_one"
    for con in build_constraints():
        lhs = fp_mul(_dot(con.a, w), _dot(con.b, w))
        rhs = _dot(con.c, w)
        if lhs != rhs:
            return False, con.label
    return True, "ok"


# ---------------------------------------------------------------------------
# Bridge from the residual row (honest base-field projection).
# ---------------------------------------------------------------------------

def to_base_checked(ext_elem: Tuple[int, ...]) -> int:
    """Project an extension element to its constant coefficient, REFUSING
    extension-magnitude values (nonzero higher coefficients) instead of
    silently truncating. The extension-integration justification is a
    named open obligation of the residual row."""
    if any(c != 0 for c in ext_elem[1:]):
        raise ValueError(
            "extension-magnitude value cannot enter the base-field "
            "comparison gadget without a justified projection — named "
            "open obligation, not silently truncated")
    return ext_elem[0] % KOALABEAR_P


OPEN_OBLIGATIONS: Tuple[str, ...] = (
    "justify the base-field projection of the extension-valued residual "
    "sigma (fixed-point encoding argument) before wiring the gadget into "
    "the Section 4 row",
    "size K from the REAL fixed-point range of scaling.py (K=24 is "
    "proved safe; adequacy for actual tau values is separate)",
    "deploy the gadget inside the complete statement's Section 4 and "
    "flip the residual-note obligation",
    "audit bit-cost: 3K booleanity constraints per comparison; batch "
    "range checks if the complete statement needs many",
)


def report() -> str:
    cons = build_constraints()
    lines = [
        "Comparison gadget: sigma <= tau_sq, equality-accepting",
        f"  K = {K_BITS} (sizing theorem: 2^(K+1) < p pinned by assert)",
        f"  variables: {NUM_VARS}   constraints: {len(cons)}",
        "  rejected design: 2^K-slack z-bit comparator (systematic",
        "  false-accept over KoalaBear when 2^K > p/2) — documented,",
        "  not reinvented",
        "  open obligations:",
    ]
    for ob in OPEN_OBLIGATIONS:
        lines.append(f"    - {ob}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
    for s, t, expect in ((5, 10, True), (10, 10, True), (11, 10, False),
                         (0, 0, True), (VALUE_MAX - 1, 0, False)):
        ok, why, _ = try_build_witness(s, t)
        print(f"  sigma={s:>3} tau={t:>3}: accepted={ok}  (expected {expect})")
        assert ok == expect, "gadget verdict disagrees with expectations"
    print("  all boundary cases agree")
