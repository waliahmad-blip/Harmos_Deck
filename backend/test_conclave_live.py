import asyncio
import sys
sys.path.insert(0, r"C:\Harmos AI\harmos-backend\src")

from harmos.services.conclave_service import conclave_pipeline, run_all_tests, get_pipeline_telemetry

async def main():
    print("Testing conclave pipeline...")
    results = await run_all_tests(db=None)
    for r in results:
        status_symbol = "PASS" if r["passed"] else "FAIL"
        print(f"[{status_symbol}] {r['id']}: {r['name']} -> {r['actual']} (Score: {r['score']}, Latency: {r['latency_ms']}ms)")

    print("\nTelemetry Summary:")
    telem = get_pipeline_telemetry()
    print("Total evaluations:", telem["evaluations_total"])
    print("Approval rate:", telem["approval_rate_pct"], "%")
    print("Merkle root:", telem["merkle_root"][:24], "...")
    print("Active signatures:", telem["signatures_loaded"])

if __name__ == "__main__":
    asyncio.run(main())
