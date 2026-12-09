import sys
import os
sys.path.insert(0, "src")

from harmos.lib.kun.density_processor import (
    DensityAggregator, 
    DensityHandoff, 
    create_handoff_statement
)

def test_density_handoff_structure():
    """Test δ-density handoff statement structure"""
    handoff = DensityHandoff(
        domain_size=64,
        batch_size=10,
        delta_scope="chain-accepted only",
        theorem_mapping="BCI+20 Thm 1.5 applied",
        curve_degree="T-1",
        l_parameter=63
    )
    
    assert handoff.domain_size == 64
    assert handoff.batch_size == 10
    assert handoff.delta_scope == "chain-accepted only"
    assert handoff.theorem_mapping == "BCI+20 Thm 1.5 applied"
    assert handoff.curve_degree == "T-1"
    assert handoff.l_parameter == 63

def test_density_aggregator_initialization():
    """Test DensityAggregator initializes correctly"""
    aggregator = DensityAggregator(security_threshold=0.1)
    
    assert aggregator.security_threshold == 0.1
    assert aggregator.accepted_densities == []
    assert aggregator.rejected_densities == []

def test_valid_handoff_processing():
    """Test processing of valid δ-density handoff statements"""
    aggregator = DensityAggregator()
    handoff = create_handoff_statement(domain_size=64, batch_size=10)
    
    result = aggregator.process_handoff(handoff)
    
    assert result["status"] == "ACCEPTED"
    assert result["reason"] == "Valid δ-density handoff per Review-7"
    assert len(aggregator.accepted_densities) == 1
    assert len(aggregator.rejected_densities) == 0

def test_invalid_delta_scope_rejection():
    """Test rejection of invalid δ-scope (not chain-accepted only)"""
    aggregator = DensityAggregator()
    invalid_handoff = DensityHandoff(
        domain_size=64,
        batch_size=10,
        delta_scope="all measurements",  # Invalid per Review-7
        theorem_mapping="BCI+20 Thm 1.5 applied",
        curve_degree="T-1",
        l_parameter=63
    )
    
    result = aggregator.process_handoff(invalid_handoff)
    
    assert result["status"] == "REJECTED"
    assert "δ-scope violation" in result["reason"]
    assert len(aggregator.rejected_densities) == 1
    assert len(aggregator.accepted_densities) == 0

def test_invalid_theorem_mapping_rejection():
    """Test rejection of invalid theorem mapping"""
    aggregator = DensityAggregator()
    invalid_handoff = DensityHandoff(
        domain_size=64,
        batch_size=10,
        delta_scope="chain-accepted only",
        theorem_mapping="Invalid Theorem",
        curve_degree="T-1",
        l_parameter=63
    )
    
    result = aggregator.process_handoff(invalid_handoff)
    
    assert result["status"] == "REJECTED"
    assert "Invalid theorem mapping" in result["reason"]
    assert len(aggregator.rejected_densities) == 1
    assert len(aggregator.accepted_densities) == 0

def test_invalid_curve_degree_rejection():
    """Test rejection of invalid curve degree form"""
    aggregator = DensityAggregator()
    invalid_handoff = DensityHandoff(
        domain_size=64,
        batch_size=10,
        delta_scope="chain-accepted only",
        theorem_mapping="BCI+20 Thm 1.5 applied",
        curve_degree="T-2",  # Invalid
        l_parameter=63
    )
    
    result = aggregator.process_handoff(invalid_handoff)
    
    assert result["status"] == "REJECTED"
    assert "Invalid curve degree form" in result["reason"]
    assert len(aggregator.rejected_densities) == 1
    assert len(aggregator.accepted_densities) == 0

def test_l_parameter_mismatch_rejection():
    """Test rejection of l-parameter mismatch"""
    aggregator = DensityAggregator()
    invalid_handoff = DensityHandoff(
        domain_size=64,
        batch_size=10,
        delta_scope="chain-accepted only",
        theorem_mapping="BCI+20 Thm 1.5 applied",
        curve_degree="T-1",
        l_parameter=62  # Should be 63 for domain_size=64
    )
    
    result = aggregator.process_handoff(invalid_handoff)
    
    assert result["status"] == "REJECTED"
    assert "l-parameter mismatch" in result["reason"]
    assert len(aggregator.rejected_densities) == 1
    assert len(aggregator.accepted_densities) == 0

def test_density_aggregation_statistics():
    """Test δ-density aggregation statistics"""
    aggregator = DensityAggregator()
    
    # Process multiple valid handoffs
    for i in range(5):
        handoff = create_handoff_statement(domain_size=64, batch_size=10 + i)
        aggregator.process_handoff(handoff)
    
    # Add one invalid handoff
    invalid_handoff = DensityHandoff(
        domain_size=64,
        batch_size=10,
        delta_scope="all measurements",
        theorem_mapping="BCI+20 Thm 1.5 applied",
        curve_degree="T-1",
        l_parameter=63
    )
    aggregator.process_handoff(invalid_handoff)
    
    stats = aggregator.aggregate_density_measurements()
    
    assert stats["total_accepted"] == 5
    assert stats["total_rejected"] == 1
    assert stats["average_domain_size"] == 64.0
    assert stats["min_security_bound"] == 0.1
    assert stats["max_security_bound"] == 0.1
    assert stats["acceptance_rate"] == 5/6
    assert stats["weighted_density_estimate"] > 0

def test_link5_handoff_generation():
    """Test generation of Link 5 handoff statement"""
    aggregator = DensityAggregator()
    
    # Process some handoffs
    for i in range(3):
        handoff = create_handoff_statement(domain_size=64, batch_size=10)
        aggregator.process_handoff(handoff)
    
    link5_handoff = aggregator.generate_link5_handoff()
    
    assert link5_handoff["link_version"] == "KUN-LINK4"
    assert "density_aggregation" in link5_handoff
    assert link5_handoff["review_compliance"] == "Review-7 δ-scope enforced"
    assert link5_handoff["theorem_reference"] == "BCI+20 Thm 1.5 applied"
    assert link5_handoff["next_link_ready"] is True

def test_create_handoff_statement_factory():
    """Test factory function for creating handoff statements"""
    handoff = create_handoff_statement(domain_size=128, batch_size=20)
    
    assert handoff.domain_size == 128
    assert handoff.batch_size == 20
    assert handoff.delta_scope == "chain-accepted only"
    assert handoff.theorem_mapping == "BCI+20 Thm 1.5 applied"
    assert handoff.curve_degree == "T-1"
    assert handoff.l_parameter == 127

def test_empty_aggregation_handling():
    """Test handling of empty aggregations"""
    aggregator = DensityAggregator()
    stats = aggregator.aggregate_density_measurements()
    
    assert stats["total_accepted"] == 0
    assert stats["total_rejected"] == 0  # No rejections either
    assert stats["average_domain_size"] == 0.0
    assert stats["weighted_density_estimate"] == 0.0
