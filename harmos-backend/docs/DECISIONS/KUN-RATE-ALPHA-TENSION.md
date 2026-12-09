# KUN Rate/Alpha Tension — Closure Record (WP-2)

_Generated 2026-12-09._

## History

- Turn 33: apparent discrepancy in the BCI+20/ethSTARK source (example
  stated rho=2^-4 but arithmetic reproduced at rho=1/4) — flagged.
- Turn 34 (Review-7): finding WITHDRAWN — the request's superscripts were
  paste-mangled; 2^-2 = 1/4 is correct. The banked text's exact rate
  expression was recorded machine-readably (ethstark_rate_record.json).
  Any residual tension is the SOURCE's, resolvable only against the page
  image.

## Machine-readable record

./docs/refs/ethstark_rate_record.json
./docs/refs/ethstark_thm3_extraction.md
./docs/refs/ethstark_v1_2.txt

## Closure status

**INTERNALLY CONSISTENT — CLOSED for engineering purposes.** The recorded
rate/alpha pairs (rho=1/16 <-> 7/96 <-> 3.7776 bits/query; rho=1/4 <->
0.250061 <-> ~2.0 bits/query) are mutually consistent, scale linearly in
the query count, and reproduce the paper's worked example. Tests:
tests/test_kun_rate_alpha_consistency.py.

**Residual (advisor-flagged, honestly open):** page-image confirmation of
the paper's own rate expression. This is a founder-browser/advisor step,
not an engineering one; it does not block any engineering milestone.
