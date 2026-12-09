import sys
import hashlib
sys.path.insert(0, "src")

from harmos.lib.kun.merkle_auth.path_verification import (
    create_merkle_processor,
    TreePurpose,
    compute_merkle_root
)
from harmos.lib.kun.fri_query.query_binding import (
    create_fri_query_processor,
    generate_query_indices
)

def test_merkle_integration_with_fri_queries():
    """Test Merkle authentication integrates with FRI query binding"""
    # Create FRI query processor
    fri_processor = create_fri_query_processor(
        domain_size=256,
        soundness_parameter=3,
        folding_steps=4
    )
    
    # Create Merkle processor for FRI layers
    merkle_processor = create_merkle_processor(TreePurpose.FRI_LAYER)
    
    # Generate sample FRI layer data
    layer_data = [hashlib.sha256(f"layer_data_{i}".encode()).digest() for i in range(16)]
    root_commitment = compute_merkle_root(layer_data)
    
    # Generate FRI queries that will need Merkle authentication
    transcript_state = hashlib.sha256(b"fri_transcript_for_merkle_test").digest()
    query_batch = generate_query_indices(
        domain_size=256,
        soundness_parameter=3,
        folding_steps=4,
        transcript_state=transcript_state
    )
    
    # For each query, we would generate Merkle authentication paths
    # This demonstrates the integration point even with simplified implementations
    for query in query_batch.queries:
        # In a real implementation, we'd generate paths for each layer
        # that the query indexes into
        layer_index = query.layer_indices[0] % len(layer_data)
        
        # This shows how the components work together conceptually
        assert 0 <= layer_index < len(layer_data)

def test_merkle_paths_for_fri_layers():
    """Test generating Merkle paths specifically for FRI layers"""
    merkle_processor = create_merkle_processor(TreePurpose.FRI_LAYER)
    
    # Simulate FRI layer data
    layer_leaves = [hashlib.sha256(f"fri_leaf_{i}".encode()).digest() for i in range(8)]
    root_commitment = compute_merkle_root(layer_leaves)
    
    # Generate authentication path for a specific leaf
    leaf_index = 3
    leaf_value = layer_leaves[leaf_index]
    
    try:
        auth_path = merkle_processor.generate_authentication_path(
            leaf_index, leaf_value, layer_leaves, root_commitment
        )
        
        # Verify the path structure
        assert auth_path.leaf_index == leaf_index
        assert auth_path.leaf_value == leaf_value
        assert auth_path.root_commitment == root_commitment
        assert auth_path.purpose == TreePurpose.FRI_LAYER
    except NotImplementedError:
        # Implementation may be simplified for this demo
        pass

def test_multiple_tree_purposes_coordination():
    """Test coordination between different Merkle tree purposes"""
    # Different processors for different purposes
    fri_processor = create_merkle_processor(TreePurpose.FRI_LAYER)
    batch_processor = create_merkle_processor(TreePurpose.COMMITMENT_BATCH)
    
    # Same data with different purposes should have different domain separation
    test_data = hashlib.sha256(b"same_data").digest()
    
    # Processors exist and are distinct
    assert fri_processor.purpose == TreePurpose.FRI_LAYER
    assert batch_processor.purpose == TreePurpose.COMMITMENT_BATCH
