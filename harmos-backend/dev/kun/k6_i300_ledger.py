"""Exact arithmetic for a provisional I300 interactive error ledger.

This is a research aid. Summing supplied bounds does not establish that the
events cover every false-acceptance route or that any bound or theorem applies.
Fiat-Shamir, commitments, recursion and quantum work require separate analysis.
"""

from fractions import Fraction
import json

from harmos.lib.kun.section1_operator import KOALABEAR_P


def assess_interactive_budget(target_bits, events, coverage_reference=None):
    """Sum explicitly supplied upper bounds without asserting their validity."""
    if type(target_bits) is not int or not 0 <= target_bits <= 16384:
        raise ValueError("target_bits must be an integer from 0 through 16384")
    if not isinstance(events, (list, tuple)) or not events:
        raise ValueError("at least one provisional event is required")
    if coverage_reference is not None and not isinstance(coverage_reference, str):
        raise ValueError("coverage_reference must be a string or None")

    names = set()
    missing_bounds = []
    missing_references = []
    total = Fraction(0, 1)

    for event in events:
        if not isinstance(event, dict):
            raise ValueError("each event must be a dictionary")

        name = event.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("each event needs a nonempty name")
        if name in names:
            raise ValueError("event names must be unique")
        names.add(name)

        numerator = event.get("numerator")
        denominator = event.get("denominator")
        reference = event.get("reference")

        if reference is not None and not isinstance(reference, str):
            raise ValueError("event reference must be a string or None")
        if not reference or not reference.strip():
            missing_references.append(name)

        if numerator is None and denominator is None:
            missing_bounds.append(name)
            continue

        if type(numerator) is not int or type(denominator) is not int:
            raise ValueError("bounds must use integer numerator and denominator")
        if denominator <= 0 or numerator < 0 or numerator > denominator:
            raise ValueError("event bound must be between zero and one")

        total += Fraction(numerator, denominator)

    complete_bound = not missing_bounds
    target = Fraction(1, 1 << target_bits)
    target_met = total <= target if complete_bound else None
    coverage_supplied = bool(
        isinstance(coverage_reference, str) and coverage_reference.strip()
    )

    return {
        "target_bits": target_bits,
        "event_count": len(events),
        "known_partial_bound": {
            "numerator": total.numerator,
            "denominator": total.denominator,
        },
        "complete_union_bound": (
            {"numerator": total.numerator, "denominator": total.denominator}
            if complete_bound else None
        ),
        "numerical_target_met": target_met,
        "missing_bounds": missing_bounds,
        "missing_references": missing_references,
        "coverage_reference_supplied": coverage_supplied,
        "metadata_ready_for_review": (
            complete_bound and not missing_references and coverage_supplied
        ),
        "cryptographic_proof_established": False,
        "caveat": (
            "References and arithmetic are not theorem verification. "
            "Event coverage, protocol assumptions and reductions remain "
            "separate proof obligations."
        ),
    }


def provisional_protocol_ledger():
    """Return open categories, not a proved decomposition of bad events."""
    events = [
        {
            "name": "algebraic_reduction",
            "numerator": None,
            "denominator": None,
            "reference": None,
        },
        {
            "name": "fri_proximity",
            "numerator": None,
            "denominator": None,
            "reference": None,
        },
        {
            "name": "other_interactive_events",
            "numerator": None,
            "denominator": None,
            "reference": None,
        },
    ]
    return assess_interactive_budget(300, events)


def illustrative_ledger():
    """The advisor's eight-event planning assumptions, not actual protocol data."""
    events = [
        {
            "name": f"illustrative_event_{index}",
            "numerator": 1 << 16,
            "denominator": KOALABEAR_P**11,
            "reference": "illustrative assumption, not an established theorem",
        }
        for index in range(8)
    ]
    return assess_interactive_budget(
        300,
        events,
        coverage_reference="assumed only for this arithmetic example",
    )


def bounded_section2_reduction_ledger():
    """Report one conditional research term with remaining events missing."""
    from pathlib import Path
    from runpy import run_path

    reduction = run_path(str(Path(__file__).with_name("k6_i300_r1cs_reduction.py")))
    statement = reduction["_POWER"]["PowerSumStatement"](
        ((1, 2), (3, 4)),
        ((0, 0), (0, 0)),
        (5, 29),
    )
    bound = reduction["conditional_row_error_bound"](statement)
    events = [
        {
            "name": "section2_quotient_identity",
            "numerator": bound.numerator,
            "denominator": bound.denominator,
            "reference": (
                "conditional nonzero-polynomial root bound; field, fresh "
                "sampling, and protocol coverage remain review obligations"
            ),
        },
        {
            "name": "fri_proximity",
            "numerator": None,
            "denominator": None,
            "reference": None,
        },
        {
            "name": "other_interactive_events",
            "numerator": None,
            "denominator": None,
            "reference": None,
        },
    ]
    return assess_interactive_budget(300, events)


def research_report():
    return {
        "status": "provisional research arithmetic; not a security proof",
        "actual_protocol_categories": provisional_protocol_ledger(),
        "illustrative_eight_event_example": illustrative_ledger(),
    }


if __name__ == "__main__":
    print(json.dumps(research_report(), indent=2, sort_keys=True))
