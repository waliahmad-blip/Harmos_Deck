"""HARMOS-W2304 record: shape, KAT, lane order, avalanche (measured), throughput.

Avalanche is measured by flipping ONE bit inside ONE message. The previous version compared
two different messages ("kat-vector-000" against "kat-vector-001") and divided by a hardcoded
2048 from the four-squeeze era, which reported 62.2% for a sponge whose per-block avalanche is
50%. The denominator is now W.OUT_BYTES * 8, computed, never typed.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from harmos.lib.kun import wide_digest2304 as W

BASE = Path(__file__).resolve().parents[2] / "dev" / "kun"
REC = BASE / "wide_digest2304_record.json"


def avalanche_single_bit(msg: bytes, bit: int, domain: bytes) -> int:
    """Differing bits between hash(msg) and hash(msg with bit flipped)."""
    a = W.hash2304(msg, domain)
    m = bytearray(msg)
    m[bit // 8] ^= 1 << (bit % 8)
    b = W.hash2304(bytes(m), domain)
    return sum(bin(x ^ y).count("1") for x, y in zip(a, b))


def main() -> int:
    rec = W.security_record()
    total_bits = W.OUT_BYTES * 8
    samples = []
    for msg in (b"kat-vector-000", b"kat-vector-001", b"kat-vector-002", b"kat-vector-003"):
        samples.append(avalanche_single_bit(msg, 0, b"test"))
    long_msg = b"kat-vector-" + b"K" * 256
    for bit in (7, 64, 128, 1024):
        samples.append(avalanche_single_bit(long_msg, bit, b"test"))
    mean_bits = sum(samples) / len(samples)
    rec["avalanche_samples"] = len(samples)
    rec["avalanche_bits"] = int(round(mean_bits))
    rec["avalanche_total_bits"] = total_bits
    rec["avalanche_percent"] = round(100.0 * mean_bits / total_bits, 1)
    rec["avalanche_method"] = "single bit flipped in the same message, mean over samples"
    t0 = time.time()
    n = 2000
    for _ in range(n):
        W.hash2304(b"x" * 136, b"bench")
    rec["throughput_hashes_per_s"] = round(n / (time.time() - t0), 1)
    rec["record"] = "generated, never typed"
    tmp = REC.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(REC)
    print("W2304_RECORD_WRITTEN", rec["hash_id"],
          "avalanche=%.1f%%" % rec["avalanche_percent"],
          "samples=%d" % rec["avalanche_samples"],
          "total_bits=%d" % rec["avalanche_total_bits"],
          "order=%s" % rec["lane_diffusion_order"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
