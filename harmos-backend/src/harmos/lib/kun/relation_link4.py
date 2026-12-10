"""KUN Relation-to-Oracle Gate, Link 4 (Advisor Review-7 R1, link 4):
composition across constraint classes.

Link 2 classified the production verifier: committed/Merkle side
(outer_roots, degree binding, FS-re-derived alphas) vs full-opening side
(satisfy pointwise, witness_range), and proved the pointwise/division
bridge per constraint.

  The Link-2 bridge being composed: pointwise-zero on H <=> Z_H(X)
  divides R(X) <=> R = Z_H * Q with the committed quotient Q (deg(Q) =
  deg(R) - |H|) — each class's committed form verifies R == Z_H*Q at
  O(1) random points; Link 4 composes those per-class verdicts. Link 4 composes ACROSS the constraint classes
that build_cs emits, into ONE composed acceptance statement with ONE
composed soundness bound — under the advisor's composition discipline:

  - UNION BOUND when false acceptance implies at least one of several
    bad events fired (the classes are alternatives: a forged proof need
    only corrupt ONE class).
  - PRODUCT only for repetitions with a PROVED conditional bound on
    each successive repetition (not assumed independence).
  - Fiat-Shamir transformation is NOT a third additive term appended at
    the end; it transforms the terms of the classes it touches (here:
    the FS-derived challenges are inputs to the batching and fold
    classes, so their soundness arguments already carry the FS
    reduction).

Classes (from build_cs source, mechanically partitioned):
  structural  — rhopow recurrence + alpha-power chains: deterministic
                identities; once the witness is fixed they hold or fail
                deterministically (zero probabilistic contribution; a
                forged witness failing here is CAUGHT, contributing 0 to
                the false-ACCEPTANCE bound).
  batching    — combined partials (rhopow*payload=partial, sum=combined):
                soundness rides the FS challenge rho (Schwartz-Zippel on
                the batching identity).
  folding     — fold partials + fold-equality rows: soundness rides the
                per-round FS challenges alpha_k and the committed roots
                (the FRI fold identities).

The composed statement: a proof is ACCEPTED only if every class's
verdict is ACCEPT; the composed false-acceptance bound is the SUM of the
per-class bounds (union bound over alternative bad events).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Dict, List, Tuple


class ClassKind(Enum):
    STRUCTURAL = "structural"
    BATCHING = "batching"
    FOLDING = "folding"


@dataclass
class ConstraintClass:
    kind: ClassKind
    indices: List[int]
    mechanism: str
    bound_terms: List[str] = field(default_factory=list)


@dataclass
class ClassVerdict:
    kind: ClassKind
    accepted: bool
    failed_indices: List[int]
    reason: str = ""


@dataclass
class ComposedResult:
    accepted: bool
    per_class: List[ClassVerdict]
    failed_classes: List[ClassKind]
    bound_expression: str
    bound_terms: List[Tuple[str, str]]  # (class kind, bound term)


def classify_constraints(
    cs: List[Tuple[Dict, Dict, Dict]],
    layout_probe: Callable[[Dict], str],
) -> List[ConstraintClass]:
    """Mechanically partition constraints into classes via a layout
    probe: for each constraint, the probe inspects the variable indices
    in row A/B/C and returns the class kind. The partition must COVER
    every constraint exactly once (validated by the caller)."""
    buckets: Dict[ClassKind, List[int]] = {k: [] for k in ClassKind}
    for idx, (a, b, c) in enumerate(cs):
        kind = ClassKind(layout_probe(a))
        buckets[kind].append(idx)
    return [
        ConstraintClass(kind=k, indices=v, mechanism=_MECHANISM[k])
        for k, v in buckets.items()
        if v
    ]


_MECHANISM = {
    ClassKind.STRUCTURAL: "deterministic identity (zero probabilistic contribution)",
    ClassKind.BATCHING: "FS challenge rho; Schwartz-Zippel on the batching identity",
    ClassKind.FOLDING: "per-round FS challenges alpha_k + committed roots (FRI fold)",
}


def compose_class_bounds(
    class_bounds: Dict[ClassKind, str],
    repetitions: Dict[ClassKind, int] | None = None,
) -> Tuple[str, List[Tuple[str, str]]]:
    """Compose per-class bounds under the advisor's discipline.

    UNION BOUND across classes (alternative bad events): total = sum of
    the per-class bounds. For a class with a PROVED conditional
    repetition bound (each successive repetition's bound holds given the
    preceding ones passed), the class's bound may be raised to a power
    = repetition count — the PRODUCT form — and the caller must have
    that conditional proof; this function encodes the rule, it does not
    grant unconditional independence.

    Returns (expression, terms): a human-readable composed bound and the
    per-class term list. FS is never appended as a separate term — the
    classes' own arguments carry the FS reduction (doctrine pin).
    """
    reps = repetitions or {}
    terms: List[Tuple[str, str]] = []
    parts: List[str] = []
    for kind in ClassKind:
        if kind not in class_bounds:
            continue
        b = class_bounds[kind]
        n = reps.get(kind, 1)
        if n > 1:
            terms.append((kind.value, "(%s)^%d" % (b, n)))
            parts.append("%d*(%s)" % (n, b))
        else:
            terms.append((kind.value, b))
            parts.append(b)
    expr = "eps_total <= " + " + ".join(parts)
    expr += "   [union bound across classes; FS carried inside class terms]"
    return expr, terms


def composed_acceptance(
    verdicts: List[ClassVerdict],
    class_bounds: Dict[ClassKind, str],
    repetitions: Dict[ClassKind, int] | None = None,
) -> ComposedResult:
    """The composed acceptance: AND over class verdicts; the composed
    bound is the union-bound sum. A proof is accepted only if EVERY
    class accepts; a false acceptance requires at least one class's bad
    event — hence the union bound is the sound composition."""
    failed = [v for v in verdicts if not v.accepted]
    expr, terms = compose_class_bounds(class_bounds, repetitions)
    return ComposedResult(
        accepted=not failed,
        per_class=list(verdicts),
        failed_classes=[v.kind for v in failed],
        bound_expression=expr,
        bound_terms=terms,
    )


def bind_sourced_bounds(fri_config) -> Dict[ClassKind, str]:
    """Bind REAL sourced bounds to each class (end-to-end I300 assembly
    step, 2026-12-09). Sources:
    - structural: 0 — deterministic identities (zero probabilistic mass).
    - folding: the live fri_config total (epsilon_prox + epsilon_FS +
      epsilon_commit, union-bound composed inside fri_config) — the V-B
      ledger's three-term structure, computed from CURRENT parameters.
    - batching: the Schwartz-Zippel bound on the rho-batching identity —
      one degree-1 polynomial identity over KoalaBear: bad-event prob
      <= deg/|F| <= 2^-31 per evaluation (the ledger's challenge-table
      row 1). Conservative: one evaluation.
    The composed expression then carries REAL sourced numbers, not
    placeholders. FS remains inside the folding term (fri_config's
    epsilon_FS) — never a separate additive term (doctrine)."""
    sz_batch_bits = 31  # KoalaBear |F| = 2^31; protocol-faithful bound:
    # rho drawn ONCE per proof (FS over root0) => one SZ evaluation;
    # multi-eval tightening requires protocol change (K6-B1/B2/B3).
    # Full derivation: docs/DECISIONS/KUN-BATCHING-SZ-DERIVATION.md
    return {
        ClassKind.STRUCTURAL: "0",
        ClassKind.BATCHING: "2^-%d" % sz_batch_bits,
        ClassKind.FOLDING: "2^-%.2f" % fri_config.total_bits(),
    }
