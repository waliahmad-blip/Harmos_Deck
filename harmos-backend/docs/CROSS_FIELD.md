# Cross-Field Differential (test 14)

Thabit's provenance rule as an executable check: every constant and every
result's provenance must be field-independent where the mathematics says
it is.

## The two fields

| Field | p | Note |
|---|---|---|
| KoalaBear | 2^31 − 2^24 + 1 = 2130706433 | the KUN circuit's declared field (prime, Plonky3) |
| Mersenne31 | 2^31 − 1 = 2147483647 | the independent recomputation field |

SAFE_BOUND = min(p1, p2) = 2130706433.

## The golden kernel

Division-free by construction — weighted sum of squares, the residual's
shape after nondimensionalization (advisor change #2) with the master
scale absorbed into integer weights:

    R(w, x) = sum_i w_i * x_i^2

No inverses anywhere: field arithmetic is a ring homomorphism from Z, so
when the exact value lies in [0, SAFE_BOUND) the two fields MUST agree
bit-for-bit (the canonical representative is the same integer). Negative
values and values above the bound reduce to different residues by
construction — divergence there is expected, and provenance is the check. Agreement is a theorem; a disagreement is a bug — a hidden
normalization, a wrong constant, a coefficient that secretly depends on
the field. That is the failure mode test 14 exists to catch (§85.3:
"the unique failure mode was untested").

## Above the bound

When intermediates exceed SAFE_BOUND the two fields legitimately diverge:
each reduces mod its own prime. The provenance contract there is exact:

    kb_result == exact_bigint mod p1
    m31_result == exact_bigint mod p2

Both sides are checked against Python's arbitrary-precision integer
evaluation — the provenance of every reduction is recorded, never hoped.

## What feeds test 14

The fourteen acceptance tests (§81) include test 14: cross-field
agreement on the golden vector. This module provides the executable
machinery; wiring it into the acceptance harness is the next step after
the four currently-skipped tests unblock.
