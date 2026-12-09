import sys
sys.path.insert(0, "src")

from harmos.lib.kun.relation_link3 import (
    ProximityLinkage, 
    create_proximity_linkage
)

def test_proximity_linkage_creation():
    """Test creation with correct L-parameter semantics"""
    trace_count = 4  # T = 4 columns
    domain_size = 256
    l_parameter = 3  # l = T-1 = 3 (NOT 255)
    
    # Create mock constraint polynomials
    constraint_polynomials = [
        [1, 2],
        [3, 4]
    ]
    commitment = b"test_commitment_32_bytes_long_xx"
    
    linkage = create_proximity_linkage(
        trace_count=trace_count,
        domain_size=domain_size,
        constraint_polynomials=constraint_polynomials,
        commitment=commitment
    )
    
    assert linkage.trace_count == trace_count
    assert linkage.l_parameter == l_parameter  # l = T-1
    assert linkage.domain_size == domain_size
    assert linkage.constraint_polynomials == constraint_polynomials
    assert linkage.commitment == commitment

def test_proximity_linkage_named_tuple():
    """Test ProximityLinkage as named tuple with correct fields"""
    trace_count = 3
    l_parameter = 2  # l = T-1
    domain_size = 128
    constraint_polynomials = [[1]]
    commitment = b"commitment_data_32_bytes_long_xx"
    
    linkage = ProximityLinkage(
        trace_count=trace_count,
        l_parameter=l_parameter,
        domain_size=domain_size,
        constraint_polynomials=constraint_polynomials,
        commitment=commitment
    )
    
    assert isinstance(linkage, ProximityLinkage)
    assert linkage.trace_count == trace_count
    assert linkage.l_parameter == l_parameter
    assert linkage.domain_size == domain_size
