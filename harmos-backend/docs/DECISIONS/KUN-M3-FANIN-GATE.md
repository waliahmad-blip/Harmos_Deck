# KUN M3 — fan-in graph hard gate

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

Advisor sha512 before M3 landing: `c8663003eb78dedec7dceac9fa29286a39e55393efbdbd266f9c3a6c14728d1a7154a43199e49e9dfc8d33889e7240b32a0e21ecdf86688b171115a32b7fe536`.

## Status

M3 fan-in graph hard gate landed. A new tool computes affected tests from
touched source, test, docs, and Rust paths. Future landing blocks must print
the computed graph and fail if any affected test is omitted.

NO_I300_END_TO_END_FIGURE_ESTABLISHED

Every future figure must cite verifier version and security game.
Never average or max-pick across V-A/V-B/V-C/V-D.

No production Q300 hash is selected. The reviewed wide-state hash candidate remains open.
Q300 red gates remain open. No red gate is flipped.

This is an engineering correctness gate. It does not start a Q300 profile,
does not select a production Q300 hash, does not prove quantum work, and does
not establish an end-to-end I300 or Q300 figure.

## Tool

* `dev/kun/fanin_gate.py`
* `tests/test_kun_fanin_gate.py`
* `dev/kun/challenge_registry.json` remains the challenge-site registry from M1.
* `docs/collab/challenge_sites_inventory.json` is regenerated from live source after M3.

## Usage

Print the computed fan-in graph:
.venv/bin/python dev/kun/fanin_gate.py --touched src/harmos/lib/kun/batched.py --print-fanin

Verify a supplied scoped test list:
.venv/bin/python dev/kun/fanin_gate.py --touched src/harmos/lib/kun/batched.py --tests tests/test_kun_b3_batched.py tests/test_kun_b3_recursion.py --check --json

The command exits nonzero if any computed fan-in test is missing.

## Hard rule

No future landing block may use a hand-written scoped test list unless it also
prints and verifies the computed fan-in graph. Every future landing block must
call `dev/kun/fanin_gate.py` with `--check` and record the graph it used.

Known live/external tests remain explicitly excluded from deterministic unit
gates and are not included in computed fan-in sets.

## Q300

Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`


Exact phrase: Every future landing block must call dev/kun/fanin_gate.py with --check and record the graph it used.
