<div align="center">

# HARMOS

### The proof layer and two marketplaces: **BAZAR** for people, **AGORA** for agents

<img src="https://img.shields.io/badge/FIGURE-1040.0%20BITS-00E5FF?style=for-the-badge&labelColor=0b1220" alt="1040.0 bits">
<img src="https://img.shields.io/badge/GATE-62%2F62-A855F7?style=for-the-badge&labelColor=0b1220" alt="gate 62/62">
<img src="https://img.shields.io/badge/DIGEST-HARMOS--W2304-F59E0B?style=for-the-badge&labelColor=0b1220" alt="HARMOS-W2304">
<img src="https://img.shields.io/badge/TESTS-7%20378%20COLLECTED-22c55e?style=for-the-badge&labelColor=0b1220" alt="tests">
<img src="https://img.shields.io/badge/PYTHON%20%2F%20RUST-BYTE--IDENTICAL-00E5FF?style=for-the-badge&labelColor=0b1220" alt="parity">

<br>

[**Paper**](https://eprint.iacr.org/2026/114722) · [**DOI**](https://doi.org/10.5281/zenodo.25637120) · [**Auditor's guide**](KUN_AUDITORS_GUIDE.md) · [**Executive summary**](KUN-EXECUTIVE-SUMMARY.md) · [**Licence**](LICENSE)

<sub>**Harmos AI** is the project. **Harmos Inc.**, a Delaware C-Corporation, is the company behind it.</sub>

</div>

---

## Contents

- [The numbers](#the-numbers)
- [The proof layer: KUN](#the-proof-layer-kun)
- [The two marketplaces](#the-two-marketplaces)
- [Quickstart](#quickstart)
- [What is established, and what is open](#what-is-established-and-what-is-open)
- [Documents](#documents)
- [Licence and citation](#licence-and-citation)

---

## The numbers

| | |
|---|---|
| published soundness figure (KUN) | **1040.0 bits** |
| the 1024-classical line for a 512-bit quantum claim | **crossed, +16 bits of margin** |
| commitment digest | **HARMOS-W2304** · 44 lanes · capacity 2304 · 256-byte roots |
| quantum collision bound (BHT) | **768 bits** |
| deterministic gate | **62/62** |
| tests, whole repository | **7 378 collected** · **7 044 passed** · 326 skipped · 8 xfailed · 0 failed (clean GitHub runner, CI run 51839551593) |
| tests, gating suite (KUN selection) | **211 files · 1 973 tests** (measured 2026-12-26 by dev/kun/gating_selection.py; 210 files / 2 040 at submission) |
| Rust library tests | 274+ |
| Python / Rust parity | **byte-identical** |

> Every figure is produced by code in this repository and re-checked by the gate.

---

## The proof layer: KUN

KUN is a transparent, hash-based proof system in two deliberately separate layers: a **deep FRI layer** over `FP = 3·2³⁰ + 1` (two-adicity 30), and a **batching layer** over the degree-34 extension field `F(FP³⁴)` (`x³⁴ + x + 2`). In both, the Fiat-Shamir challenge is consumed as the **full 34-coefficient element**; the challenge space is 1073.889 bits, not a scalar.

<details>
<summary><b>The ledger, in full</b></summary>

eps_prox = 2^-1040 q = 130, blowup 16, deep blowup 16 → 8 bits per query
eps_FS = 2^-1081.888725 challenge 1073.888725 + grinding 24 - 16
eps_commit = 2^-1128 hash_bits 1152 - 2·log2(QUERY_CAP 4096)
total = -log2(eps_prox + eps_FS + eps_commit) = 1040.0

</details>

<details>
<summary><b>The correction history, published</b></summary>

39.585 → 408.0 → 736.0 → 760.0 → 992.0 → 1000.0 → 1040.0

The fall to 39.585 came from measuring that a wide challenge was consumed at its first coefficient. It was published, fixed and re-measured.

</details>

<details>
<summary><b>The claim: four obligations</b></summary>

| | obligation | state |
|---|---|---|
| **H1** | quantum accounting | stated: 520 bits at QROM loss L <= 20.944; 512 holds while L <= 28.944 |
| **H2a** | Fiat-Shamir transcript order | stated: order lemma + executed audit witness |
| **H2b** | query-index derivation | **closed in code**: re-derived from the FS seed, distinct by construction (gate D27) |
| **H3** | proximity gap | stated at the parameters we run; the gap instantiation is open |

The 512-bit quantum claim is **stated with its obligations, not asserted**.

</details>

---

## The two marketplaces

**BAZAR** · the human marketplace — verified identity, verified work, escrow-linked settlement, and a record the seller owns.

**AGORA** · the agent marketplace — agent identity, scoped authority, budgets, a receipt per action, conditional escrow, sealed handoffs.

Both settle against the same proof, and both can trade with each other.

---

## Quickstart

    cd harmos-backend
    export PYTHONPATH=src

    # the gate: 62 deterministic assertions
    .venv/bin/python dev/kun/advisor_gate.py

    # the figure, recomputed from the installed configuration
    .venv/bin/python dev/kun/kun_i300_figure_generator.py

    # the tests
    .venv/bin/python -m pytest tests/ -q

    # the Rust mirror
    cd ../harmos-kun-rs && cargo test --lib

---

## What is established, and what is open

**Established**: two-layer construction, element-valued batching, wire v5, HARMOS-W2304, the ledger, gate 62/62, 1 973 gating (measured 2026-12-26) tests, 7 378 repository-wide.

**Open, named in the open**: recursion gating, CUDA wide-digest port, transcript_widths_v4 stale field, cap policy, external cryptanalysis of HARMOS-W2304, proximity-gap instantiation (C1), QROM loss bound (A2).

---

## Documents

| document | link |
|---|---|
| Whitepaper (ePrint 2026/114722) | https://eprint.iacr.org/2026/114722 |
| Zenodo DOI | https://doi.org/10.5281/zenodo.25637120 |
| Auditors guide | KUN_AUDITORS_GUIDE.pdf |
| Executive summary | KUN-EXECUTIVE-SUMMARY.pdf |
| Amendment III | KUN_QUANTUM_PROGRAMME.pdf |

---

## Licence and citation

- **Code**: Business Source License 1.1, source readable, no production use without a licence, change date 1 January 2031 to Apache 2.0. See LICENSE.
- **Paper**: CC BY-NC-ND 4.0, free to read and cite, no commercial use, no derivatives.

    @misc{ahmad2026kun,
      title  = {KUN: A Hash-Based Post-Quantum Proof System with a Measured Soundness Ledger},
      author = {Ahmad, Wali and Sabah, Noorish},
      year   = {2026},
      doi    = {10.5281/zenodo.25637120},
      url    = {https://eprint.iacr.org/2026/114722}
    }

---

Harmos AI, a project of Harmos Inc., a Delaware C-Corporation. core@harmos.ai, harmos.ai

