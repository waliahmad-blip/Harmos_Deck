#!/usr/bin/env python3
"""KUN A2 — nonrecursive 1,024-bit Merkle digest benchmark.

This module is a measurement artifact. It does not select a production Q300
hash, does not define a challenge role, and does not establish an end-to-end
I300 figure.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from typing import Sequence

WIDE_DOMAIN_A = b"KUN-WIDE-DIGEST-A-V1"
WIDE_DOMAIN_B = b"KUN-WIDE-DIGEST-B-V1"
WIDE_LEAF_DOMAIN = b"KUN-WIDE-LEAF-V1"
DIGEST_BITS = 1024
DIGEST_BYTES = DIGEST_BITS // 8

def _h(*parts: bytes) -> bytes:
    return hashlib.sha512(b"".join(parts)).digest()

def wide_digest(msg: bytes) -> bytes:
    """Return a 1,024-bit domain-separated digest from two SHA-512 calls."""
    a = _h(WIDE_DOMAIN_A, msg)
    b = _h(WIDE_DOMAIN_B, msg, a)
    return a + b

def leaf_wide(i: int) -> bytes:
    return wide_digest(WIDE_LEAF_DOMAIN + int(i).to_bytes(4, "big"))

def parent_wide(left: bytes, right: bytes) -> bytes:
    return wide_digest(left + right)

def merkle_root(n: int) -> bytes:
    """Build a nonrecursive Merkle root with odd-node promotion."""
    if n < 1:
        raise ValueError("leaf count must be positive")
    if n > (1 << 24):
        raise ValueError("leaf count too large for benchmark")
    cur = [leaf_wide(i) for i in range(n)]
    while len(cur) > 1:
        nxt = []
        i = 0
        while i + 1 < len(cur):
            nxt.append(parent_wide(cur[i], cur[i + 1]))
            i += 2
        if len(cur) % 2 == 1:
            nxt.append(cur[-1])
        cur = nxt
    return cur[0]

def benchmark(n: int, repetitions: int) -> dict:
    if repetitions < 1:
        raise ValueError("repetitions must be positive")
    samples: list[int] = []
    root = b""
    for _ in range(repetitions):
        start = time.perf_counter_ns()
        root = merkle_root(n)
        end = time.perf_counter_ns()
        samples.append(end - start)
    min_ns = min(samples)
    max_ns = max(samples)
    avg_ns = sum(samples) // len(samples)
    leaves_per_sec = (n * 1_000_000_000) // avg_ns if avg_ns else 0
    return {
        "n": n,
        "digest_bits": DIGEST_BITS,
        "repetitions": repetitions,
        "samples_ns": samples,
        "min_ns": min_ns,
        "max_ns": max_ns,
        "avg_ns": avg_ns,
        "leaves_per_sec": leaves_per_sec,
        "root": root.hex(),
    }

def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KUN A2 wide-digest benchmark")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_root = sub.add_parser("root")
    p_root.add_argument("n", type=int)
    p_bench = sub.add_parser("bench")
    p_bench.add_argument("n", type=int)
    p_bench.add_argument("repetitions", type=int)
    args = parser.parse_args(argv)
    if args.cmd == "root":
        print(merkle_root(args.n).hex())
        return 0
    if args.cmd == "bench":
        print(json.dumps(benchmark(args.n, args.repetitions), sort_keys=True))
        return 0
    return 2

if __name__ == "__main__":
    raise SystemExit(main())
