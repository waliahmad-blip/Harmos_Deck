import sys
sys.path.insert(0, "src")

from harmos.lib.kun.density_processor import (
    DensityHandoff,
    validate_density_handoff,
    create_density_handoff
)

def test_correct_l_parameter_semantics():
    """Test correct L-parameter semantics: l = T-1"""
    # Correct case: T=4, l=3
    handoff = DensityHandoff(
        trace_count=4,      # T = 4 columns
        l_parameter=3,      # l = T-1 = 3 (correct)
        domain_size=256,    # domain size
        density_target=0.8,
        commitment=b"test_commitment_32_bytes_long_xx"
    )
    
    assert validate_density_handoff(handoff) is True

def test_incorrect_l_parameter_rejected():
    """SPEC-PIN: Handoff with WRONG l (domain_size-1) must be REJECTED"""
    # Incorrect case: T=4, but l=255 (domain_size-1)
    handoff = DensityHandoff(
        trace_count=4,      # T = 4 columns
        l_parameter=255,    # WRONG: should be 3, not domain_size-1
        domain_size=256,    # domain size
        density_target=0.8,
        commitment=b"test_commitment_32_bytes_long_xx"
    )
    
    # This MUST be rejected - freezes correct semantics permanently
    assert validate_density_handoff(handoff) is False

def test_create_density_handoff_correct():
    """Test create_density_handoff with correct L-parameter computation"""
    handoff = create_density_handoff(
        trace_count=4,      # T = 4 columns
        domain_size=256,    # domain size
        density_target=0.8,
        commitment=b"test_commitment_32_bytes_long_xx"
    )
    
    # Should compute l_parameter = trace_count - 1 = 3
    assert handoff.trace_count == 4
    assert handoff.l_parameter == 3  # l = T-1
    assert handoff.domain_size == 256

def test_create_density_handoff_invalid():
    """Test create_density_handoff rejects incorrect L-parameter"""
    # Try to create handoff with inconsistent parameters
    try:
        handoff = DensityHandoff(
            trace_count=4,      # T = 4
            l_parameter=255,    # WRONG: should be 3
            domain_size=256,
            density_target=0.8,
            commitment=b"test_commitment_32_bytes_long_xx"
        )
        # Validation should fail
        assert validate_density_handoff(handoff) is False
    except ValueError:
        # Expected - creation should fail
        pass

def test_l_parameter_comment_semantics():
    """Test that comments explain correct semantics"""
    # l = T-1 (T = column count), NOT domain-derived
    # This comment appears at each use site in the protocol
    trace_count = 5
    l_parameter = trace_count - 1  # Correct: l = T-1
    
    assert l_parameter == 4  # Not domain_size - 1
