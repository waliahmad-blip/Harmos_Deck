# HARMOS backend

The Python reference implementation of HARMOS:

- the **KUN** proof system (`src/harmos/lib/kun/`),
- the deterministic gate of 62 assertions (`dev/kun/advisor_gate.py`),
- the record generators that rebuild every published figure (`dev/kun/`),
- the API and services.

## Quick start

    export PYTHONPATH=src

    # the gate: 62 deterministic checks
    .venv/bin/python dev/kun/advisor_gate.py

    # the published figure, recomputed from the installed configuration
    .venv/bin/python dev/kun/kun_i300_figure_generator.py

    # the tests
    .venv/bin/python -m pytest tests/ -q

See the repository root for the project overview, the licence and the citation.
