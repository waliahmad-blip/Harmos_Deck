# Changelog

The published soundness figure, in the order it was measured. Every step is a commit; the
earlier number stays accessible.

    39.585 -> 408.0 -> 736.0 -> 760.0 -> 992.0 -> 1000.0 -> 1040.0

## Unreleased

- README rewritten to the current state (1040.0, HARMOS-W2304, gate 62/62, 7,378 tests).
- `.gitignore` (python/rust/node artefacts, runtime state, env and key files).
- LICENSE (BSL 1.1), CITATION.cff, SECURITY.md, CONTRIBUTING.md, .gitattributes.

## 1040.0 — 2026-12-25

- HARMOS-W2304: 44 lanes, capacity 2304, rotation by 13, order 44, avalanche 50.8%
  (`1fdd2068`, Rust mirror `c8880cee`, flip `4cba99e9`).
- Deterministic distinct query sampling closes the second obligation of the
  Fiat-Shamir/sampling pair (`5b39d151`), asserted by gate check D27 (`6b9945ba`).
- Statement commitment routed to the lifted root; `_tamper` no longer swallows
  exceptions (`ebda6a6f`).
- Figure 1000.0 -> **1040.0**; gate 62/62; 7,378 tests collected, 7,320 passed, 0 failed.

## 1000.0 — 2026-12-24

- QUERY_CAP = 4096 enforced in three Python and three Rust verifiers; the commitment term
  becomes hash_bits - 2*log2(4096) (`7d1a54ab`).
- Figure 992.0 -> 1000.0.

## 992.0 — 2026-12-23

- L7: num_queries 95 -> 130; the commitment term binds (`28dcd2d0`).

## 760.0, 736.0, 408.0, 39.585

- 760.0: digest flipped to HARMOS-W2048, hash_bits 1024 (`85b227e1`).
- 736.0: L6, num_queries 51 -> 95 (`174caf84`).
- 408.0: the deep and batched layers lifted to the full element alphabet (`55dce08c`, `fb8626f6`).
- 39.585: the correction downward, after measuring that the fold consumed the challenge
  at coefficient 0 (`f6a0da82`).

## Licence

Business Source License 1.1; change date 1 January 2031, Change License Apache 2.0.
