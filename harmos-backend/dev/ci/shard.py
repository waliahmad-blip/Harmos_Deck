#!/usr/bin/env python3
"""Deterministic sharding of the test suite across CI jobs.

Usage:
    python dev/ci/shard.py <index> <count>    print the file list for one shard
    python dev/ci/shard.py --check <count>    verify the partition is complete

Partition is by sorted test file name, round-robin, so it is stable across
runs and platforms. Nothing is excluded: the union of all shards is every
file under tests/ matching test_*.py.
"""
from __future__ import annotations

import sys
from pathlib import Path


def test_files() -> list[str]:
    backend = Path(__file__).resolve().parents[2]
    root = backend / "tests"
    files = sorted(root.glob("test_*.py"))
    if not files:
        raise SystemExit("no test files found under %s" % root)
    return [str(p.relative_to(backend)) for p in files]


def main(argv: list[str]) -> int:
    files = test_files()
    if len(argv) == 3 and argv[1] == "--check":
        n = int(argv[2])
        shards: list[list[str]] = [[] for _ in range(n)]
        for i, f in enumerate(files):
            shards[i % n].append(f)
        union = sorted(x for s in shards for x in s)
        print("files=%d shards=%d per-shard=%s" % (len(files), n, [len(s) for s in shards]))
        if union != files:
            print("PARTITION INCOMPLETE", file=sys.stderr)
            return 1
        print("partition complete")
        return 0
    if len(argv) == 3:
        i, n = int(argv[1]), int(argv[2])
        if not (0 <= i < n):
            print("shard index out of range", file=sys.stderr)
            return 2
        print(" ".join(f for k, f in enumerate(files) if k % n == i))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
