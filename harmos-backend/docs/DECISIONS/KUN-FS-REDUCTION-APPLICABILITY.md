# KUN A3 — FS reduction applicability register

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

Advisor sha512 before A3 landing: `8b5783acb262caee2a18c611cd31525850b9041364edcd4391e4b805a2bbae60b344e4f7f8f584d84ae81f0757b3be206ac26dd67f9b665b5492723011897ffc`.

## Status

This register records hypotheses and evidence gaps. It is not a proof.

It does not prove a CMS19-style theorem applies to KUN.
It does not establish a noninteractive forgery probability.
It does not establish quantum work.
It does not start a Q300 profile.

NO_I300_END_TO_END_FIGURE_ESTABLISHED

Every future figure must cite verifier version and security game.
Never average or max-pick across V-A/V-B/V-C/V-D.

No production Q300 hash is selected. The reviewed wide-state hash candidate remains open.
Q300 red gates remain open. No red gate is flipped.

## Applicability matrix

| Hypothesis | Current KUN evidence | Verdict | Required work |
|---|---|---|---|
| Public-coin interactive protocol | `kun/batch/rho` and `kun/batch/alpha` challenge sites are recorded. | NOT ESTABLISHED | Prove every verifier message is public-coin and specify round boundaries. |
| Exact transcript order | M5 serialized transcript and recursion statement order are recorded. | RECORDED | Prove that recorded bytes are the entire adversary-visible transcript. |
| Round-by-round soundness | Link-4 sourced bounds and K6-B1 batching terms exist. | NOT ESTABLISHED | Prove a round-by-round soundness theorem for this verifier. |
| No adaptive commitments | Batched proof uses root0, per-query chain roots, final root, and statement hashes. | NOT ESTABLISHED | Analyze adaptive root selection and state restoration. |
| FS oracle model | Production FS challenges are SHA-512 128-bit draws mod P. | ENGINEERING RECORD | State ROM, QROM, or concrete-hash model explicitly. |
| State restoration | Recursion certificates bind statement hashes and idx0. | NOT ESTABLISHED | Prove state-restoration resistance or use a theorem that handles it. |
| Quantum reduction | A2 benchmark exists; no quantum reduction is written. | NOT ESTABLISHED | Specify quantum query model and prove a quantum FS reduction if required. |
| Noninteractive forgery probability | Three-quantities ledger says not established. | NOT ESTABLISHED | Publish only after exact transcript + reduction + version + game. |

## Hard boundary

Benchmarks do not prove soundness.
Green tests do not prove quantum work or noninteractive security.
A figure without verifier version and security game does not exist.
Never average or max-pick across V-A/V-B/V-C/V-D.

## M3 hard gate

Every future landing block must call dev/kun/fanin_gate.py with --check and
record the computed fan-in graph it used.

## Q300

Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`
