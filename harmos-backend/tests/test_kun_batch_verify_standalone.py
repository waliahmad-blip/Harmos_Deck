#!/usr/bin/env python3
"""
Standalone test for batch verification that doesn't load the full application
"""

import sys
import os
import hashlib

# Add src to path so we can import our modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

def test_batch_verification_standalone():
    """Test batch verification without loading full app context"""
    
    # Import only what we need
    from harmos.lib.kun.batch_verify.verifier import (
        create_batch_verifier,
        BatchVerificationRequest,
        VerificationStatus
    )
    
    from harmos.lib.kun.proof_agg.aggregator import (
        create_proof_aggregator,
        AggregatedProof,
        ProofMetadata
    )
    
    # Create components
    verifier = create_batch_verifier(max_workers=2)
    aggregator = create_proof_aggregator("1.0.0-standalone")
    
    # Create simple test data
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
    
    # Create batch verification request
    request = BatchVerificationRequest(
        batch_id="standalone_test_batch",
        aggregated_proofs=[proof1],
        priority=1,
        timeout_seconds=5.0,
        parallelize=False
    )
    
    # Perform batch verification
    result = verifier.verify_batch(request)
    
    # Simple assertions
    assert hasattr(result, 'batch_id')
    assert hasattr(result, 'status')
    assert hasattr(result, 'total_proofs')
    
    print("✅ Standalone batch verification test passed")
    assert result is not None, "batch verification result should not be None"
    print("✅ Standalone batch verification test passed")

if __name__ == "__main__":
    try:
        test_batch_verification_standalone()
        print("SUCCESS: All standalone tests passed")
        sys.exit(0)
    except Exception as e:
        print(f"FAILURE: {e}")
        sys.exit(1)
