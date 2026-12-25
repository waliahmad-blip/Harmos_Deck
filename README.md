# HARMOS

**A proof layer and two marketplaces: BAZAR for people, AGORA for agents.**

**Harmos AI** is the project. **Harmos Inc.**, a Delaware C-Corporation, is the company behind it.

Lahore, Pakistan / Delaware, USA · harmos.ai · core@harmos.ai

---

**DOI:** https://doi.org/10.5281/zenodo.25637120

## The numbers

| | |
|---|---|
| published soundness figure (KUN) | **1040.0 bits** (measured, machine-checked) |
| the 1024-classical line for a 512-bit quantum claim | **crossed, +16 bits of margin** |
| commitment digest | **HARMOS-W2304** — 44 lanes, capacity 2304, 256-byte roots |
| quantum collision bound (BHT) | 768 bits |
| deterministic gate | **62/62** |
| tests, whole repository | 7,378 collected; 7,323 passed, 46 skipped, 8 xfailed, 1 deselected (documented CUDA) |
| tests, gating suite (KUN selection) | 210 files, 2,040 tests |
| Rust library tests | 274+ |
| Python / Rust parity | byte-identical |

Every figure is produced by code in this repository and re-checked by the gate. Nothing is
typed by hand. See `docs/KUN_AUDITORS_GUIDE.md` for claim to file:line to command.

## The proof layer: KUN

KUN is a transparent, hash-based proof system in two deliberate layers:

- **deep FRI layer** over `FP = 3 * 2^30 + 1` (two-adicity 30), DEEP-QIR, s = 16;
- **batching layer** over the degree-34 extension field `F(FP^34)` (`x^34 + x + 2`), the
  challenge consumed as the **full 34-coefficient element** (1073.889-bit challenge space),
  not as a single scalar.

The ledger is one number from three terms, recomputed from the installed configuration:

    eps_prox   = 2^-1040          (q = 130, blowup 16, deep blowup 16)
    eps_FS     = 2^-1081.888725   (challenge 1073.888725 + grinding 24 - 16)
    eps_commit = 2^-1128          (hash_bits 1152 - 2*log2(QUERY_CAP 4096))
    total      = -log2(eps_prox + eps_FS + eps_commit) = 1040.0

The 512-bit quantum claim is **stated with its four obligations**, not asserted:
H1 quantum accounting (stated), H2a transcript order (stated), H2b query-index derivation
(**closed in code**), H3 proximity gap (stated; the gap instantiation is open).

## The two marketplaces

- **BAZAR** — the human marketplace: verified identity, verified work, escrow-linked
  settlement, a record the seller owns.
- **AGORA** — the agent marketplace: agent identity, scoped authority, budgets, a receipt per
  action, conditional escrow, sealed handoffs.

Both settle against the same proof and both can trade with each other.

## Repository layout

    harmos-backend/     Python reference: KUN (fri.py, batched_v4*.py, wide_digest*.py, kun_digest.py),
                        gate (dev/kun/advisor_gate.py), record generators, API, services, tests
    harmos-kun-rs/      Rust mirror: byte-exact parity with the Python primitive
    harmos-kun-cuda/    CUDA kernel (R4-era; a wide-digest port is open)
    harmos-kun-go/      Go differential helpers
    harmos-frontend-v2/ Svelte 5 interface
    harmos-presenter/   voice/presenter service
    docs/               decision records and references

## Quickstart

    cd harmos-backend
    cp ~/harmos_ci_env.master.sh /tmp/harmos_ci_env.sh && chmod 600 /tmp/harmos_ci_env.sh
    set -a; . /tmp/harmos_ci_env.sh; set +a
    export USE_SQLITE=true SQLITE_PATH=/tmp/harmos_$(date +%s).db PYTHONPATH=src

    # the gate: 62 deterministic assertions
    .venv/bin/python dev/kun/advisor_gate.py            # ADVISOR GATE: 62/62 checks passed

    # the figure, recomputed from the installed configuration
    .venv/bin/python dev/kun/kun_i300_figure_generator.py

    # the tests
    .venv/bin/python -m pytest tests/ -q --deselect tests/test_kun_merkle_chain_matrix.py::test_fri_cuda_cpu_byte_match

    # the Rust mirror
    cd ../harmos-kun-rs && cargo test --lib

## Testing

- **KUN selection** (210 files, 2,040 tests) is the suite that gates the proof system.
- **Whole repository**: 7,378 collected. One test is deselected and documented: a CUDA kernel
  that predates the wide digest (128-byte leaves).
- Parity between Python and Rust is required, never skipped: a missing Rust binary is a failure.

## What is established, and what is open

Established: the two-layer construction; element-valued batching and wire v5; HARMOS-W2304
with measured avalanche (50.8%) and lane-map order 44; the ledger and its history; the gate.

Open, named in the open:

1. recursion gating (witness builder indexes v4 values as base-field ints);
2. the CUDA kernel is R4-only;
3. `tests/test_kun_transcript_widths_v4.py` reads a stale `root_bytes == 192` field;
4. cap policy: `QUERY_CAP = 4096` is global;
5. `services/fee_engine.py` still implements a retired revenue split;
6. external cryptanalysis of HARMOS-W2304 has not been done;
7. C1: the Reed-Solomon proximity-gap instantiation at our parameters is unwritten;
8. A2: the quantum-random-oracle loss bound is assumed (L <= 28.944) or must be insured.

## Documents

- Zenodo record (DOI): https://doi.org/10.5281/zenodo.25637120

- `KUN-Whitepaper-Wali-Ahmad.md` (pdf/docx) — the paper
- `KUN-EXECUTIVE-SUMMARY.md` — two pages
- `KUN_AUDITORS_GUIDE.md` — how to check every figure
- `docs/DECISIONS/` — decision records

## Licence and citation

Licence: see `LICENSE`. Citation: see `CITATION.cff`.

## Contact

core@harmos.ai · harmos.ai
