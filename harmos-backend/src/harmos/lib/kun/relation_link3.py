"""
Link 3: Proximity linkage processor
Implements proximity verification for constraint polynomials with
correct L-parameter semantics: l = T-1 (T = column count), NOT domain-derived.
"""

from typing import NamedTuple, List

class ProximityLinkage(NamedTuple):
    """Proximity verification data with correct L-parameter semantics"""
    trace_count: int  # Number of batched columns
    l_parameter: int  # = trace_count - 1 (curve degree)
    domain_size: int  # Separate field for domain size
    constraint_polynomials: List[List[int]]  # Simplified type
    commitment: bytes

def create_proximity_linkage(
    trace_count: int,
    domain_size: int,
    constraint_polynomials: List[List[int]],
    commitment: bytes
) -> ProximityLinkage:
    """
    Create proximity linkage with correct L-parameter computation
    l_parameter = trace_count - 1 (NOT domain_size - 1)
    l = T-1 (T = column count), NOT domain-derived
    """
    l_parameter = trace_count - 1
    return ProximityLinkage(
        trace_count=trace_count,
        l_parameter=l_parameter,
        domain_size=domain_size,
        constraint_polynomials=constraint_polynomials,
        commitment=commitment
    )
