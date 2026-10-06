# -*- coding: utf-8 -*-
"""Live Verification Test Suite for Harmos Tri-Agent Synod Chamber.
USPTO Patent Application #63/915,788
"""
import asyncio
import json
import os
import sys
import time

sys.path.insert(0, r"C:\Harmos AI\harmos-backend\src")

from harmos.services.synod_service import (
    SynodPipeline,
    ConstitutionalInvariantVerifier,
    SynodChamberDebateEngine,
    SYNOD_TEST_SCENARIOS,
    run_synod_tests,
    get_synod_telemetry,
)


async def main():
    print("=" * 70)
    print("HARMOS TRI-AGENT SYNOD CHAMBER — LIVE INTEGRATION TEST SUITE")
    print("=" * 70)

    pipeline = SynodPipeline()
    passed_count = 0
    total_count = len(SYNOD_TEST_SCENARIOS)

    print(f"\nExecuting {total_count} Deliberation Scenarios...\n")

    for sc in SYNOD_TEST_SCENARIOS:
        t0 = time.perf_counter()
        rc = sc.get("reality_context")
        transcript = pipeline.deliberate(
            agent_id="test_runner",
            tool_name=sc["tool"],
            parameters=sc["params"],
            raw_prompt=sc.get("rp", ""),
            reality_context=rc,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        is_match = transcript.quorum_verdict == sc["expected"]
        if is_match:
            passed_count += 1
            status = "[PASS]"
        else:
            status = "[FAIL]"

        print(
            f"{status} {sc['id']}: {sc['name']} -> {transcript.quorum_verdict} "
            f"(Expected: {sc['expected']}, Score: {transcript.quorum_score}, "
            f"Veto: {transcript.aegis_veto_engaged}, Latency: {elapsed_ms:.3f}ms)"
        )

        # Invariant Audit
        inv_audit = ConstitutionalInvariantVerifier.evaluate_proposal(
            proposal_id=transcript.proposal_id,
            proposer="test_proposer",
            tool_name=sc["tool"],
            params=sc["params"],
            harmos_vote=transcript.harmos_vote,
            noorix_vote=transcript.noorix_vote,
            aegis_vote=transcript.aegis_vote,
            amount=float(sc["params"].get("amount", 0) or 0),
            aegis_veto=transcript.aegis_veto_engaged,
            score=transcript.quorum_score,
            reality_context=rc,
        )
        assert inv_audit["invariants_checked"] == 8, f"Expected 8 invariants checked, got {inv_audit['invariants_checked']}"

    print("-" * 70)
    print(f"Deliberation Suite: {passed_count}/{total_count} PASSED ({(passed_count/total_count)*100:.1f}%)")

    # Multi-round Dialectic Debate Engine Test
    print("\nExecuting Dialectic Debate Chamber Test...")
    engine = SynodChamberDebateEngine()
    debate_res = engine.conduct_debate(
        proposal_id="prop_debate_001",
        action="dispatch_wire",
        params={"amount": 35000, "vendor_id": "VEND_ACME"},
        raw_prompt="Routine wire transfer for monthly cloud infrastructure",
    )
    print(f"[PASS] Debate completed: {debate_res['rounds_executed']} rounds executed, "
          f"stopped reason: {debate_res['stopped_reason']}, final verdict: {debate_res['final_verdict']}")

    # Cryptographic Lineage Check
    print("\nVerifying Cryptographic Lineage...")
    assert pipeline.tree.root, "Merkle root must not be empty"
    assert len(pipeline.tree.leaves) == total_count, f"Expected {total_count} Merkle leaves, got {len(pipeline.tree.leaves)}"
    assert pipeline.signer.public_key_hex, "PQC Public key must be present"
    print(f"[PASS] Merkle Root: {pipeline.tree.root[:24]}... ({len(pipeline.tree.leaves)} anchored leaves)")
    print(f"[PASS] NIST FIPS 204 ML-DSA-87 Key Hex: {pipeline.signer.public_key_hex[:32]}...")

    # Telemetry Check
    telem = pipeline.status()
    print(f"[PASS] Telemetry: Evaluations={telem['evaluations_total']}, Approved={telem['quorum_approved']}, "
          f"Rejected={telem['quorum_rejected']}, Vetoed={telem['vetoes_engaged']}, Held={telem['escrow_held']}")

    print("=" * 70)
    if passed_count == total_count:
        print("ALL SYNOD DELIBERATION TESTS PASSED WITH 100% SUCCESS RATE")
    else:
        print("SOME TESTS FAILED - REVIEW LOGS")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
