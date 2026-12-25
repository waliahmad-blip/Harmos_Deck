# Contributing

Three rules hold this repository together. A change that breaks one of them is rejected
even if every test passes.

## 1. Never weaken a test

A test that fails is a claim about the code, not a problem with the test. If a check must
move because the truth moved, the new value goes in with the reason in the same commit
message. Deleting or loosening an assertion to make a build green is not a contribution.

## 2. A pin moves only with evidence

When a pinned number changes, the commit message says what it was, what it is, and what
was measured to move it. `git log -p` is the audit trail; a pin without its evidence is
an edit without a source.

## 3. No figure is typed by hand

Every published number is produced by a generator and re-checked by the gate:

    .venv/bin/python dev/kun/kun_i300_figure_generator.py
    .venv/bin/python dev/kun/gen_frozen_records.py           # verify
    .venv/bin/python dev/kun/gen_frozen_records.py --write   # regenerate
    .venv/bin/python dev/kun/advisor_gate.py                 # 62/62

If a number appears in a record, a paper or a README, it came from one of those commands.

## Practical notes

- Run the gate before any push: `.venv/bin/python dev/kun/advisor_gate.py` (62/62).
- Run the suite: `.venv/bin/python -m pytest tests/ -q` (one test is deselected by design:
  a CUDA kernel that predates the wide digest).
- Rust changes are mirrored in Python and vice versa; parity is required, never skipped.
- Licence: see `LICENSE`. Contributions are accepted under the same terms.
