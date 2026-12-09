import sys
import os
sys.path.insert(0, "src")

from harmos.lib.kun.relation_link3 import ProximityLinkage, compute_rho_combined_batch_challenge


def test_rho_combined_batch_challenge_derivation():
    """Test production batch challenge derivation"""
    root0 = b"test_root_value_32_bytes_long_xxx"
    challenge = compute_rho_combined_batch_challenge(root0)
    
    assert isinstance(challenge, bytes)
    assert len(challenge) == 32  # SHA256 digest length
    assert challenge == compute_rho_combined_batch_challenge(root0)  # Deterministic


def test_proximity_linkage_initialization():
    """Test ProximityLinkage initializes with domain size"""
    linkage = ProximityLinkage(domain_size=64)
    
    assert linkage.domain_size == 64
    assert linkage.delta_measurements == {}


def test_rho_combined_computation_production():
    """Test rho-combined word computation per BCI+20 Thm 1.5"""
    linkage = ProximityLinkage(domain_size=64)
    root0 = b"test_root_value_32_bytes_long_xxx"
    
    result = linkage.compute_rho_combined(root0)
    
    assert "rho_batch_challenge" in result
    assert "l_factor" in result
    assert "theorem_reference" in result
    assert "curve_form" in result
    assert "domain_size" in result
    
    assert result["theorem_reference"] == "BCI+20 Thm 1.5"
    assert result["curve_form"] == "degree-(T-1)"
    assert result["l_factor"] == 63  # T-1 = 64-1
    assert result["domain_size"] == 64


def test_delta_distance_measurement():
    """Test δ-distance measurement on domain points"""
    linkage = ProximityLinkage(domain_size=64)
    
    # Construct fixtures with explicit, verified lengths
    domain_points = list(range(32))
    accepted_values = [(i * 7 + 13) % 256 for i in range(32)]
    codeword_values = accepted_values[:]  # Start with identical values
    codeword_values[16:] = [(b + 1) % 256 for b in codeword_values[16:]]  # Make second half different
    
    # Verify our test premise
    assert len(accepted_values) == len(codeword_values)
    assert len(accepted_values) == len(domain_points)
    
    # Test with identical values (δ = 0)
    identical_codeword = accepted_values[:]
    delta_zero = linkage.measure_delta_distance(accepted_values, identical_codeword, domain_points)
    assert delta_zero == 0.0
    
    # Test with different values
    delta_nonzero = linkage.measure_delta_distance(accepted_values, codeword_values, domain_points)
    assert 0.0 <= delta_nonzero <= 1.0
    assert delta_nonzero > 0.0  # Should be greater than zero since we modified half
    
    # Verify measurement was recorded
    assert "last_measurement" in linkage.delta_measurements


def test_proximity_condition_verification():
    """Test δ-closeness verification per Review-7"""
    linkage = ProximityLinkage(domain_size=64)
    
    # Test close words (should pass)
    close_delta = 0.05  # Within threshold
    result = linkage.verify_proximity_condition(close_delta)
    assert result is True
    
    # Test distant words (should fail)
    distant_delta = 0.15  # Beyond threshold
    result2 = linkage.verify_proximity_condition(distant_delta)
    assert result2 is False


def test_density_handoff_generation():
    """Test density handoff statement generation"""
    linkage = ProximityLinkage(domain_size=64)
    handoff = linkage.generate_density_handoff(batch_size=10)
    
    assert "domain_size" in handoff
    assert "batch_size" in handoff
    assert "delta_scope" in handoff
    assert "theorem_mapping" in handoff
    assert "curve_degree" in handoff
    assert "l_parameter" in handoff
    
    assert handoff["theorem_mapping"] == "BCI+20 Thm 1.5 applied"
    assert handoff["delta_scope"] == "chain-accepted only"
    assert handoff["curve_degree"] == "T-1"
    assert handoff["l_parameter"] == 63


def test_adversarial_property_based_testing():
    """Property-based test ensuring robustness"""
    import random
    
    for domain_size in [32, 64, 128, 256]:
        linkage = ProximityLinkage(domain_size=domain_size)
        
        # Test challenge derivation consistency
        root = os.urandom(32)
        challenge1 = compute_rho_combined_batch_challenge(root)
        challenge2 = compute_rho_combined_batch_challenge(root)
        assert challenge1 == challenge2
        
        # Test l_factor calculation
        result = linkage.compute_rho_combined(root)
        assert result["l_factor"] == domain_size - 1
        assert result["domain_size"] == domain_size
        
        # Test delta measurements are bounded with equal length inputs
        domain_points = list(range(32))
        values1 = [random.randint(0, 255) for _ in range(32)]
        values2 = [random.randint(0, 255) for _ in range(32)]
        delta = linkage.measure_delta_distance(values1, values2, domain_points)
        assert 0.0 <= delta <= 1.0
