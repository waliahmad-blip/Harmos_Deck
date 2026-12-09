# KUN Link 7–9 Depth Audit (Initial Evidence Pass)

_Generated: 2026-12-09 11:47:25 UTC_

## Scope
- Link 7 commit: `7a52058`
- Link 8 commit: `518e8c0`
- Link 9 commit: `f89031f`

## Commit file manifests

### 7a52058
- 7a52058 KUN-LINK7-EXECUTION: FRI Query Binding and Soundness Amplification
harmos-backend/src/harmos/lib/kun/fri_query/__init__.py
harmos-backend/src/harmos/lib/kun/fri_query/query_binding.py
harmos-backend/tests/test_kun_fri_query_binding.py
harmos-backend/tests/test_kun_fri_query_integration.py

### 518e8c0
- 518e8c0 KUN-LINK8-EXECUTION: Merkle Authentication Path Verification
harmos-backend/src/harmos/lib/kun/merkle_auth/__init__.py
harmos-backend/src/harmos/lib/kun/merkle_auth/path_verification.py
harmos-backend/tests/test_kun_merkle_auth.py
harmos-backend/tests/test_kun_merkle_fri_integration.py

### f89031f
- f89031f KUN-LINK9-EXECUTION: Proof Aggregation and Serialization
harmos-backend/dev/kun/k6_i300_parameters.json
harmos-backend/src/harmos/lib/kun/batch_verify/__init__.py
harmos-backend/src/harmos/lib/kun/batch_verify/verifier.py
harmos-backend/src/harmos/lib/kun/proof_agg/__init__.py
harmos-backend/src/harmos/lib/kun/proof_agg/aggregator.py
harmos-backend/tests/test_kun_batch_verification.py
harmos-backend/tests/test_kun_batch_verify_integration.py
harmos-backend/tests/test_kun_batch_verify_standalone.py
harmos-backend/tests/test_kun_proof_agg_integration.py
harmos-backend/tests/test_kun_proof_aggregation.py

## Placeholder/mocking term scan (KUN paths + tests)

```
src/harmos/lib/kun/fri_query/query_binding.py:75:        # Generate placeholder values for demonstration
src/harmos/lib/kun/kun_operator_adapter.py:69:#: here, the adapter logs that its value is a placeholder awaiting the
src/harmos/lib/kun/proof_agg/aggregator.py:111:            # Extract metadata (using dummy values for this example)
src/harmos/lib/kun/proof_agg/aggregator.py:235:            commitments=[b"dummy"] * commitment_count,
src/harmos/lib/kun/proof_agg/aggregator.py:236:            merkle_roots=[b"dummy"] * merkle_count,
src/harmos/lib/kun/proof_agg/aggregator.py:237:            query_data=b"dummy",
src/harmos/lib/kun/proof_agg/aggregator.py:238:            authentication_paths=b"dummy",
src/harmos/lib/kun/proof_agg/aggregator.py:239:            folding_challenges=[b"dummy"],
src/harmos/lib/kun/proof_agg/aggregator.py:240:            final_polynomials=[b"dummy"],
tests/test_kun_batch_verification.py:127:    # Create mock proofs
tests/test_kun_batch_verification.py:151:    # Create mock proofs
tests/test_kun_batch_verify_integration.py:23:    # Create mock aggregated proofs
tests/test_kun_batch_verify_integration.py:69:    # Create mock individual proofs for aggregation
tests/test_kun_confidential_commitment.py:217:def test_poseidon_not_hardcoded():
tests/test_kun_confidential_commitment.py:218:    """Test that implementation doesn't hardcode Poseidon references"""
tests/test_kun_k6_confidential_commitment.py:174:def test_poseidon_not_hardcoded(cc):
tests/test_kun_k6_confidential_commitment.py:176:    assert "deliberately NOT Poseidon2-hardcoded" in src
tests/test_kun_proof_agg_integration.py:26:    # Create mock FRI layer data
tests/test_kun_proof_aggregation.py:119:    # Create mock individual proofs
tests/test_kun_relation_link3.py:15:    # Create mock constraint polynomials
```

## Link-3 binding continuity check

```
src/harmos/lib/kun/relation_link3.py:11:    trace_count: int  # Number of batched columns
src/harmos/lib/kun/relation_link3.py:12:    l_parameter: int  # = trace_count - 1 (curve degree)
src/harmos/lib/kun/relation_link3.py:18:    trace_count: int,
src/harmos/lib/kun/relation_link3.py:25:    l_parameter = trace_count - 1 (NOT domain_size - 1)
src/harmos/lib/kun/relation_link3.py:28:    l_parameter = trace_count - 1
src/harmos/lib/kun/relation_link3.py:30:        trace_count=trace_count,
src/harmos/lib/kun/density_processor.py:11:    trace_count: int      # Number of batched columns
src/harmos/lib/kun/density_processor.py:12:    l_parameter: int      # Must equal trace_count - 1
src/harmos/lib/kun/density_processor.py:20:    l_parameter == trace_count - 1
src/harmos/lib/kun/density_processor.py:25:    correct_l = handoff.trace_count - 1
src/harmos/lib/kun/density_processor.py:30:    if handoff.trace_count <= 0:
src/harmos/lib/kun/density_processor.py:42:    trace_count: int,
src/harmos/lib/kun/density_processor.py:49:    l_parameter = trace_count - 1 (NOT domain_size - 1)
src/harmos/lib/kun/density_processor.py:52:    l_parameter = trace_count - 1  # Correct semantics
src/harmos/lib/kun/density_processor.py:54:        trace_count=trace_count,
src/harmos/lib/kun/density_processor.py:62:        raise ValueError(f"Invalid L-parameter semantics: l={l_parameter} for T={trace_count}")
```

## Notes
- This is an initial evidence capture document; theorem-level semantic audit remains a follow-up milestone.
- Verify overlap boundaries with existing `tests/test_kun_fri_query_enforcement.py` machinery in next pass.

<!-- AUDIT-EVIDENCE-EXTENSION-2026-12-09-SESSION3 -->
## Evidence Extension (Session 3, live-captured)

_Every block below is verbatim command output captured immediately before this
append. Nothing is asserted that was not executed in the same run._

### Verifier definition count (incident-recovery proof)

    def verify_degree_binding occurrences: 1 (expected: 1)

### Module-to-test mapping (Links 7-9 surfaces)
--- fri_query ---
test_kun_fri_query_binding.py
test_kun_fri_query_enforcement.py
test_kun_fri_query_integration.py
--- merkle_auth ---
test_kun_merkle_auth.py
--- proof_agg ---
test_kun_proof_agg_integration.py
test_kun_proof_aggregation.py
--- batch_verify ---
test_kun_batch_verify_integration.py
test_kun_batch_verify_standalone.py

### Fresh placeholder/mock scan (audited modules only)
src/harmos/lib/kun/fri_query/query_binding.py:75:        # Generate placeholder values for demonstration
src/harmos/lib/kun/proof_agg/aggregator.py:111:            # Extract metadata (using dummy values for this example)
src/harmos/lib/kun/proof_agg/aggregator.py:235:            commitments=[b"dummy"] * commitment_count,
src/harmos/lib/kun/proof_agg/aggregator.py:236:            merkle_roots=[b"dummy"] * merkle_count,
src/harmos/lib/kun/proof_agg/aggregator.py:237:            query_data=b"dummy",
src/harmos/lib/kun/proof_agg/aggregator.py:238:            authentication_paths=b"dummy",
src/harmos/lib/kun/proof_agg/aggregator.py:239:            folding_challenges=[b"dummy"],
src/harmos/lib/kun/proof_agg/aggregator.py:240:            final_polynomials=[b"dummy"],

### Gate result (same run, verbatim tail)
69 passed, 3 warnings in 7.90s

### Citation ledger (all verified via git log in this run)

| Purpose | Commit |
|---|---|
| Bad verifier edit (superseded) | 598f7aa |
| Revert restoring verifier | 99303d4 |
| Warning-free test fix | 2128732 |
| Session-2 books recon | 0a5cf54 |
| Fiction bulk purge | dac30f9 |
| Fiction residue purge | 0bc8f44 |

### Scope note

This extension records observed evidence only. Theorem-level soundness claims
remain out of scope pending the sourced-theorem work tracked in
KUN-FRI-DEGREE-GATE.md and the advisor review open items (eps_C exponent,
rate/alpha tension, challenge-function discipline).
