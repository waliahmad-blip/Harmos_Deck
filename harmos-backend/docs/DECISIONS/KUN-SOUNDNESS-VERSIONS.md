# KUN Soundness Claims — Versioned Ledger

_Generated 2026-12-09. Answers the advisor's historical-soundness demand:
every figure versioned as a separate claim, with the verifier version and
security game each was meant to describe. Figures are never averaged and
never max-picked across versions._

**Standing rule:** any future soundness figure MUST cite its version
letter, verifier identity, and security game — or it does not exist.

---

## V-A — the 124.83-bit era (superseded)

| Field | Value |
|---|---|
| Figure | 124.83 bits, later revised by a reported 17-bit correction |
| Verifier version | pre-canonical KUN-PQ prototype (before TAG_STMT v1 discipline) |
| Security game | informal interactive sketch — never precisely stated |
| Source | HANDOFF lines 2753–5285 (recorded); KUN-SOUNDNESS-LEDGER.md §history |
| Status | **SUPERSEDED** — retained as history only. Never averaged with V-B/V-C. |

## V-B — the four-term ledger era (active term structure)

| Field | Value |
|---|---|
| Figure | ~131.x bits at the deployed config (33 queries, 24 grinding bits, 16-bit deduction); composite strictly below the old estimator's 224 ceiling |
| Verifier version | KUN-PQ-v1 lineage; TAG_STMT = `kun/recur/stmt/v1` |
| Security game | interactive, FS-oracle model; per-term union-bound composition (ε_prox + ε_FS/2^g + ε_commit) |
| Source | KUN-SOUNDNESS-LEDGER.md (2026-12-05); estimator regression rows (149.678 / 150.415 / 200.830) retained as regression tests only |
| Status | **ACTIVE term structure** — the end-to-end number is explicitly NOT claimed by the ledger itself |

## V-C — the BCI+20 modern-theorem era (calibrated)

| Field | Value |
|---|---|
| Figure | per-row: 287.10 (76q, α=7/96), 302.21 (s=80), 301.2 (m≥20, α=41/640); eps_C = 2^-137 (paper example); 3.776 bits/query at ρ=1/16; degree-11 headroom ~2^-324.88 per-check |
| Verifier version | KUN-I300-EXP profile (i300_exp_verifier.py, K6 chain) |
| Security game | interactive, BCI+20 / ethSTARK Thm 3 model — trades query count for field width |
| Source | HANDOFF turns 33/34; KUN-EPS-C-EXPONENT.md; KUN-RATE-ALPHA-TENSION.md |
| Status | **CALIBRATED + SWEPT** — end-to-end I300 assembly open; eps_C formula-form page-image check advisor-flagged |

## V-D — the R1-full verifier strengthening (no new claim)

| Field | Value |
|---|---|
| Figure | none — this version strengthens the verifier, it mints no number |
| Verifier version | TAG_STMT v1 canonical EXTENDED (final_size leading field; Rust parity 20/20) |
| Security game | inherits V-B/V-C games; adds statement-carried final_size equality binding |
| Source | 5c36166 / 3f418cd (2026-12-09) |
| Status | **STRENGTHENING ONLY** — all future figures ride this verifier |

---

## The three quantities (advisor demand: publish separately)

| # | Quantity | Status | Evidence |
|---|---|---|---|
| 1 | **Interactive statistical soundness** (false acceptance under the FS-oracle model) | 🟡 TERM STRUCTURE BANKED — V-B decomposition + V-C calibrated rows; end-to-end number NOT established | KUN-SOUNDNESS-LEDGER.md; KUN-EPS-C-EXPONENT.md |
| 2 | **Noninteractive forgery probability** (as a function of adversary resources) | 🔴 NOT ESTABLISHED — exact transcript + FS reduction open | ADVISOR-REVIEW-3 noninteractive item |
| 3 | **Estimated classical/quantum work** for constant-probability forgery | 🔴 NOT ESTABLISHED — Q300 cluster open (binding, wide-digest, reduction) | ADVISOR-REVIEW-3 q300 items |

**Composition rule (binding):** these three are different products. A test
with error 2^-300 does not establish 2^1^ quantum work. No row may borrow
another row's number.

<!-- E1E2E3-VERSION-DISCIPLINE-BEGIN -->
## E1/E2/E3 version discipline

E1/E2 sourcing records source availability, not a new soundness figure.
E3 remains blocked with status `NO_I300_END_TO_END_FIGURE_ESTABLISHED`.

Every future figure must cite verifier version and security game. Never
average or max-pick across V-A/V-B/V-C/V-D.
<!-- E1E2E3-VERSION-DISCIPLINE-END -->
