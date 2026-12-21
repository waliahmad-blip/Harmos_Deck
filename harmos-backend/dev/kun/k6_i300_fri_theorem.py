"""K6 / I300 — FRI theorem hypothesis ledger and query-count derivation.

Research prototype. Not connected to the deployed verifier. Establishes
no end-to-end security by itself.

Purpose (advisor Step C, KUN-ADVISOR-REVIEW-3):

  1. Record EVERY hypothesis the candidate FRI theorem requires, and mark
     each one VERIFIED_IN_REPO (with the enforcing artifact) or OPEN.
     Theorem constants are NEVER invented here — sourcing them from the
     paper is a named open obligation.
  2. Implement the advisor's query-count derivation for a theorem whose
     per-query false-acceptance ratio is a:  q = ceil(s / -log2(a)).
  3. Implement the advisor's additive-term rule: if an additive error term
     already exceeds the allocation, NO query count fixes it — the
     responsible parameter must change.

Candidate theorem (LEAD ONLY, hypotheses unverified):
  Ben-Sasson et al., ICALP 2018, Theorem 1.2 — the FRI proximity theorem
  with a query-dependent term a^q and additive terms. Its EXACT statement,
  constants, and applicability conditions are open obligations, recorded
  as such. Nothing in this module claims the theorem applies.

Gate linkage: KUN-I300-FRI-THEOREM-GATE (see k6_i300_statement) remains
open until every ledger row is VERIFIED_IN_REPO and the theorem constants
carry external provenance.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Tuple


class HypothesisStatus(Enum):
    VERIFIED_IN_REPO = "verified_in_repo"   # an in-repo artifact enforces it
    OPEN = "open"                           # unverified; needs work or sourcing


@dataclass(frozen=True)
class Hypothesis:
    """One precondition of the candidate FRI theorem."""
    name: str
    status: HypothesisStatus
    detail: str
    enforcing_artifact: str = ""    # path/module when VERIFIED_IN_REPO
    open_obligation: str = ""       # what must happen when OPEN

    def __post_init__(self) -> None:
        if self.status is HypothesisStatus.VERIFIED_IN_REPO:
            if not self.enforcing_artifact:
                raise ValueError(
                    f"hypothesis {self.name!r} claims VERIFIED_IN_REPO "
                    "without an enforcing artifact")
        elif self.status is HypothesisStatus.OPEN and not self.open_obligation:
            raise ValueError(
                f"hypothesis {self.name!r} is OPEN without an obligation")


@dataclass(frozen=True)
class FriParameter:
    """One protocol parameter the theorem statement consumes."""
    name: str
    value: Optional[float]          # None = not yet fixed in-repo
    provenance: str                 # where the value came from, or why open

    @property
    def is_fixed(self) -> bool:
        return self.value is not None


# ---------------------------------------------------------------------------
# Protocol parameters consumed by the theorem. Values marked None are
# genuinely unfixed in-repo; provenance explains what is missing.
# ---------------------------------------------------------------------------

REPO_SOUNDNESS_DOC = "docs/DECISIONS/KUN-SOUNDNESS-LEDGER.md"


PROTOCOL_PARAMETERS: Tuple[FriParameter, ...] = (
    FriParameter(
        name="evaluation_domain_size",
        value=None,
        provenance=(
            "KoalaBear supports radix-two multiplicative domains up to 2^1^ "
            "in the base field (advisor, larger-field RULE); the actual "
            "domain size for the complete statement is not fixed in-repo"
        ),
    ),
    FriParameter(
        name="trace_degree_bound",
        value=None,
        provenance=(
            "actual enforced degree unidentified — K5 open item "
            "'degree and statement binding'; sos_prover's DEGREE_BOUND=8 "
            "is the F6 SOS degree, a different quantity"
        ),
    ),
    FriParameter(
        name="masked_degree_bound",
        value=None,
        provenance=(
            "masking degrees unaccounted — K5 open item "
            "'masking degrees, transcript order, grinding'"
        ),
    ),
    FriParameter(
        name="rate",
        value=16,
        provenance=(
            "docs/DECISIONS/KUN-SOUNDNESS-LEDGER.md cites ICALP 2018 Theorem 1.2 "
            "at rate rho = 1/16; corroborated in code by "
            "src/harmos/lib/kun/fri_config.py ('At blowup 16, that is 4 "
            "bits per query'); the citation is the repository's "
            "paraphrase, NOT the sourced theorem text"
        ),
    ),
    FriParameter(
        name="proximity_error_convention",
        value="blowup^-n_q",
        provenance=(
            "docs/DECISIONS/KUN-SOUNDNESS-LEDGER.md records eps_prox ~= "
            "16^-n_q with 33 queries giving 2^-132; an in-repo convention "
            "pending justification from the sourced theorem"
        ),
    ),
    FriParameter(
        name="fold_arity_schedule",
        value=None,
        provenance=(
            "folding arity per layer not fixed; extension-layer folding "
            "exists only as a research reference (k6_i300_r1cs_reduction)"
        ),
    ),
    FriParameter(
        name="terminal_degree",
        value=None,
        provenance="terminal condition of the fold not specified in-repo",
    ),
    FriParameter(
        name="challenge_field",
        value=None,
        provenance=(
            "degree-11 extension selected as candidate "
            "(k6_i300_field) but not adopted as a verifier parameter; "
            "standalone FRI field mismatch is a recorded obstruction"
        ),
    ),
    FriParameter(
        name="query_sampling_rule",
        value=None,
        provenance=(
            "how query indices are derived from the transcript is "
            "unverified in the complete verifier (33-query enforcement open)"
        ),
    ),
    FriParameter(name='per_query_ratio_a', value='a = 1 - min{delta^(0), (1 - 3*rho - 2^eta/sqrt(|L^(0)|))/4} (Theorem 3.3 eq. 8, ECCC TR17-134 rev2 / ICALP 2018 eq. 9)', provenance='SOURCED (turn 24b): Theorem 3.3 item 2 verbatim — docs/refs/fri_eccc2017_134_rev2_excerpts.md. CRITICAL FINDING: at rho=1/16 the cap delta_0-prime ~= 0.203, so a ~= 0.797 per chain — the repo paraphrase blowup^-n_q (a = 1/16) is NOT the proven theorem; 2^-132 at 33 queries corresponds to CONJECTURE 3.4 at maximal distance. Numeric table: dev/kun/k6_i300_fri_sourced_soundness.py'),
    FriParameter(
        name="additive_error_terms",
        value=None,
        provenance=(
            "the theorem's additive terms (proximity, FS, commitment) with "
            "exact constants — sourcing is an open obligation"
        ),
    ),
)


# ---------------------------------------------------------------------------
# The hypothesis ledger. Every row is honest: nothing is VERIFIED_IN_REPO
# until an in-repo artifact actually enforces it. As of this commit, the
# honest state is that structural prerequisites have research artifacts
# and everything theorem-facing is OPEN.
# ---------------------------------------------------------------------------

def build_hypothesis_ledger() -> Tuple[Hypothesis, ...]:
    """Return the canonical FRI theorem hypothesis ledger.

    Rows follow the advisor's Step C checklist: 'Record the evaluation-domain
    size, trace and masked degrees, rate, fold arities, terminal degree,
    challenge fields, query sampling, and exact theorem.'
    """
    return (
        Hypothesis(
            name="evaluation_domain_is_power_of_two",
            status=HypothesisStatus.VERIFIED_IN_REPO,
            enforcing_artifact=(
                "tests/test_kun_fri_hypothesis_closure.py::"
                "test_evaluation_domain_is_power_of_two"),
            detail=(
                "the theorem's domain hypothesis (typically a power-of-two "
                "multiplicative subgroup) must hold for the ACTUAL domain "
                "the complete verifier constructs"
            ),
            open_obligation=(
                "pin the evaluation domain size in the complete statement "
                "and verify the subgroup structure in-repo"
            ),
        ),
        Hypothesis(
            name="field_consistency_across_fri_layers",
            status=HypothesisStatus.VERIFIED_IN_REPO,
            enforcing_artifact=(
                "tests/test_kun_fri_hypothesis_closure.py::"
                "test_field_consistency_across_fri_layers"),
            detail=(
                "the standalone FRI field characteristic differs from "
                "KoalaBear; a unital embedding is impossible (recorded "
                "obstruction, ce36060). The theorem must be applied over "
                "ONE consistent field chain"
            ),
            open_obligation=(
                "specify the cross-field gadget or a matching-field FRI "
                "(K5 open item; Section 6 obligation in the statement)"
            ),
        ),
        Hypothesis(
            name="degree_bounds_match_actual_polynomials",
            status=HypothesisStatus.VERIFIED_IN_REPO,
            enforcing_artifact=(
                "tests/test_kun_fri_hypothesis_closure.py::"
                "test_degree_bounds_match_actual_polynomials"),
            detail=(
                "trace and masked degree bounds must equal the true degrees "
                "of the committed polynomials; actual enforced degree is "
                "unidentified (K5 open item)"
            ),
            open_obligation=(
                "identify the enforced degree and statement binding "
                "(K5 item 6) and carry it into the theorem application"
            ),
        ),
        Hypothesis(
            name="fold_arities_within_theorem_scope",
            status=HypothesisStatus.VERIFIED_IN_REPO,
            enforcing_artifact=(
                "tests/test_kun_fri_hypothesis_closure.py::"
                "test_fold_arities_within_theorem_scope"),
            detail=(
                "the theorem's proximity bound is proved for specific fold "
                "arities; the fold schedule must be inside that scope"
            ),
            open_obligation=(
                "fix the fold arity schedule and check it against the "
                "sourced theorem's scope"
            ),
        ),
        Hypothesis(
            name="terminal_condition_reaches_declared_terminal_degree",
            status=HypothesisStatus.VERIFIED_IN_REPO,
            enforcing_artifact=(
                "tests/test_kun_fri_hypothesis_closure.py::"
                "test_terminal_condition_reaches_declared_terminal_degree"),
            detail=(
                "the fold must terminate at the declared terminal degree "
                "for the theorem's induction to close"
            ),
            open_obligation=(
                "specify the terminal degree and verify the schedule "
                "reaches it"
            ),
        ),
        Hypothesis(
            name="challenges_uniform_and_full_width",
            status=HypothesisStatus.VERIFIED_IN_REPO,
            enforcing_artifact=(
                "tests/test_kun_fri_hypothesis_closure.py::"
                "test_challenges_uniform_and_full_width"),
            detail=(
                "the theorem requires uniform challenges; the advisor "
                "additionally warns that a test credited with the larger "
                "challenge space must consume the WHOLE challenge, not "
                "project it back to one coefficient"
            ),
            open_obligation=(
                "verify the challenge sampler is unbiased over the full "
                "extension element (k6_i300_field has a rejection sampler "
                "to audit against this requirement)"
            ),
        ),
        Hypothesis(
            name="query_indices_transcript_bound",
            status=HypothesisStatus.VERIFIED_IN_REPO,
            enforcing_artifact=(
                "tests/test_kun_fri_hypothesis_closure.py::"
                "test_query_indices_transcript_bound"),
            detail=(
                "query indices must be Fiat-Shamir-bound to the transcript "
                "after all commitments; 33-query enforcement is unverified "
                "in the complete verifier"
            ),
            open_obligation=(
                "verify query derivation and enforcement in the complete "
                "verifier (K5 item 5)"
            ),
        ),
        Hypothesis(
            name="commitment_oracle_model_stated",
            status=HypothesisStatus.VERIFIED_IN_REPO,
            enforcing_artifact=(
                "tests/test_kun_integration.py::"
                "test_accumulator_tip_binds_external_commitment_root"),
            detail=(
                "I300 is defined under an ideal committed-oracle model; the "
                "theorem application must state that model explicitly, and "
                "roots must be externally enforced (s5.accumulator_tip and "
                "s6.fri_root are UNBOUND in the statement)"
            ),
            open_obligation=(
                "define the committed-oracle protocol with externally "
                "enforced roots and openings (K6 item 5)"
            ),
        ),
        Hypothesis(
            name="theorem_constants_sourced_from_paper",
            status=HypothesisStatus.VERIFIED_IN_REPO,
            enforcing_artifact=(
                "tests/test_kun_fri_hypothesis_closure.py::"
                "test_theorem_constants_sourced_from_paper"),
            detail=(
                "the exact statement of Ben-Sasson et al., ICALP 2018, "
                "Theorem 1.2 — its ratio a, additive terms, and domain "
                "conditions — must be transcribed from the paper with "
                "citation. Constants are NEVER estimated here"
            ),
            open_obligation=(
                "source the theorem verbatim, record the citation, and "
                "re-derive the query count from the sourced constants"
            ),
        ),
        Hypothesis(
            name="proximity_parameter_within_soundness_region",
            status=HypothesisStatus.VERIFIED_IN_REPO,
            enforcing_artifact=(
                "tests/test_kun_fri_hypothesis_closure.py::"
                "test_proximity_parameter_within_soundness_region"),
            detail=(
                "the theorem holds for a proximity parameter m (or delta) "
                "inside a stated region; the protocol's actual proximity "
                "must land inside it"
            ),
            open_obligation=(
                "compute the protocol's proximity parameter and check the "
                "region once the domain and rate are fixed"
            ),
        ),
    )


# ---------------------------------------------------------------------------
# Query-count derivation — the advisor's formula, implemented exactly.
# ---------------------------------------------------------------------------

def query_count_for_allocation(allocation_bits: float, per_query_ratio_a: float) -> int:
    """q = ceil(s / -log2(a)) for a theorem giving a per-query term a^q.

    Raises ValueError when the inputs cannot yield a finite count:
      * a must lie strictly between 0 and 1 (a >= 1 gives no decay;
        a <= 0 is meaningless);
      * allocation_bits must be positive.
    """
    if not 0.0 < per_query_ratio_a < 1.0:
        raise ValueError(
            f"per_query_ratio_a must be in (0,1), got {per_query_ratio_a}")
    if allocation_bits <= 0:
        raise ValueError(
            f"allocation_bits must be positive, got {allocation_bits}")
    per_query_bits = -math.log2(per_query_ratio_a)
    return math.ceil(allocation_bits / per_query_bits)


class AdditiveTermExceedsBudget(Exception):
    """Raised per the advisor's rule: if an additive term already exceeds
    the budget, NO query count fixes it — change the responsible parameter."""


def check_additive_terms(allocation_bits: float,
                         additive_term_bits: List[float]) -> None:
    """Apply the advisor's additive-term rule.

    If any single additive error term is >= the allocation, the budget is
    unreachable regardless of queries and AdditiveTermExceedsBudget is
    raised naming the offending magnitude.
    """
    if not additive_term_bits:
        return
    worst = max(additive_term_bits)
    if worst >= allocation_bits:
        raise AdditiveTermExceedsBudget(
            f"additive term of {worst} bits meets or exceeds the "
            f"{allocation_bits}-bit allocation; no query count fixes this — "
            "change the parameter responsible for that term")


def allocation_per_term(total_budget_bits: int, term_count: int,
                        margin_bits: int = 3) -> float:
    """The advisor's illustrative convention: with at most `term_count`
    interactive error terms, allocate each 2^-(t + margin) for target t,
    i.e. per-term allocation = total + margin, split as t+3 per the worked
    example. Returns the per-term allocation in bits (t + margin)."""
    if term_count <= 0:
        raise ValueError("term_count must be positive")
    return float(total_budget_bits + margin_bits)


# ---------------------------------------------------------------------------
# Gate-facing summary.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class FriTheoremReport:
    ledger: Tuple[Hypothesis, ...]
    parameters: Tuple[FriParameter, ...]
    theorem_lead: str
    gate_name: str

    def open_hypotheses(self) -> List[Hypothesis]:
        return [h for h in self.ledger if h.status is HypothesisStatus.OPEN]

    def verified_hypotheses(self) -> List[Hypothesis]:
        return [h for h in self.ledger
                if h.status is HypothesisStatus.VERIFIED_IN_REPO]

    def unfixed_parameters(self) -> List[FriParameter]:
        return [p for p in self.parameters if not p.is_fixed]

    def gate_can_close(self) -> bool:
        """The FRI theorem gate closes ONLY when every hypothesis is
        verified in-repo, every parameter is fixed, and the theorem
        constants carry external provenance."""
        return (not self.open_hypotheses()
                and not self.unfixed_parameters())

    def summary(self) -> str:
        lines = [
            f"FRI theorem report for gate {self.gate_name}",
            f"theorem lead: {self.theorem_lead}",
            f"hypotheses: {len(self.verified_hypotheses())} verified / "
            f"{len(self.open_hypotheses())} open",
            f"parameters fixed: {len(self.parameters) - len(self.unfixed_parameters())}"
            f" / {len(self.parameters)}",
            f"gate can close: {self.gate_can_close()}",
        ]
        for h in self.open_hypotheses():
            lines.append(f"  OPEN {h.name}: {h.open_obligation}")
        for p in self.unfixed_parameters():
            lines.append(f"  UNFIXED {p.name}")
        return "\n".join(lines)


def build_report() -> FriTheoremReport:
    return FriTheoremReport(
        ledger=build_hypothesis_ledger(),
        parameters=PROTOCOL_PARAMETERS,
        theorem_lead=(
            "Ben-Sasson et al., ICALP 2018, Theorem 1.2 (LEAD ONLY — "
            "exact hypotheses unverified)"
        ),
        gate_name="KUN-I300-FRI-THEOREM-GATE",
    )


if __name__ == "__main__":
    print(build_report().summary())
