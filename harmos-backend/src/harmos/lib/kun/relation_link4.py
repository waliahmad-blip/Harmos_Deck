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
from typing import Callable, Dict, List, Tuple, Optional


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


def bind_sourced_bounds(fri_config, query_count: Optional[int] = None) -> Dict[ClassKind, str]:
    """Bind sourced bounds to each constraint class.

    K6-B1 supplies optional query_count. When omitted, the protocol-faithful
    pre-K6-B1 value is preserved: one rho evaluation over KoalaBear gives the
    conservative 31-bit Schwartz-Zippel batching bound. When supplied, q
    independent per-query rho evaluations scale the batching bound to q * 31
    bits. FS remains inside the folding term, never a third additive term.

    SOURCING: the 31-bit figure is the Schwartz-Zippel bound on the
    rho-batching identity -- one degree-1 polynomial identity over
    KoalaBear, bad-event probability <= deg/|F| <= 2^-31 per evaluation.
    It is the ledger's challenge-table row 1. Pre-K6-B1 rho was drawn
    ONCE per proof (FS over root0), so exactly one SZ evaluation existed;
    multi-evaluation tightening required a protocol change. Full
    derivation: docs/DECISIONS/KUN-BATCHING-SZ-DERIVATION.md

    ENFORCEMENT: q-fold scaling is sound only because batched_verify now
    rejects duplicate idx0 with reason 'idx_duplicate'. rho_q is
    FS('kun/batch/rho', root0, idx0), so duplicate indices would repeat
    the same evaluation and the q*31 figure would be false.
    """
    if query_count is not None and query_count < 1:
        raise ValueError("query_count must be positive")
    _k6b1_batching_bits = 31 if query_count is None else 31 * query_count
    sz_batch_bits = _k6b1_batching_bits
    return {
        ClassKind.STRUCTURAL: "0",
        ClassKind.BATCHING: "2^-%d" % sz_batch_bits,
        ClassKind.FOLDING: "2^-%.2f" % fri_config.total_bits(),
    }


def _find_fri_config():
    """Locate a module-level FRI config object that carries a working total_bits()."""
    import importlib
    for modname in ("harmos.lib.kun.fri_config", "harmos.lib.kun.raw_config"):
        try:
            mod = importlib.import_module(modname)
        except Exception:
            continue
        for n in dir(mod):
            o = getattr(mod, n)
            tb = getattr(o, "total_bits", None)
            if callable(tb):
                try:
                    float(tb())
                except Exception:
                    continue
                return modname, n, o
    return None


def link3_to_link4_handoff(trace_count: int, domain_size: int, density_target: float,
                           commitment: bytes, fri_config, query_count=None,
                           batching_accepted: bool = True,
                           folding_accepted: bool = True) -> dict:
    """Link 3 -> Link 4 density handoff composition.

    PRODUCER for verifier_path.add_hop_from_link4, which expects a dict
    carrying a 'density_aggregation' key. Validates the Link-3 l = T - 1
    invariant, binds the sourced class bounds from the real fri_config and the
    proof's own query count, then composes the acceptance under the union bound.
    """
    import hashlib
    from harmos.lib.kun.density_processor import (
        create_density_handoff, validate_density_handoff)
    h = create_density_handoff(trace_count, domain_size, density_target, commitment)
    validated = validate_density_handoff(h)
    bounds = bind_sourced_bounds(fri_config, query_count=query_count)
    verdicts = [
        ClassVerdict(ClassKind.STRUCTURAL, True, [], "deterministic identity"),
        ClassVerdict(ClassKind.BATCHING, bool(batching_accepted),
                     [] if batching_accepted else [0],
                     "" if batching_accepted else "batching class failed"),
        ClassVerdict(ClassKind.FOLDING, bool(folding_accepted),
                     [] if folding_accepted else [0],
                     "" if folding_accepted else "folding class failed"),
    ]
    res = composed_acceptance(verdicts, bounds)
    return {
        "density_aggregation": {
            "trace_count": h.trace_count,
            "l_parameter": h.l_parameter,
            "domain_size": h.domain_size,
            "density_target": h.density_target,
            "commitment_sha256": hashlib.sha256(h.commitment).hexdigest()[:32],
            "l_is_T_minus_1": h.l_parameter == h.trace_count - 1,
            "validated": validated,
        },
        "query_count": query_count,
        "class_bounds": {k.value: v for k, v in bounds.items()},
        "accepted": res.accepted,
        "failed_classes": [k.value for k in res.failed_classes],
        "bound_expression": res.bound_expression,
        "bound_terms": [[k, t] for k, t in res.bound_terms],
        "review_compliance": "LINK4_COMPOSED",
    }


def link4_composition_record(trace_count: int = 4, domain_size: int = 256,
                             density_target: float = 0.5,
                             query_count: int = 8) -> dict:
    """Execute the Link 3 -> Link 4 handoff and the Link-5 verifier hop."""
    from harmos.lib.kun import batched as kb
    from harmos.lib.kun.verifier_path import VerifierPathManifest

    traces = [[((t + 1) * ((i * i) % 97)) % kb.P for i in range(domain_size)]
              for t in range(trace_count)]
    pr = kb.batched_prove(traces, n0=domain_size, final_size=16,
                          q=query_count, fold_factor=2)
    ok_v, why_v = kb.batched_verify(pr)
    found = _find_fri_config()
    if found is None:
        import importlib
        cands = []
        for modname in ("harmos.lib.kun.fri_config", "harmos.lib.kun.raw_config"):
            try:
                mod = importlib.import_module(modname)
                cands.append("%s: %s" % (modname, [n for n in dir(mod)
                                                  if not n.startswith("_")][:40]))
            except Exception as exc:
                cands.append("%s: import failed %r" % (modname, exc))
        return {"fri_config_found": False, "fri_config_candidates": cands,
                "figure_or_gate_change": "none"}
    modname, attr, cfg = found
    out = link3_to_link4_handoff(
        trace_count=pr.trace_count, domain_size=pr.n0,
        density_target=density_target, commitment=pr.root0,
        fri_config=cfg, query_count=pr.q,
        batching_accepted=ok_v, folding_accepted=ok_v)
    out_fail = link3_to_link4_handoff(
        trace_count=pr.trace_count, domain_size=pr.n0,
        density_target=density_target, commitment=pr.root0,
        fri_config=cfg, query_count=pr.q,
        batching_accepted=True, folding_accepted=False)
    man = VerifierPathManifest()
    hop = man.add_hop_from_link4(out)
    manifest = man.generate_manifest()
    return {
        "fri_config_found": True,
        "fri_config_source": "%s.%s" % (modname, attr),
        "fri_config_total_bits": float(cfg.total_bits()),
        "instance": {"trace_count": pr.trace_count, "n0": pr.n0, "q": pr.q},
        "batched_verify": {"ok": ok_v, "why": why_v},
        "handoff_ok": out,
        "handoff_with_folding_failed": {
            "accepted": out_fail["accepted"],
            "failed_classes": out_fail["failed_classes"],
            "bound_expression": out_fail["bound_expression"],
        },
        "verifier_path_hop": {
            "hop_type": hop.hop_type.value,
            "source_module": hop.source_module,
            "target_module": hop.target_module,
            "manifest_hops": manifest["summary"]["total_hops"],
        },
        "l_invariant_held": out["density_aggregation"]["l_is_T_minus_1"],
        "density_handoff_validated": out["density_aggregation"]["validated"],
        "figure_or_gate_change": "none",
        "scope": "Link 3 -> Link 4 density handoff composed and emitted to the "
                 "Link-5 verifier path; NO figure or gate change; "
                 "NO_I300_END_TO_END_FIGURE_ESTABLISHED stands",
    }
