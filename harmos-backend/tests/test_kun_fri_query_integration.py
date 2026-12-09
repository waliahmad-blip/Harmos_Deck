import sys
import hashlib
sys.path.insert(0, "src")

from harmos.lib.kun.fri_query.query_binding import (
    create_fri_query_processor,
    generate_query_indices,
    FRIQueryProcessor
)
from harmos.lib.kun.confidential_commitment import (
    ConfidentialCommitment,
    create_commitment_pair
)

def test_fri_query_integration_with_confidential_commitment():
    """Test FRI query binding integrates with confidential commitment"""
    # Create a commitment to bind FRI queries to
    message = b"test FRI query binding integration"
    commitment_bytes, randomness = create_commitment_pair(message)
    
    # Use commitment as part of transcript state for query binding
    transcript_state = hashlib.sha256()
    transcript_state.update(b"fri_query_transcript_prefix")
    transcript_state.update(commitment_bytes)
    transcript_state_bytes = transcript_state.digest()
    
    # Create FRI query processor
    processor = create_fri_query_processor(
        domain_size=256,
        soundness_parameter=5,
        folding_steps=4
    )
    
    # Generate queries bound to the commitment
    query_batch = generate_query_indices(
        domain_size=256,
        soundness_parameter=5,
        folding_steps=4,
        transcript_state=transcript_state_bytes
    )
    
    # Verify structure
    assert len(query_batch.queries) == 5
    assert query_batch.domain_size == 256
    assert query_batch.folding_steps == 4
    
    # Each query should be bound to our commitment
    for query in query_batch.queries:
        assert len(query.challenge_binding) == 32

def test_fri_processor_with_confidential_context():
    """Test FRI processor operates correctly with confidential context"""
    # Create confidential context
    confidential_message = b"confidential FRI context data"
    commitment, randomness = create_commitment_pair(confidential_message)
    
    # Initialize FRI processor with this context
    fri_processor = FRIQueryProcessor(
        domain_size=128,
        soundness_parameter=3,
        folding_steps=3
    )
    
    # The processor should work normally regardless of message confidentiality
    assert fri_processor.domain_size == 128
    assert fri_processor.soundness_parameter == 3
    assert fri_processor.folding_steps == 3
    
    # Transcript state incorporates confidential commitment
    transcript_state = hashlib.sha256(commitment).digest()
    
    # Generate bound queries
    query_batch = generate_query_indices(
        domain_size=128,
        soundness_parameter=3,
        folding_steps=3,
        transcript_state=transcript_state
    )
    
    # Structure should be preserved
    assert len(query_batch.queries) == 3
