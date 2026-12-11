# KUN A2 — 1,024-bit wide-digest benchmark

Canonical logic source:
`docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

Advisor sha512 at A2 landing: `67beba7fdbce3efd1c253341b0d439923a5f7c85f0d18bdaea77558992ac702f60da8eb2d7ab4ec47b91d476f2d70dbe432fe41ee03dfd953e5496178227e12d`.

## Status

A nonrecursive 1,024-bit Merkle digest benchmark has landed in Python and
Rust with byte-identical roots. This is a measurement artifact only.

No production Q300 hash is selected. The reviewed wide-state hash candidate remains open. Q300 red gates remain open. No red gate is flipped.

E3 remains blocked with status `NO_I300_END_TO_END_FIGURE_ESTABLISHED`.
This benchmark does not establish an end-to-end I300 figure.

## Construction

The benchmark digest is a 1,024-bit output built from two SHA-512 calls:

* first digest uses domain tag `KUN-WIDE-DIGEST-A-V1`;
* second digest uses domain tag `KUN-WIDE-DIGEST-B-V1`, the message, and the
  first digest;
* output is the 128-byte concatenation of both digests.

Merkle leaves use domain tag `KUN-WIDE-LEAF-V1` and a four-byte big-endian
leaf index. Internal nodes hash the 256-byte concatenation of two child
digests. Odd-node promotion carries the final child unchanged.

This construction is for benchmarking only. It is not a reviewed wide-state
hash candidate and is not a production commitment primitive.

## Commands

Python root:
.venv/bin/python dev/kun/kun_wide_digest_benchmark.py root 1024

Python benchmark:
.venv/bin/python dev/kun/kun_wide_digest_benchmark.py bench 1024 3

Rust root:
../harmos-kun-rs/target/debug/kun_wide_digest_benchmark root 1024

Rust benchmark:
../harmos-kun-rs/target/debug/kun_wide_digest_benchmark bench 1024 3

## Version discipline

Every future figure must cite verifier version and security game. Never
average or max-pick across V-A/V-B/V-C/V-D.

## Q300

Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`

<!-- Q300-CLOSEOUT-A2-BEGIN -->
## Q300 closeout relation

This benchmark is evidence for the wide-digest measurement row. It is not a
production hash selection. The reviewed wide-state hash candidate remains open.
Q300 red gates remain open. No red gate is flipped.
<!-- Q300-CLOSEOUT-A2-END -->
