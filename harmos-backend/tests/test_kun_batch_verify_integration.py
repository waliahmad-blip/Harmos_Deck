import sys
import hashlib
sys.path.insert(0, "src")

from harmos.lib.kun.batch_verify.verifier import (
    create_batch_verifier,
    BatchVerificationRequest,
    VerificationStatus,
    BatchVerificationResult
)
from harmos.lib.kun.proof_agg.aggregator import (
    create_proof_aggregator,
    AggregatedProof,
    ProofMetadata
)

def test_batch_verification_integration_with_proof_aggregation():
    """Test batch verification integrates with proof aggregation components"""
    # Create components
    verifier = create_batch_verifier(max_workers=2)
    aggregator = create_proof_aggregator("1.0.0-integration")
    
    # Create mock aggregated proofs
    proof1 = AggregatedProof(
        commitments=[hashlib.sha256(b"commit1").digest()],
        merkle_roots=[hashlib.sha256(b"root1").digest()],
        query_data=hashlib.sha256(b"query1").digest(),
        authentication_paths=hashlib.sha256(b"auth1").digest(),
        folding_challenges=[hashlib.sha256(b"challenge1").digest()],
        final_polynomials=[hashlib.sha256(b"poly1").digest()],
        metadata=ProofMetadata(1, [64], [3], [4], 1234567890, "1.0.0"),
        batch_commitment=hashlib.sha256(b"batch1").digest()
    )
    
    proof2 = AggregatedProof(
        commitments=[hashlib.sha256(b"commit2").digest()],
        merkle_roots=[hashlib.sha256(b"root2").digest()],
        query_data=hashlib.sha256(b"query2").digest(),
        authentication_paths=hashlib.sha256(b"auth2").digest(),
        folding_challenges=[hashlib.sha256(b"challenge2").digest()],
        final_polynomials=[hashlib.sha256(b"poly2").digest()],
        metadata=ProofMetadata(1, [128], [4], [5], 1234567891, "1.0.0"),
        batch_commitment=hashlib.sha256(b"batch2").digest()
    )
    
    # Create batch verification request
    request = BatchVerificationRequest(
        batch_id="integration_test_batch",
        aggregated_proofs=[proof1, proof2],
        priority=1,
        timeout_seconds=5.0,
        parallelize=True
    )
    
    # Perform batch verification
    result = verifier.verify_batch(request)
    
    # Verify result structure
    assert isinstance(result, BatchVerificationResult)
    assert result.batch_id == "integration_test_batch"
    assert result.total_proofs == 2
    assert result.status in [VerificationStatus.SUCCESS, VerificationStatus.PARTIAL]

def test_proof_aggregation_output_verification():
    """Test that proof aggregation outputs can be verified"""
    aggregator = create_proof_aggregator("1.0.0-verifier")
    verifier = create_batch_verifier()
    
    # Create mock individual proofs for aggregation
    individual_proofs = [
        {
            "commitments": [hashlib.sha256(b"commit_a").digest()],
            "merkle_roots": [hashlib.sha256(b"root_a").digest()],
            "query_indices": [1, 3],
            "authentication_paths": [b"path1", b"path2"],
            "folding_challenges": [hashlib.sha256(b"challenge_a").digest()],
            "final_poly": hashlib.sha256(b"final_a").digest()
        },
        {
            "commitments": [hashlib.sha256(b"commit_b").digest()],
            "merkle_roots": [hashlib.sha256(b"root_b").digest()],
            "query_indices": [2, 4],
            "authentication_paths": [b"path3", b"path4"],
            "folding_challenges": [hashlib.sha256(b"challenge_b").digest()],
            "final_poly": hashlib.sha256(b"final_b").digest()
        }
    ]
    
    # Aggregate proofs
    aggregated = aggregator.aggregate_proofs(individual_proofs)
    
    # Verify the aggregated proof
    request = BatchVerificationRequest(
        batch_id="agg_verify_test",
        aggregated_proofs=[aggregated],
        priority=1,
        timeout_seconds=5.0,
        parallelize=False
    )
    
    result = verifier.verify_batch(request)
    assert isinstance(result, BatchVerificationResult)
    assert result.total_proofs == 1

def test_batch_verification_resource_tracking():
    """Test that batch verification tracks resource usage"""
    verifier = create_batch_verifier(max_workers=4)
    
    # Create multiple proofs to trigger parallel processing
    proofs = [AggregatedProof(
        commitments=[hashlib.sha256(f"commit{i}".encode()).digest()],
        merkle_roots=[hashlib.sha256(f"root{i}".encode()).digest()],
        query_data=hashlib.sha256(f"query{i}".encode()).digest(),
        authentication_paths=hashlib.sha256(f"auth{i}".encode()).digest(),
        folding_challenges=[hashlib.sha256(f"challenge{i}".encode()).digest()],
        final_polynomials=[hashlib.sha256(f"poly{i}".encode()).digest()],
        metadata=ProofMetadata(1, [64], [3], [4], 1234567890+i, "1.0.0"),
        batch_commitment=hashlib.sha256(f"batch{i}".encode()).digest()
    ) for i in range(8)]
    
    request = BatchVerificationRequest(
        batch_id="resource_test",
        aggregated_proofs=proofs,
        priority=1,
        timeout_seconds=10.0,
        parallelize=True
    )
    
    result = verifier.verify_batch(request)
    
    # Should track resource usage
    assert "workers_used" in result.resource_usage
    assert result.resource_usage["workers_used"] >= 1
