# Changelog

The published soundness figure, in the order it was measured. Every step is a commit; the
earlier number stays accessible.

    39.585 -> 408.0 -> 736.0 -> 760.0 -> 992.0 -> 1000.0 -> 1040.0

## Unreleased
- First commit with all three workflows green on a clean runner (`25a98a82`): CI (7 jobs),
  kun-gate (279 Rust lib tests + the KUN Python suite with differentials), seal-gate
  (4 shards + lint-rawsql).
- Rust KATs repinned for HARMOS-W2304: the four constants pinned at the W2048 flip
  (`a1ee5e3b`) were not repinned by the W2304 flip (`4cba99e9`). Parity shown byte for byte
  before the move, and the NOT-DERIVED ext34 record hand-verified (`4b2d7b87`).
- Fixed a Merkle divergence of the product, not of the tests: the Python fallback in
  `rust_bridge` still hashed with the retired RFC 6962 prefixes and `sha512(b"")` for the
  empty tree. It now delegates to `harmos.lib.merkle` (`b5cd423f`).
- `ci.yml` test job given what the suite always needed: Rust toolchain and
  `cargo build --bins`, `markdown-it-py`, the revocation bundle (`13a9c10e`).
  `markdown-it-py` declared in the dev extra and relocked, two packages added and nothing
  else moved (`c9eb95e0`).
- `seal-gate` sharded across four jobs instead of raising the cap a fourth time: 361 test
  files, 91/90/90/90, partition verified complete (`e4ccf99b`), with `markdown-it-py`
  installed there too (`25a98a82`).
- README test figure replaced by the measured clean-runner line: 7 044 passed, 326 skipped,
  8 xfailed, 0 failed (`11ffb3a0`). The earlier 7 323 passed was arithmetic, not a run.
- Stale text swept: the v4 transcript block and its test pinned to the retired W1536 sponge
  (`59c029cb`), six docstrings naming W1536 as the live digest (`4ddc084a`), the ceiling
  comment naming 682 (`28bf322d`), the W2304 record still saying NOT wired (`dce09b1c`).
- `VALIDATOR-ECONOMICS.md` row 118 marked with the known exception: the parked engine
  `services/fee_engine.py` still names the retired split (`3258b8dd`, `e9430ddf`).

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
