# KUN eps_C Exponent Confirmation (WP-1)

_Generated 2026-12-09. Recorded values cite HANDOFF turns 33/34; arithmetic re-derived first-hand in tests/test_kun_eps_c_recorded_pin.py._

## Recorded calibration (BCI+20 / ethSTARK Thm 3 lineage)

| Quantity | Recorded value | First-hand re-derivation |
|---|---|---|
| Our rate alpha_0 (rho=1/16) | 7/96 → 3.776 bits/query | log2(96/7) = 3.7776 (prose rounded) ✓ |
| 76 queries at alpha=7/96 | 287.10 bits | 76·log2(96/7) ✓ |
| deg-12/m=3 winner | s=80 → 302.21 bits | 80·log2(96/7) ✓ |
| m>=20 rows | alpha=41/640 → 301.2 bits | 76·log2(640/41) ✓ (loose tol) |
| Paper example (rho=1/4) | alpha_0=0.250061; alpha_0^65=2^-129.98 | 65·log2(0.250061) ✓ |
| Paper example eps_C | 2^-137 | RECORDED, not re-derived (formula-form cross-check advisor-flagged) |
| Withdrawn-typo fact | 2^-2 = 1/4 | exact ✓ |

## Implementation anchor (drift-frozen)

The recorded calibration lives in `tests/test_kun_i300_bci20.py`
(slice pinned by sha256 in eps_c_anchor.json — the test re-derives the
slice and fails on any drift):

Frozen: calibration against the paper example (rho=1/4, the
alpha-consistent reading; the stated 2^-4 is a flagged discrepancy),
the sweep finding (deg-11 caps at all m; deg-12..14 + m=3 meets 300
at s=76..80), and NOT_CERTIFIABLE precedence.
"""
import importlib.util
import math
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent

## Theorem text

OCR-verbatim excerpt banked in ~/theorem_map.log (ICALP/ECCC Thm 2 shape: rejection prob >= 2^{log N d - p}/|F| family); exponent-form cross-check against the page image remains advisor-flagged.

## Confirmation status

- CONFIRMED (engineering level): the recorded exponent arithmetic is
  internally consistent and now pinned by first-hand recomputation; the
  calibration anchor is drift-frozen.
- ADVISOR-FLAGGED (open): the eps_C exponent FORMULA against the paper's
  page image (the same source-residual noted in the rate/alpha item).
  Not claimable as paper-verified from the OCR'd text alone.
