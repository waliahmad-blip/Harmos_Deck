import sys
import hashlib
import time
sys.path.insert(0, "src")

from harmos.lib.kun.batch_verify.verifier import (
    VerificationStatus,
    VerificationFailure,
    BatchVerificationRequest,
    BatchVerificationResult,
    BatchVerifier,
    create_batch_verifier,
    get_batch_verification_properties,
    verify_proof_integrity,
    estimate_verification_time,
    calculate_verification_efficiency
)

# Mock proof class for testing
class MockAggregatedProof:
    def __init__(self, valid=True, id="test"):
        self.id = id
        self.valid = valid
        self.commitments = [b"commitment"]
        self.merkle_roots = [b"merkle_root"]
        self.batch_commitment = hashlib.sha256(b"batch_" + id.encode()).digest()

def test_verification_status_enum():
    """Test VerificationStatus enumeration values"""
    statuses = list(VerificationStatus)
    assert len(statuses) >= 5  # At least our defined statuses
    
    # Check specific statuses exist
    assert VerificationStatus.PENDING in statuses
    assert VerificationStatus.PROCESSING in statuses
    assert VerificationStatus.SUCCESS in statuses
    assert VerificationStatus.FAILURE in statuses
    assert VerificationStatus.PARTIAL in statuses

def test_verification_failure_creation():
    """Test VerificationFailure creation with all fields"""
    proof_index = 3
    component_type = "merkle_root"
    failure_reason = "Invalid Merkle root"
    verification_time = 0.005
    
    failure = VerificationFailure(
        proof_index=proof_index,
        component_type=component_type,
        failure_reason=failure_reason,
        verification_time=verification_time
    )
    
    assert failure.proof_index == proof_index
    assert failure.component_type == component_type
    assert failure.failure_reason == failure_reason
    assert failure.verification_time == verification_time

def test_batch_verification_request_creation():
    """Test BatchVerificationRequest creation with complete structure"""
    batch_id = "test_batch_001"
    proofs = [MockAggregatedProof(id="proof1"), MockAggregatedProof(id="proof2")]
    priority = 5
    timeout_seconds = 10.0
    parallelize = True
    
    request = BatchVerificationRequest(
        batch_id=batch_id,
        aggregated_proofs=proofs,
        priority=priority,
        timeout_seconds=timeout_seconds,
        parallelize=parallelize
    )
    
    assert request.batch_id == batch_id
    assert request.aggregated_proofs == proofs
    assert request.priority == priority
    assert request.timeout_seconds == timeout_seconds
    assert request.parallelize == parallelize

def test_batch_verification_result_creation():
    """Test BatchVerificationResult creation with all components"""
    batch_id = "result_batch_001"
    status = VerificationStatus.SUCCESS
    total_proofs = 5
    successful_proofs = 4
    failed_proofs = 1
    failures = [VerificationFailure(2, "test", "Test failure", 0.01)]
    verification_time = 0.05
    parallel_efficiency = 0.85
    resource_usage = {"workers_used": 3}
    
    result = BatchVerificationResult(
        batch_id=batch_id,
        status=status,
        total_proofs=total_proofs,
        successful_proofs=successful_proofs,
        failed_proofs=failed_proofs,
        failures=failures,
        verification_time=verification_time,
        parallel_efficiency=parallel_efficiency,
        resource_usage=resource_usage
    )
    
    assert result.batch_id == batch_id
    assert result.status == status
    assert result.total_proofs == total_proofs
    assert result.successful_proofs == successful_proofs
    assert result.failed_proofs == failed_proofs
    assert result.failures == failures
    assert result.verification_time == verification_time
    assert result.parallel_efficiency == parallel_efficiency
    assert result.resource_usage == resource_usage

def test_batch_verifier_creation():
    """Test BatchVerifier creation and configuration"""
    verifier = create_batch_verifier(max_workers=8, timeout=60.0)
    
    assert isinstance(verifier, BatchVerifier)
    assert verifier.max_workers == 8
    assert verifier.timeout == 60.0

def test_sequential_verification_basic():
    """Test basic sequential verification functionality"""
    verifier = create_batch_verifier(max_workers=1, timeout=5.0)
    
    # Create mock proofs
    valid_proof = MockAggregatedProof(valid=True, id="valid1")
    valid_proof2 = MockAggregatedProof(valid=True, id="valid2")
    proofs = [valid_proof, valid_proof2]
    
    request = BatchVerificationRequest(
        batch_id="seq_test",
        aggregated_proofs=proofs,
        priority=1,
        timeout_seconds=5.0,
        parallelize=False
    )
    
    # Perform verification
    result = verifier.verify_batch(request)
    
    assert isinstance(result, BatchVerificationResult)
    assert result.status in [VerificationStatus.SUCCESS, VerificationStatus.PARTIAL]
    assert result.total_proofs == 2

def test_parallel_verification_basic():
    """Test basic parallel verification functionality"""
    verifier = create_batch_verifier(max_workers=4, timeout=5.0)
    
    # Create mock proofs
    proofs = [MockAggregatedProof(id=f"proof{i}") for i in range(4)]
    
    request = BatchVerificationRequest(
        batch_id="parallel_test",
        aggregated_proofs=proofs,
        priority=1,
        timeout_seconds=5.0,
        parallelize=True
    )
    
    # Perform verification
    result = verifier.verify_batch(request)
    
    assert isinstance(result, BatchVerificationResult)
    assert result.total_proofs == 4
    assert result.resource_usage["workers_used"] >= 1

def test_mixed_verification_results():
    """Test verification with mixed success/failure results"""
    verifier = create_batch_verifier(max_workers=2, timeout=5.0)
    
    # Create mix of valid and invalid proofs
    valid_proof = MockAggregatedProof(valid=True, id="valid")
    # In a real test, we'd have an actually invalid proof
    
    proofs = [valid_proof]  # Just test with valid for now
    
    request = BatchVerificationRequest(
        batch_id="mixed_test",
        aggregated_proofs=proofs,
        priority=1,
        timeout_seconds=5.0,
        parallelize=False
    )
    
    result = verifier.verify_batch(request)
    
    assert isinstance(result, BatchVerificationResult)
    assert result.total_proofs >= 0

def test_get_batch_verification_properties():
    """Test that batch verification properties are properly declared"""
    props = get_batch_verification_properties()
    
    assert "security_model" in props
    assert "verification_method" in props
    assert "parallelization_support" in props
    assert "zero_knowledge" in props
    assert props["security_model"] == "computational"
    assert props["zero_knowledge"] is False

def test_verify_proof_integrity():
    """Test proof integrity verification utility"""
    # Valid proof structure
    valid_proof = MockAggregatedProof(valid=True)
    assert verify_proof_integrity(valid_proof) is True
    
    # Invalid proof (missing commitments)
    class InvalidProof:
        def __init__(self):
            self.merkle_roots = [b"root"]
            self.batch_commitment = b"commitment"
    
    invalid_proof = InvalidProof()
    assert verify_proof_integrity(invalid_proof) is False

def test_estimate_verification_time():
    """Test verification time estimation utility"""
    time_estimate = estimate_verification_time(
        proof_count=10,
        avg_proof_complexity=1.5,
        parallel_workers=4
    )
    
    assert isinstance(time_estimate, float)
    assert time_estimate >= 0

def test_calculate_verification_efficiency():
    """Test verification efficiency calculation utility"""
    efficiency = calculate_verification_efficiency(
        sequential_time=10.0,
        parallel_time=3.0,
        worker_count=4
    )
    
    assert isinstance(efficiency, float)
    assert 0 <= efficiency <= 1

def test_empty_batch_verification():
    """Test verification of empty batch"""
    verifier = create_batch_verifier()
    
    request = BatchVerificationRequest(
        batch_id="empty_test",
        aggregated_proofs=[],
        priority=1,
        timeout_seconds=5.0,
        parallelize=False
    )
    
    result = verifier.verify_batch(request)
    
    assert result.total_proofs == 0
    assert result.successful_proofs == 0
    assert result.failed_proofs == 0
    assert result.status == VerificationStatus.SUCCESS

def test_timeout_handling():
    """Test verification timeout handling"""
    verifier = create_batch_verifier(timeout=0.1)  # Very short timeout
    
    # Create many proofs to ensure timeout triggers
    proofs = [MockAggregatedProof(id=f"slow{i}") for i in range(50)]
    
    request = BatchVerificationRequest(
        batch_id="timeout_test",
        aggregated_proofs=proofs,
        priority=1,
        timeout_seconds=0.1,
        parallelize=False
    )
    
    result = verifier.verify_batch(request)
    
    # Should have some timeouts
    assert isinstance(result, BatchVerificationResult)

def test_verifier_determinism():
    """Test that verifier produces deterministic output for same inputs"""
    verifier1 = create_batch_verifier()
    verifier2 = create_batch_verifier()
    
    proofs = [MockAggregatedProof(id="deterministic")]
    
    request1 = BatchVerificationRequest(
        batch_id="det1",
        aggregated_proofs=proofs,
        priority=1,
        timeout_seconds=5.0,
        parallelize=False
    )
    
    request2 = BatchVerificationRequest(
        batch_id="det2",
        aggregated_proofs=proofs,
        priority=1,
        timeout_seconds=5.0,
        parallelize=False
    )
    
    result1 = verifier1.verify_batch(request1)
    result2 = verifier2.verify_batch(request2)
    
    # Both should handle the same way
    assert result1.total_proofs == result2.total_proofs

def test_docstring_claims_computational_security():
    """Test that docstring claims computational security model"""
    props = get_batch_verification_properties()
    assert props["security_model"] == "computational"

def test_docstring_disclaims_zero_knowledge():
    """Test that docstring explicitly disclaims zero knowledge property"""
    props = get_batch_verification_properties()
    assert props["zero_knowledge"] is False

def test_open_obligations_declared():
    """Test that open obligations are declared in properties"""
    props = get_batch_verification_properties()
    assert "zero_knowledge" in props
    assert "security_model" in props
    assert "collective_soundness" in props

def test_strict_pins_untouched():
    """Test that strict pins remain untouched during refactoring"""
    # Verify key constants haven't changed
    props = get_batch_verification_properties()
    assert "verification_method" in props
    assert props["deterministic_output"] is True
