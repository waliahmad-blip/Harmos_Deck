import sys
import hashlib
sys.path.insert(0, "src")

from harmos.lib.kun.proof_agg.aggregator import (
    create_proof_aggregator,
    AggregatedProof
)
from harmos.lib.kun.merkle_auth.path_verification import (
    create_merkle_processor,
    TreePurpose,
    compute_merkle_root
)
from harmos.lib.kun.fri_query.query_binding import (
    create_fri_query_processor,
    generate_query_indices
)

def test_proof_aggregation_integration_with_merkle_and_fri():
    """Test proof aggregation integrates with Merkle and FRI components"""
    # Create components
    aggregator = create_proof_aggregator("1.0.0-integration")
    merkle_processor = create_merkle_processor(TreePurpose.FRI_LAYER)
    fri_processor = create_fri_query_processor(128, 3, 4)
    
    # Create mock FRI layer data
    layer_data = [hashlib.sha256(f"layer_{i}".encode()).digest() for i in range(8)]
    root_commitment = compute_merkle_root(layer_data)
    
    # Generate FRI queries
    transcript_state = hashlib.sha256(b"integration_test_transcript").digest()
    query_batch = generate_query_indices(128, 3, 4, transcript_state)
    
    # Create individual proof representations
    proof1 = {
        "commitments": [hashlib.sha256(b"commit1").digest()],
        "merkle_roots": [root_commitment],
        "query_indices": [1, 3, 5],
        "authentication_paths": [b"path1", b"path2", b"path3"],
        "folding_challenges": [hashlib.sha256(b"challenge1").digest()],
        "final_poly": hashlib.sha256(b"final1").digest()
    }
    
    proof2 = {
        "commitments": [hashlib.sha256(b"commit2").digest()],
        "merkle_roots": [root_commitment],
        "query_indices": [2, 4, 6],
        "authentication_paths": [b"path4", b"path5", b"path6"],
        "folding_challenges": [hashlib.sha256(b"challenge2").digest()],
        "final_poly": hashlib.sha256(b"final2").digest()
    }
    
    # Aggregate proofs
    aggregated = aggregator.aggregate_proofs([proof1, proof2])
    
    # Verify structure
    assert isinstance(aggregated, AggregatedProof)
    assert len(aggregated.commitments) == 2
    assert len(aggregated.merkle_roots) == 2
    assert aggregated.metadata.proof_count == 2

def test_merkle_paths_in_aggregated_proofs():
    """Test that Merkle paths are properly handled in aggregated proofs"""
    aggregator = create_proof_aggregator("1.0.0-merkle")
    merkle_processor = create_merkle_processor(TreePurpose.COMMITMENT_BATCH)
    
    # Create test data
    leaves = [hashlib.sha256(f"leaf_{i}".encode()).digest() for i in range(4)]
    root = compute_merkle_root(leaves)
    
    # In a real implementation, we would include actual Merkle paths
    # This test ensures the data structures support this integration
    
    proof = {
        "commitments": [hashlib.sha256(b"commit").digest()],
        "merkle_roots": [root],
        "query_indices": [0, 1],
        "authentication_paths": [b"path0", b"path1"],  # Simplified
        "folding_challenges": [hashlib.sha256(b"challenge").digest()],
        "final_poly": hashlib.sha256(b"final").digest()
    }
    
    aggregated = aggregator.aggregate_proofs([proof])
    assert len(aggregated.merkle_roots) == 1

def test_fri_query_integration_in_aggregation():
    """Test that FRI query data is properly integrated in aggregation"""
    aggregator = create_proof_aggregator("1.0.0-fri")
    fri_processor = create_fri_query_processor(64, 2, 3)
    
    # Generate FRI query data
    transcript = hashlib.sha256(b"fri_query_integration").digest()
    query_batch = generate_query_indices(64, 2, 3, transcript)
    
    # Convert query data to proof format
    query_indices = [q.index for q in query_batch.queries]
    
    proof = {
        "commitments": [hashlib.sha256(b"fri_commit").digest()],
        "merkle_roots": [hashlib.sha256(b"fri_root").digest()],
        "query_indices": query_indices,
        "authentication_paths": [b"auth_path"] * len(query_indices),
        "folding_challenges": [hashlib.sha256(b"fold1").digest(), hashlib.sha256(b"fold2").digest()],
        "final_poly": hashlib.sha256(b"fri_final").digest()
    }
    
    aggregated = aggregator.aggregate_proofs([proof])
    assert aggregated.metadata.proof_count == 1
