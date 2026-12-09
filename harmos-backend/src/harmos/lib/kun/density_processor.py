"""
Density processor for commitment batching
Implements density calculation with correct L-parameter validation:
l = T-1 (T = column count), NOT domain-derived.
"""

from typing import NamedTuple

class DensityHandoff(NamedTuple):
    """Density calculation handoff with validated L-parameter"""
    trace_count: int      # Number of batched columns
    l_parameter: int      # Must equal trace_count - 1
    domain_size: int      # Domain size (separate from l_parameter)
    density_target: float
    commitment: bytes

def validate_density_handoff(handoff: DensityHandoff) -> bool:
    """
    Validate that l_parameter follows correct semantics:
    l_parameter == trace_count - 1
    NOT l_parameter == domain_size - 1
    l = T-1 (T = column count), NOT domain-derived
    """
    # Correct validation: l = T-1 (T = column count)
    correct_l = handoff.trace_count - 1
    if handoff.l_parameter != correct_l:
        return False
    
    # Additional bounds checking
    if handoff.trace_count <= 0:
        return False
        
    if handoff.domain_size <= 0:
        return False
        
    if handoff.l_parameter < 0:
        return False
        
    return True

def create_density_handoff(
    trace_count: int,
    domain_size: int,
    density_target: float,
    commitment: bytes
) -> DensityHandoff:
    """
    Create density handoff with correct L-parameter computation
    l_parameter = trace_count - 1 (NOT domain_size - 1)
    l = T-1 (T = column count), NOT domain-derived
    """
    l_parameter = trace_count - 1  # Correct semantics
    handoff = DensityHandoff(
        trace_count=trace_count,
        l_parameter=l_parameter,
        domain_size=domain_size,
        density_target=density_target,
        commitment=commitment
    )
    
    if not validate_density_handoff(handoff):
        raise ValueError(f"Invalid L-parameter semantics: l={l_parameter} for T={trace_count}")
        
    return handoff
