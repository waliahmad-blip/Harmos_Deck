"""Generate dev/kun/wide_digest2048_record.json from the LIVE HARMOS-W2048."""
import json
import pathlib
import time

BACKEND = pathlib.Path("/data/Omen/AI_Projects/Harmos AI/harmos-backend")
REC = BACKEND / "dev" / "kun" / "wide_digest2048_record.json"


def build():
    from harmos.lib.kun import wide_digest2048 as W
    rec = W.security_record()
    n = 200
    data = bytes((i * 7) % 256 for i in range(136))
    t0 = time.perf_counter()
    for _ in range(n):
        W.hash2048(data, b"bench")
    dt = time.perf_counter() - t0
    rec["speed_python"] = {
        "hashes_of_136_bytes": n,
        "seconds": round(dt, 4),
        "hashes_per_second": round(n / dt, 1),
        "us_per_hash": round(dt / n * 1e6, 1),
    }
    a = W.hash2048(b"hello", b"leaf")
    b = W.hash2048(b"hellp", b"leaf")
    av = sum(bin(x ^ y).count("1") for x, y in zip(a, b))
    rec["measured_avalanche_bits"] = av
    rec["measured_avalanche_of"] = len(a) * 8
    assert rec["capacity_bits"] == 2048
    assert rec["quantum_collision_bits_bht"] == 682
    assert rec["margin_bits"] == 170
    assert rec["lane_diffusion_is_bijection"] is True
    assert rec["lane_diffusion_order"] >= W.ROUNDS, rec["lane_diffusion_order"]
    assert len(rec["kat"]["abc_domain_kat"]) == 512
    assert av > 900, av
    return rec


rec = build()
REC.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
print("W2048_RECORD_WRITTEN quantum=%d classical=%d margin=%d perm_order=%d avalanche=%d/%d speed=%.1f h/s"
      % (rec["quantum_collision_bits_bht"], rec["classical_collision_bits"],
         rec["margin_bits"], rec["lane_diffusion_order"],
         rec["measured_avalanche_bits"], rec["measured_avalanche_of"],
         rec["speed_python"]["hashes_per_second"]))
