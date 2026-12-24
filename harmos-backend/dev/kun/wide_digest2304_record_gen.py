"""HARMOS-W2304 record: shape, KAT, lane order, avalanche, throughput (measured)."""
import json, time
from pathlib import Path
from harmos.lib.kun import wide_digest2304 as W

BASE = Path(__file__).resolve().parents[2] / "dev" / "kun"
REC = BASE / "wide_digest2304_record.json"

rec = W.security_record()
base = W.hash2304(b"kat-vector-000", b"test")
alt = W.hash2304(b"kat-vector-001", b"test")
rec["avalanche_bits"] = sum(bin(x ^ y).count("1") for x, y in zip(base, alt))
rec["avalanche_total_bits"] = 2048
rec["avalanche_percent"] = round(100.0 * rec["avalanche_bits"] / 2048, 1)
t0 = time.time(); n = 2000
for _ in range(n):
    W.hash2304(b"x" * 136, b"bench")
rec["throughput_hashes_per_s"] = round(n / (time.time() - t0), 1)
rec["record"] = "generated, never typed"
REC.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print("W2304_RECORD_WRITTEN", rec["hash_id"], "avalanche=%.1f%%" % rec["avalanche_percent"],
      "order=%s" % rec["lane_diffusion_order"])
