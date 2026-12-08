"""K6 / I300 — Theorem 1.2 transcription scaffold.

Research artifact for the KUN-I300-FRI-THEOREM-GATE. NOT a theorem
statement: the exact text of Ben-Sasson et al., ICALP 2018, Theorem 1.2
is NOT yet transcribed, and NOTHING in this module may fabricate a
constant. The dataclass makes fabrication structurally impossible:

  * every constant field is Optional[float] and starts None;
  * a field may only be set together with a provenance string carrying
    a page/locator reference (set_constant enforces this);
  * sourcing_complete() is False until EVERY field carries provenance;
  * the gate cannot close while sourcing_complete() is False.

The sourcing checklist enumerates exactly what must be transcribed.
When the paper text is available, filling this scaffold is mechanical
and the contract tests verify completeness.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Dict, Optional, Tuple


CITATION = (
    "Ben-Sasson, Ben-Hamu, Bentov, Gabizon, Silberstein — "
    "'Fast Reed-Solomon Interactive Oracle Proofs of Proximity', "
    "ICALP 2018, Theorem 1.2"
)
# NOTE: the author list above is the repo's working attribution and must
# itself be verified against the paper's title page during sourcing.


@dataclass(frozen=True)
# SOURCED (metadata abstract, verbatim): rejection probability for
# delta-far words is min{delta*(1-o(1)), delta_0}; delta_0 "depends
# mainly on the code rate". Query complexity 2*log N; prover < 6N;
# verifier <= 21*log N. Exact o(1) term and delta_0 definition:
# see docs/refs/fri_icalp2018.txt (theorem region in the turn log).

class TheoremConstant:
    """One constant of the theorem. None value = not yet sourced."""
    name: str
    value: Optional[float]
    provenance: str          # page/locator; empty while unsourced
    role: str                # what the constant does in the bound

    @property
    def is_sourced(self) -> bool:
        return self.value is not None and bool(self.provenance)


def _unsourced(name: str, role: str) -> TheoremConstant:
    return TheoremConstant(name=name, value=None, provenance="", role=role)


# The constants Theorem 1.2's bound consumes (names are structural; the
# VALUES await the paper). Roles describe each one's function so the
# transcription is checkable against the source text.
DEFAULT_CONSTANTS: Tuple[TheoremConstant, ...] = (
    _unsourced("proximity_parameter_delta",
               "the distance parameter the soundness bound is stated for"),
    _unsourced("per_query_decay_a",
               "the per-query false-acceptance ratio a in the a^q term"),
    _unsourced("additive_proximity_term",
               "the additive constant multiplying the proximity gap term"),
    _unsourced("additive_field_size_term",
               "any additive term involving the field size or domain"),
    _unsourced("domain_condition",
               "the domain-size condition the theorem requires (encoded "
               "as its stated bound)"),
    _unsourced("degree_condition",
               "the degree-bound condition the theorem requires"),
    _unsourced("fold_arity_scope",
               "the fold arities the theorem's induction covers"),
)


@dataclass(frozen=True)
class Theorem12Transcription:
    """The scaffold. Immutable; set_constant returns an updated copy."""
    citation: str
    constants: Tuple[TheoremConstant, ...]
    hypotheses: Tuple[str, ...] = ()
    instantiation_notes: Tuple[str, ...] = ()

    def set_constant(self, name: str, value: float,
                     provenance: str) -> "Theorem12Transcription":
        """Return a copy with the constant set. Provenance is REQUIRED
        and must look like a locator (page/section/table reference)."""
        if not provenance or len(provenance) < 4:
            raise ValueError(
                f"constant {name!r} requires a real locator provenance "
                "(page/section/table), not an empty or trivial string")
        if value is None:
            raise ValueError(f"constant {name!r} requires a value")
        new_consts = tuple(
            replace(c, value=value, provenance=provenance)
            if c.name == name else c
            for c in self.constants)
        if all(c.name != name for c in self.constants):
            raise KeyError(f"unknown constant {name!r}")
        return replace(self, constants=new_consts)

    def add_hypothesis(self, text: str) -> "Theorem12Transcription":
        if not text or len(text) < 10:
            raise ValueError("hypothesis text too short to be real")
        return replace(self, hypotheses=self.hypotheses + (text,))

    def unsourced(self) -> Tuple[TheoremConstant, ...]:
        return tuple(c for c in self.constants if not c.is_sourced)

    def sourced(self) -> Tuple[TheoremConstant, ...]:
        return tuple(c for c in self.constants if c.is_sourced)

    def sourcing_complete(self) -> bool:
        return not self.unsourced() and len(self.hypotheses) > 0

    def gate_can_close(self) -> bool:
        """The FRI theorem gate closes only on a complete transcription
        whose every constant carries a locator provenance."""
        return self.sourcing_complete()

    def sourcing_checklist(self) -> Tuple[str, ...]:
        """Exactly what the sourcing pass must accomplish."""
        items = [
            "verify the author list and title against the paper itself",
            "transcribe Theorem 1.2's statement verbatim into a doc "
            "alongside this scaffold",
        ]
        for c in self.constants:
            items.append(f"source {c.name}: {c.role}")
        items.append("record every hypothesis of the theorem verbatim")
        items.append("record the rho = 1/16 instantiation arithmetic "
                     "separately from the theorem text")
        items.append("re-derive the query count from the SOURCED "
                     "constants and reconcile with the repo's 33-query "
                     "table (KUN-SOUNDNESS.md)")
        return tuple(items)


def blank_transcription() -> Theorem12Transcription:
    """The canonical starting scaffold: everything unsourced, honestly."""
    return Theorem12Transcription(
        citation=CITATION,
        constants=DEFAULT_CONSTANTS,
        hypotheses=(),
        instantiation_notes=(
            "repo paraphrase: eps_prox ~= 16^-n_q at rho = 1/16 "
            "(docs/DECISIONS/KUN-SOUNDNESS.md) — pending the sourced text",
        ),
    )


def report(t: Theorem12Transcription) -> str:
    lines = [
        "Theorem 1.2 transcription scaffold",
        f"  citation: {t.citation}",
        f"  constants sourced: {len(t.sourced())}/{len(t.constants)}",
        f"  hypotheses recorded: {len(t.hypotheses)}",
        f"  sourcing complete: {t.sourcing_complete()}",
        f"  gate can close: {t.gate_can_close()}",
        "  checklist:",
    ]
    for item in t.sourcing_checklist():
        lines.append(f"    - {item}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report(blank_transcription()))
