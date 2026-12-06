"""Exact integer screens for the experimental interactive profile.

These calculations are not a FRI theorem, commitment review, deployed
verifier, Fiat-Shamir reduction, or quantum security claim.
"""

import json

from harmos.lib.kun.section1_operator import KOALABEAR_P


def allocation_bits(target_bits: int, events: int) -> int:
    if target_bits < 0 or events < 1:
        raise ValueError("target_bits must be nonnegative and events positive")
    return target_bits + (events - 1).bit_length()


def minimum_extension_degree(
    field_size: int,
    degree_bound: int,
    target_bits: int,
    events: int,
) -> int:
    """Solve degree_bound / field_size**k <= the allocated error."""
    if field_size < 2 or degree_bound < 1:
        raise ValueError("invalid field size or degree bound")

    threshold = degree_bound << allocation_bits(target_bits, events)
    power = field_size
    degree = 1

    while power < threshold:
        power *= field_size
        degree += 1

    return degree


def minimum_query_count(
    numerator: int,
    denominator: int,
    target_bits: int,
    events: int,
    max_queries: int = 10000,
) -> int:
    """Solve a supplied rational a**q bound; applicability is separate."""
    if not (0 < numerator < denominator):
        raise ValueError("require 0 < numerator < denominator")
    if max_queries < 1:
        raise ValueError("max_queries must be positive")

    bits = allocation_bits(target_bits, events)

    def sufficient(queries: int) -> bool:
        return (
            pow(numerator, queries) << bits
        ) <= pow(denominator, queries)

    if sufficient(0):
        return 0

    high = 1
    while high < max_queries and not sufficient(high):
        high = min(high * 2, max_queries)

    if not sufficient(high):
        raise ValueError("required queries exceed max_queries")

    low = 0
    while low + 1 < high:
        middle = (low + high) // 2
        if sufficient(middle):
            high = middle
        else:
            low = middle

    return high


def minimum_field_elements(field_size: int, support_bits: int) -> int:
    """Screen tuple support, not hash capacity or collision security."""
    if field_size < 2 or support_bits < 0:
        raise ValueError("invalid field size or support width")

    count = 0
    power = 1
    threshold = 1 << support_bits

    while power < threshold:
        power *= field_size
        count += 1

    return count


def planning_report() -> dict:
    targets = (150, 200, 300, 384, 512)
    degree_bound = 1 << 16
    events = 8

    return {
        "status": "illustrative arithmetic only; not a security proof",
        "field_size": KOALABEAR_P,
        "degree_bound": degree_bound,
        "event_count": events,
        "minimum_extension_degrees": {
            str(target): minimum_extension_degree(
                KOALABEAR_P, degree_bound, target, events
            )
            for target in targets
        },
        "illustrative_queries_if_bound_is_one_sixteenth": (
            minimum_query_count(1, 16, 300, events)
        ),
        "field_elements_for_900_bits_of_tuple_support": (
            minimum_field_elements(KOALABEAR_P, 900)
        ),
        "field_elements_for_1024_bits_of_tuple_support": (
            minimum_field_elements(KOALABEAR_P, 1024)
        ),
        "caveat": (
            "No FRI theorem, commitment security, Fiat-Shamir reduction, "
            "recursive verifier, or quantum work claim is established."
        ),
    }


if __name__ == "__main__":
    print(json.dumps(planning_report(), indent=2, sort_keys=True))
