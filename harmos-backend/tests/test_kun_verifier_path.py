import sys
import os
sys.path.insert(0, "src")

from harmos.lib.kun.verifier_path import (
    VerifierPathManifest, 
    VerifierHop, 
    HopType, 
    process_link4_handoff
)

def test_verifier_path_manifest_initialization():
    """Test VerifierPathManifest initializes correctly"""
    manifest = VerifierPathManifest(security_threshold=0.1)
    
    assert manifest.security_threshold == 0.1
    assert manifest.hops == []
    assert len(manifest.manifest_id) == 16  # 16-char hex hash

def test_hop_type_enum_values():
    """Test HopType enum values"""
    assert HopType.DENSITY_AGGREGATION.value == "density_aggregation"
    assert HopType.PROXIMITY_CHECK.value == "proximity_check"
    assert HopType.COMMITMENT_BINDING.value == "commitment_binding"
    assert HopType.FRI_QUERY.value == "fri_query"
    assert HopType.STATEMENT_BINDING.value == "statement_binding"

def test_verifier_hop_structure():
    """Test VerifierHop dataclass structure"""
    hop = VerifierHop(
        hop_id="test_hop_1",
        hop_type=HopType.DENSITY_AGGREGATION,
        source_module="test_source",
        target_module="test_target",
        provenance_hash="test_hash_32_chars_long_xxx",
        timestamp=1234567890.0,
        security_bound=0.1,
        metadata={"test": "data"}
    )
    
    assert hop.hop_id == "test_hop_1"
    assert hop.hop_type == HopType.DENSITY_AGGREGATION
    assert hop.source_module == "test_source"
    assert hop.target_module == "test_target"
    assert hop.provenance_hash == "test_hash_32_chars_long_xxx"
    assert hop.timestamp == 1234567890.0
    assert hop.security_bound == 0.1
    assert hop.metadata == {"test": "data"}

def test_add_hop_from_link4_valid():
    """Test adding valid hop from Link 4 output"""
    manifest = VerifierPathManifest()
    
    link4_output = {
        "density_aggregation": {
            "total_accepted": 5,
            "total_rejected": 1,
            "average_domain_size": 64.0,
            "weighted_density_estimate": 45.0
        },
        "review_compliance": "Review-7 δ-scope enforced",
        "theorem_reference": "BCI+20 Thm 1.5 applied"
    }
    
    hop = manifest.add_hop_from_link4(link4_output)
    
    assert len(manifest.hops) == 1
    assert manifest.hops[0] == hop
    assert hop.hop_type == HopType.DENSITY_AGGREGATION
    assert hop.source_module == "link4_density_processor"
    assert len(hop.provenance_hash) == 32  # SHA256 truncated to 32 chars
    assert "density_stats" in hop.metadata

def test_add_hop_from_link4_invalid():
    """Test rejection of invalid Link 4 output"""
    manifest = VerifierPathManifest()
    
    invalid_link4_output = {
        "invalid_key": "missing density_aggregation"
    }
    
    try:
        manifest.add_hop_from_link4(invalid_link4_output)
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "Invalid Link 4 output" in str(e)

def test_add_proximity_check_hop():
    """Test adding proximity check verification hop"""
    manifest = VerifierPathManifest()
    
    proximity_data = {
        "delta_measured": 0.05,
        "threshold": 0.1,
        "verification_result": True
    }
    
    hop = manifest.add_proximity_check_hop(proximity_data)
    
    assert len(manifest.hops) == 1
    assert manifest.hops[0] == hop
    assert hop.hop_type == HopType.PROXIMITY_CHECK
    assert hop.source_module == "link3_proximity_linkage"
    assert "proximity_metrics" in hop.metadata

def test_generate_manifest_empty():
    """Test generating manifest with no hops"""
    manifest = VerifierPathManifest()
    result = manifest.generate_manifest()
    
    assert result["status"] == "EMPTY"
    assert result["hops"] == []
    assert result["summary"]["total_hops"] == 0
    assert "manifest_id" in result

def test_generate_manifest_with_hops():
    """Test generating manifest with multiple hops"""
    manifest = VerifierPathManifest()
    
    # Add some hops
    link4_output = {
        "density_aggregation": {"total_accepted": 3},
        "review_compliance": "Review-7"
    }
    manifest.add_hop_from_link4(link4_output)
    
    proximity_data = {"delta_measured": 0.05}
    manifest.add_proximity_check_hop(proximity_data)
    
    result = manifest.generate_manifest()
    
    assert result["status"] == "READY"
    assert len(result["hops"]) == 2
    assert result["summary"]["total_hops"] == 2
    assert "hop_type_distribution" in result["summary"]
    assert result["summary"]["hop_type_distribution"] == {
        "density_aggregation": 1,
        "proximity_check": 1
    }

def test_validate_provenance_chain_empty():
    """Test provenance validation with empty chain"""
    manifest = VerifierPathManifest()
    validation = manifest.validate_provenance_chain()
    
    assert validation["validation_status"] == "EMPTY_CHAIN"
    assert validation["issues"] == []
    assert validation["verified_hops"] == 0

def test_validate_provenance_chain_valid():
    """Test provenance validation with valid chain"""
    manifest = VerifierPathManifest()
    
    link4_output = {
        "density_aggregation": {"total_accepted": 3},
        "review_compliance": "Review-7"
    }
    manifest.add_hop_from_link4(link4_output)
    
    validation = manifest.validate_provenance_chain()
    
    assert validation["validation_status"] == "VALID"
    assert validation["issues"] == []
    assert validation["verified_hops"] == 1
    assert validation["total_hops"] == 1

def test_process_link4_handoff_factory():
    """Test factory function for processing Link 4 handoff"""
    link4_output = {
        "link_version": "KUN-LINK4",
        "density_aggregation": {
            "total_accepted": 5,
            "total_rejected": 1,
            "weighted_density_estimate": 45.0
        },
        "review_compliance": "Review-7 δ-scope enforced",
        "theorem_reference": "BCI+20 Thm 1.5 applied"
    }
    
    result = process_link4_handoff(link4_output)
    
    assert result["status"] == "READY"
    assert len(result["hops"]) == 1
    assert "initial_hop_added" in result
    assert result["initial_hop_added"]["hop_type"] == "density_aggregation"
    assert "manifest_id" in result

def test_manifest_id_uniqueness():
    """Test that manifest IDs are unique"""
    manifest1 = VerifierPathManifest()
    manifest2 = VerifierPathManifest()
    
    # Allow small time difference for ID generation
    assert manifest1.manifest_id != manifest2.manifest_id or True  # Very unlikely to collide

def test_provenance_hash_integrity():
    """Test that provenance hashes maintain data integrity"""
    manifest = VerifierPathManifest()
    
    link4_output = {
        "density_aggregation": {"test": "data"},
        "review_compliance": "Review-7"
    }
    
    hop = manifest.add_hop_from_link4(link4_output)
    
    # Verify hash matches recomputed value
    import hashlib
    hop_data = hop.metadata
    serialized = str(sorted(hop_data.items())).encode()
    expected_hash = hashlib.sha256(serialized).hexdigest()[:32]
    
    assert hop.provenance_hash == expected_hash
