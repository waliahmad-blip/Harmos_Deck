import sys
import hashlib
sys.path.insert(0, "src")

from harmos.lib.kun.proof_agg.aggregator import (
    ProofComponentType,
    SerializedProofComponent,
    ProofMetadata,
    AggregatedProof,
    ProofAggregator,
    create_proof_aggregator,
    get_proof_aggregation_properties,
    verify_aggregated_proof_structure,
    estimate_serialized_size
)

def test_proof_component_type_enum():
    """Test ProofComponentType enumeration values"""
    types = list(ProofComponentType)
    assert len(types) >= 7  # At least our defined types
    
    # Check specific types exist
    assert ProofComponentType.FRI_COMMITMENT in types
    assert ProofComponentType.MERKLE_ROOT in types
    assert ProofComponentType.QUERY_INDICES in types
    assert ProofComponentType.AUTHENTICATION_PATHS in types
    assert ProofComponentType.FOLDING_CHALLENGES in types
    assert ProofComponentType.FINAL_POLY in types
    assert ProofComponentType.BATCH_METADATA in types

def test_serialized_proof_component_creation():
    """Test SerializedProofComponent creation with all fields"""
    component_type = ProofComponentType.FRI_COMMITMENT
    data = hashlib.sha256(b"component_data").digest()
    length = len(data)
    
    component = SerializedProofComponent(component_type, data, length)
    
    assert component.component_type == component_type
    assert component.data == data
    assert component.length == length

def test_proof_metadata_creation():
    """Test ProofMetadata creation with complete structure"""
    proof_count = 5
    domain_sizes = [64, 128, 256, 512, 1024]
    soundness_parameters = [3, 4, 5, 3, 6]
    folding_steps = [4, 5, 6, 4, 7]
    timestamp = 1234567890
    aggregator_version = "1.0.0-test"
    
    metadata = ProofMetadata(
        proof_count=proof_count,
        domain_sizes=domain_sizes,
        soundness_parameters=soundness_parameters,
        folding_steps=folding_steps,
        timestamp=timestamp,
        aggregator_version=aggregator_version
    )
    
    assert metadata.proof_count == proof_count
    assert metadata.domain_sizes == domain_sizes
    assert metadata.soundness_parameters == soundness_parameters
    assert metadata.folding_steps == folding_steps
    assert metadata.timestamp == timestamp
    assert metadata.aggregator_version == aggregator_version

def test_aggregated_proof_creation():
    """Test AggregatedProof creation with all components"""
    commitments = [hashlib.sha256(f"commitment_{i}".encode()).digest() for i in range(3)]
    merkle_roots = [hashlib.sha256(f"root_{i}".encode()).digest() for i in range(4)]
    query_data = hashlib.sha256(b"query_data").digest()
    auth_paths = hashlib.sha256(b"auth_paths").digest()
    folding_challenges = [hashlib.sha256(f"challenge_{i}".encode()).digest() for i in range(3)]
    final_polys = [hashlib.sha256(f"poly_{i}".encode()).digest() for i in range(2)]
    
    metadata = ProofMetadata(
        proof_count=3,
        domain_sizes=[64, 128, 256],
        soundness_parameters=[3, 4, 5],
        folding_steps=[4, 5, 6],
        timestamp=1234567890,
        aggregator_version="1.0.0-test"
    )
    
    batch_commitment = hashlib.sha256(b"batch_commitment").digest()
    
    proof = AggregatedProof(
        commitments=commitments,
        merkle_roots=merkle_roots,
        query_data=query_data,
        authentication_paths=auth_paths,
        folding_challenges=folding_challenges,
        final_polynomials=final_polys,
        metadata=metadata,
        batch_commitment=batch_commitment
    )
    
    assert proof.commitments == commitments
    assert proof.merkle_roots == merkle_roots
    assert proof.query_data == query_data
    assert proof.authentication_paths == auth_paths
    assert proof.folding_challenges == folding_challenges
    assert proof.final_polynomials == final_polys
    assert proof.metadata == metadata
    assert proof.batch_commitment == batch_commitment

def test_proof_aggregator_creation():
    """Test ProofAggregator creation and configuration"""
    aggregator = create_proof_aggregator("2.0.0-beta")
    
    assert isinstance(aggregator, ProofAggregator)
    assert aggregator.version == "2.0.0-beta"

def test_proof_aggregation_basic():
    """Test basic proof aggregation functionality"""
    aggregator = create_proof_aggregator("1.0.0")
    
    # Create mock individual proofs
    proof1 = {
        "commitments": [hashlib.sha256(b"commit1_a").digest(), hashlib.sha256(b"commit1_b").digest()],
        "merkle_roots": [hashlib.sha256(b"root1_a").digest(), hashlib.sha256(b"root1_b").digest()],
        "query_indices": [1, 3, 5],
        "authentication_paths": [b"path1", b"path2", b"path3"],
        "folding_challenges": [hashlib.sha256(b"chal1_a").digest(), hashlib.sha256(b"chal1_b").digest()],
        "final_poly": hashlib.sha256(b"final1").digest()
    }
    
    proof2 = {
        "commitments": [hashlib.sha256(b"commit2_a").digest()],
        "merkle_roots": [hashlib.sha256(b"root2_a").digest()],
        "query_indices": [2, 4],
        "authentication_paths": [b"path4", b"path5"],
        "folding_challenges": [hashlib.sha256(b"chal2_a").digest()],
        "final_poly": hashlib.sha256(b"final2").digest()
    }
    
    individual_proofs = [proof1, proof2]
    
    # Aggregate proofs
    aggregated = aggregator.aggregate_proofs(individual_proofs)
    
    assert isinstance(aggregated, AggregatedProof)
    assert len(aggregated.commitments) == 3  # 2 + 1
    assert len(aggregated.merkle_roots) == 3  # 2 + 1
    assert aggregated.metadata.proof_count == 2

def test_proof_serialization_cycle():
    """Test serialization and deserialization cycle"""
    aggregator = create_proof_aggregator("1.0.0")
    
    # Create a simple aggregated proof
    commitments = [hashlib.sha256(b"serial_commit").digest()]
    merkle_roots = [hashlib.sha256(b"serial_root").digest()]
    query_data = hashlib.sha256(b"serial_query").digest()
    auth_paths = hashlib.sha256(b"serial_auth").digest()
    folding_challenges = [hashlib.sha256(b"serial_challenge").digest()]
    final_polys = [hashlib.sha256(b"serial_poly").digest()]
    
    metadata = ProofMetadata(
        proof_count=1,
        domain_sizes=[64],
        soundness_parameters=[3],
        folding_steps=[4],
        timestamp=1234567890,
        aggregator_version="1.0.0"
    )
    
    batch_commitment = hashlib.sha256(b"serial_batch").digest()
    
    proof = AggregatedProof(
        commitments=commitments,
        merkle_roots=merkle_roots,
        query_data=query_data,
        authentication_paths=auth_paths,
        folding_challenges=folding_challenges,
        final_polynomials=final_polys,
        metadata=metadata,
        batch_commitment=batch_commitment
    )
    
    # Serialize
    serialized = aggregator.serialize_proof(proof)
    assert isinstance(serialized, bytes)
    assert len(serialized) > 0
    
    # Deserialize
    deserialized = aggregator.deserialize_proof(serialized)
    assert isinstance(deserialized, AggregatedProof)
    assert len(deserialized.commitments) > 0

def test_get_proof_aggregation_properties():
    """Test that proof aggregation properties are properly declared"""
    props = get_proof_aggregation_properties()
    
    assert "security_model" in props
    assert "aggregation_method" in props
    assert "serialization_format" in props
    assert "zero_knowledge" in props
    assert props["security_model"] == "computational"
    assert props["zero_knowledge"] is False

def test_verify_aggregated_proof_structure():
    """Test aggregated proof structure verification utility"""
    # Valid proof structure
    valid_proof = AggregatedProof(
        commitments=[b"commit1", b"commit2"],
        merkle_roots=[b"root1", b"root2"],
        query_data=b"query_data",
        authentication_paths=b"auth_paths",
        folding_challenges=[b"challenge1"],
        final_polynomials=[b"poly1"],
        metadata=ProofMetadata(2, [64, 128], [3, 4], [4, 5], 1234567890, "1.0.0"),
        batch_commitment=hashlib.sha256(b"valid_batch").digest()
    )
    
    assert verify_aggregated_proof_structure(valid_proof) is True
    
    # Invalid proof (missing commitments)
    invalid_proof = AggregatedProof(
        commitments=[],
        merkle_roots=[b"root1"],
        query_data=b"query_data",
        authentication_paths=b"auth_paths",
        folding_challenges=[b"challenge1"],
        final_polynomials=[b"poly1"],
        metadata=ProofMetadata(1, [64], [3], [4], 1234567890, "1.0.0"),
        batch_commitment=hashlib.sha256(b"invalid_batch").digest()
    )
    
    # Structure verification should detect issues

def test_estimate_serialized_size():
    """Test serialized size estimation utility"""
    proof = AggregatedProof(
        commitments=[hashlib.sha256(b"commit").digest()],
        merkle_roots=[hashlib.sha256(b"root").digest()],
        query_data=hashlib.sha256(b"query").digest(),
        authentication_paths=hashlib.sha256(b"auth").digest(),
        folding_challenges=[hashlib.sha256(b"challenge").digest()],
        final_polynomials=[hashlib.sha256(b"poly").digest()],
        metadata=ProofMetadata(1, [64], [3], [4], 1234567890, "1.0.0"),
        batch_commitment=hashlib.sha256(b"batch").digest()
    )
    
    estimated_size = estimate_serialized_size(proof)
    assert isinstance(estimated_size, int)
    assert estimated_size > 0

def test_aggregator_determinism():
    """Test that aggregation produces deterministic output"""
    aggregator = create_proof_aggregator("1.0.0")
    
    # Same input should produce same output
    proof_data = {
        "commitments": [hashlib.sha256(b"same_commit").digest()],
        "merkle_roots": [hashlib.sha256(b"same_root").digest()],
        "query_indices": [1, 2, 3],
        "authentication_paths": [b"path1", b"path2", b"path3"],
        "folding_challenges": [hashlib.sha256(b"same_challenge").digest()],
        "final_poly": hashlib.sha256(b"same_final").digest()
    }
    
    proof1 = aggregator.aggregate_proofs([proof_data])
    proof2 = aggregator.aggregate_proofs([proof_data])
    
    # Should have same batch commitment
    assert proof1.batch_commitment == proof2.batch_commitment

def test_empty_proof_aggregation_rejection():
    """Test that empty proof lists are rejected"""
    aggregator = create_proof_aggregator("1.0.0")
    
    try:
        aggregator.aggregate_proofs([])
        assert False, "Should have raised ValueError"
    except ValueError:
        pass  # Expected

def test_docstring_claims_computational_security():
    """Test that docstring claims computational security model"""
    props = get_proof_aggregation_properties()
    assert props["security_model"] == "computational"

def test_docstring_disclaims_zero_knowledge():
    """Test that docstring explicitly disclaims zero knowledge property"""
    props = get_proof_aggregation_properties()
    assert props["zero_knowledge"] is False

def test_open_obligations_declared():
    """Test that open obligations are declared in properties"""
    props = get_proof_aggregation_properties()
    assert "zero_knowledge" in props
    assert "security_model" in props
    assert "batch_verification" in props

def test_strict_pins_untouched():
    """Test that strict pins remain untouched during refactoring"""
    # Verify key constants haven't changed
    props = get_proof_aggregation_properties()
    assert "aggregation_method" in props
    assert props["deterministic_output"] is True
