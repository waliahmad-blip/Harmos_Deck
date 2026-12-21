"""K6 / I300 — the complete KUN statement definition.

Research prototype. Not connected to the deployed verifier. Establishes
no end-to-end security by itself.

Single authoritative in-repo description of the statement the I300
research track aims to prove:

  * the operator (two-dimensional, per k6_i300_operator23),
  * every input and output wire, each marked supplied / derived / committed,
  * the acceptance predicate: NON-STRICT ||Mv - lambda*v|| <= tau with
    separate lambda and tau per the founder decision recorded in
    docs/DECISIONS/KUN-ARCHITECTURE.md; zero remains the residual target,
  * all six sections as named specs with their binding obligations,
  * the two named gates KUN-I300-STATEMENT-GATE and KUN-I300-FRI-THEOREM-GATE.

Every numeric bound carried here is either SUPPLIED (with provenance) or
MISSING (an explicit open obligation). Nothing is invented. The ledger
discipline of k6_i300_ledger is reused: supplied vs missing, never assumed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Tuple


class WireKind(Enum):
    SUPPLIED = "supplied"
    DERIVED = "derived"
    COMMITTED = "committed"


class BindingStatus(Enum):
    BOUND = "bound"
    PINNED_OPEN = "pinned_open"
    UNBOUND = "unbound"


@dataclass(frozen=True)
class Wire:
    name: str
    kind: WireKind
    section: int
    field_domain: str
    binding_status: BindingStatus
    note: str = ""


@dataclass(frozen=True)
class SectionSpec:
    index: int
    name: str
    purpose: str
    wires: Tuple[Wire, ...]
    obligations: Tuple[str, ...]

    def wire_names(self) -> List[str]:
        return [w.name for w in self.wires]


@dataclass(frozen=True)
class AcceptancePredicate:
    strict: bool = False
    residual_target_zero: bool = True
    formula: str = "||M v - lambda v|| <= tau"
    lambda_provenance: str = (
        "separate eigenvalue estimate lambda, distinct from tau; "
        "founder decision recorded in KUN-ARCHITECTURE.md"
    )
    tau_provenance: str = (
        "separate residual tolerance tau; founder decision recorded in "
        "KUN-ARCHITECTURE.md"
    )

    def accepts(self, residual_norm: float, tau: float) -> bool:
        """Non-strict comparison. The boundary value tau itself ACCEPTS.

        Encodes the founder's non-strict decision; supersedes the retired
        strict-boundary pin recorded in the failure register.
        """
        return residual_norm <= tau


@dataclass(frozen=True)
class StatementGate:
    name: str
    criterion: str
    status: str
    evidence: str = ""


GATE_STATEMENT = "KUN-I300-STATEMENT-GATE"
GATE_FRI_THEOREM = "KUN-I300-FRI-THEOREM-GATE"


def _wire(name, kind, section, domain, status, note=""):
    return Wire(name=name, kind=kind, section=section,
                field_domain=domain, binding_status=status, note=note)


SECTION_1 = SectionSpec(
    index=1,
    name="input trace and power sums",
    purpose=(
        "Bind the supplied input trace and derive the power-sum wires; "
        "the FIRST returned power-sum wire must be bound to the input trace."
    ),
    wires=(
        _wire("s1.input_trace", WireKind.SUPPLIED, 1, "koalabear",
              BindingStatus.BOUND, "bound by the Section 2 / Newton binding fixes"),
        _wire("s1.power_sums[0]", WireKind.DERIVED, 1, "koalabear",
              BindingStatus.BOUND,
              "pow_1_trace binds trace*1 = p1 (constant(0) is the one-wire, "
              "witness[0] == 1) --- tests/test_kun_k5_section_binding.py::"
              "test_section2_first_power_sum_must_be_bound_to_input_trace"),
        _wire("s1.power_sums[1:]", WireKind.DERIVED, 1, "koalabear",
              BindingStatus.BOUND, "non-first power sums bound via Newton identity work"),
    ),
    obligations=(
        "fix the first power-sum wire binding and remove the strict pin in the same commit",
    ),
)

SECTION_2 = SectionSpec(
    index=2,
    name="newton identity evaluation",
    purpose=(
        "Evaluate the bounded base-field Newton identity relation connecting "
        "power sums to coefficients, with supplied sums and coefficients "
        "bound to the assignment."
    ),
    wires=(
        _wire("s2.supplied_power_sums", WireKind.SUPPLIED, 2, "koalabear",
              BindingStatus.BOUND, "Newton input binding fixed in Python and Rust"),
        _wire("s2.supplied_coefficients", WireKind.SUPPLIED, 2, "koalabear",
              BindingStatus.BOUND, "Newton input binding fixed in Python and Rust"),
        _wire("s2.quotient_check", WireKind.DERIVED, 2, "koalabear",
              BindingStatus.BOUND, "bounded quotient identity in k6_i300_r1cs_reduction"),
    ),
    obligations=("extend the bounded-domain relation to the full statement domain",),
)

SECTION_3 = SectionSpec(
    index=3,
    name="section 2 to 3 composition",
    purpose=(
        "Compose the Section 2 Newton evaluation into the operator space via "
        "restricted base-field composition, with operator provenance "
        "recomputation (two-dimensional operator, k6_i300_operator23)."
    ),
    wires=(
        _wire("s3.composed_witness", WireKind.DERIVED, 3, "ext_deg11",
              BindingStatus.BOUND, "restricted composition demonstrated in k6_i300_section23"),
        _wire("s3.operator_M", WireKind.SUPPLIED, 3, "ext_deg11",
              BindingStatus.BOUND, "operator provenance recomputation in k6_i300_operator23"),
        _wire("s3.eigenvalue_lambda", WireKind.SUPPLIED, 3, "ext_deg11",
              BindingStatus.BOUND,
              "characteristic-equation R1CS row in k6_i300_lambda_r1cs "
              "(research scope; deployed-verifier enforcement is K5)"),
    ),
    obligations=(
        "bind lambda to the operator spectrum so the acceptance predicate is meaningful",
    ),
)

SECTION_4 = SectionSpec(
    index=4,
    name="spectral residual check",
    purpose=(
        "Check the spectral residual of the supplied matrix against the "
        "supplied vectors, eigenvalues and threshold; all four input "
        "families bound in Python and Rust."
    ),
    wires=(
        _wire("s4.matrix", WireKind.SUPPLIED, 4, "koalabear",
              BindingStatus.BOUND, "Section 4 input binding fix"),
        _wire("s4.vectors", WireKind.SUPPLIED, 4, "koalabear",
              BindingStatus.BOUND, "Section 4 input binding fix"),
        _wire("s4.eigenvalues", WireKind.SUPPLIED, 4, "koalabear",
              BindingStatus.BOUND, "Section 4 input binding fix"),
        _wire("s4.threshold", WireKind.SUPPLIED, 4, "koalabear",
              BindingStatus.BOUND, "Section 4 input binding fix"),
        _wire("s4.residual_norm", WireKind.DERIVED, 4, "koalabear",
              BindingStatus.BOUND, "residual-composition R1CS row in k6_i300_residual_r1cs (research scope; comparison gadget and provenance bindings open)"),
    ),
    obligations=("confirm the complete verifier (not the local one) enforces the same bindings",),
)

SECTION_5 = SectionSpec(
    index=5,
    name="folding and accumulator",
    purpose=(
        "Fold extension-valued layer polynomials into the accumulator; the "
        "fold result must bind the SUPPLIED accumulator, not merely match its tip."
    ),
    wires=(
        _wire("s5.fold_layers", WireKind.DERIVED, 5, "ext_deg11",
              BindingStatus.BOUND, "full-layer reference verified in k6_i300_r1cs_reduction"),
        _wire("s5.accumulator", WireKind.SUPPLIED, 5, "ext_deg11",
              BindingStatus.BOUND,
              "digest-seeded fold (PIN 2 fix) + external_tip root bind the folded "
              "result to the supplied accumulator --- "
              "tests/test_kun_integration.py::"
              "test_k5_folded_result_must_bind_supplied_accumulator"),
        _wire("s5.accumulator_tip", WireKind.COMMITTED, 5, "ext_deg11",
              BindingStatus.BOUND,
              "verify_folded_accumulator / verify_accumulated enforce the caller-supplied "
              "external_tip root (the statement's committed root, not the accumulator's own "
              "fields) --- tests/test_kun_integration.py::"
              "test_accumulator_tip_binds_external_commitment_root"),
    ),
    obligations=(
        "fix the folded-accumulator binding and remove the strict pin in the same commit",
        "route the accumulator tip through an externally enforced Merkle root",
    ),
)

SECTION_6 = SectionSpec(
    index=6,
    name="fri low-degree test and queries",
    purpose=(
        "Run FRI over a MATCHING field (the standalone FRI field characteristic "
        "mismatch is a recorded obstruction; a unital embedding is impossible) "
        "and enforce the full query count."
    ),
    wires=(
        _wire("s6.fri_root", WireKind.COMMITTED, 6, "koalabear",
              BindingStatus.BOUND,
              "Fiat-Shamir transcript binding: the query seed hashes every root "
              "(DEEP_SEED_PREFIX + statement + roots + final_values + n0 + m + q); "
              "root perturbation changes the seed --- "
              "tests/test_kun_fri_hypothesis_closure.py::test_query_indices_transcript_bound"),
        _wire("s6.query_indices", WireKind.DERIVED, 6, "index",
              BindingStatus.BOUND,
              "verify_deep enforces min_queries and the counted chains; a "
              "33-query proof passes at 33, an 8-query proof is rejected at 9 --- "
              "tests/test_kun_fri_hypothesis_closure.py::"
              "test_query_count_enforced_by_complete_verifier"),
        _wire("s6.merkle_openings", WireKind.DERIVED, 6, "koalabear",
              BindingStatus.BOUND, "extension-layer Merkle openings tested in research"),
    ),
    obligations=(
        "specify the cross-field gadget or a matching-field FRI",
        "verify 33-query enforcement in the complete verifier",
        "select the applicable FRI theorem and derive the query count "
        "(lead: Ben-Sasson et al., ICALP 2018, Theorem 1.2; verify exact hypotheses)",
    ),
)

ALL_SECTIONS: Tuple[SectionSpec, ...] = (
    SECTION_1, SECTION_2, SECTION_3, SECTION_4, SECTION_5, SECTION_6,
)


@dataclass(frozen=True)
class KunStatement:
    name: str = "KUN-I300"
    operator_dimension: int = 2
    acceptance: AcceptancePredicate = field(default_factory=AcceptancePredicate)
    sections: Tuple[SectionSpec, ...] = ALL_SECTIONS
    gates: Tuple[StatementGate, ...] = (
        StatementGate(
            name=GATE_STATEMENT,
            criterion=(
                "every wire above is BOUND with an in-repo enforcing artifact "
                "and every section obligation is closed"
            ),
            status="open",
        ),
        StatementGate(
            name=GATE_FRI_THEOREM,
            criterion=(
                "a named FRI theorem's exact hypotheses are verified against the "
                "protocol parameters and the query count is derived from it "
                "(lead: Ben-Sasson et al., ICALP 2018, Theorem 1.2)"
            ),
            status="open",
        ),
    )

    def wire_count(self) -> int:
        return sum(len(s.wires) for s in self.sections)

    def wires_by_kind(self, kind: WireKind) -> List[Wire]:
        return [w for s in self.sections for w in s.wires if w.kind is kind]

    def open_pins(self) -> List[Wire]:
        return [w for s in self.sections for w in s.wires
                if w.binding_status is BindingStatus.PINNED_OPEN]

    def unbound_wires(self) -> List[Wire]:
        return [w for s in self.sections for w in s.wires
                if w.binding_status is BindingStatus.UNBOUND]

    def open_obligations(self) -> List[Tuple[int, str]]:
        return [(s.index, ob) for s in self.sections for ob in s.obligations]

    def completeness_report(self) -> str:
        lines = [
            f"statement {self.name}: {len(self.sections)} sections, "
            f"{self.wire_count()} wires",
            f"acceptance: {self.acceptance.formula} "
            f"(strict={self.acceptance.strict}, "
            f"zero-target={self.acceptance.residual_target_zero})",
            f"open strict pins: {len(self.open_pins())}",
            f"unbound wires: {len(self.unbound_wires())}",
            f"open obligations: {len(self.open_obligations())}",
        ]
        for idx, ob in self.open_obligations():
            lines.append(f"  [section {idx}] {ob}")
        for g in self.gates:
            lines.append(f"  gate {g.name}: {g.status} — {g.criterion}")
        return "\n".join(lines)


def build_statement() -> KunStatement:
    return KunStatement()


if __name__ == "__main__":
    print(build_statement().completeness_report())
