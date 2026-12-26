# The challenge-field certificate was false: x^34 + x + 2 is reducible

Date: 2026-12-27. Status: CORRECTION, Landing 0. Whitepaper FROZEN (ePrint 2026/114722).

## Finding

Over FP = 3 221 225 473, SymPy factorisation gives

    x^34 + x + 2  =  (degree 4 factor) * (degree 30 factor)

so the quotient ring is not a field: it contains zero divisors. Rabin's first condition
fails: x^(p^34) != x (mod f).

## What this invalidates

challenge_bits = 34 * log2(FP) = 1073.888725 is NOT established by a certificate, and the
Fiat-Shamir term derived from it is unproven until the modulus is fixed.

## The deeper defect

dev/kun/k6_q512_field_candidate.json recorded three `true` values and
dev/kun/advisor_gate.py:204 READS that file instead of computing the conditions.
A gate that trusts a typed value is not a gate.

## What was added

- dev/kun/field_irreducibility.py: Rabin's test, computed live.
- tests/test_kun_field_irreducibility.py: the candidate must pass, the installed modulus
  must pass. The installed-modulus test FAILS today, on purpose.
- the certificate JSON now carries computed values beside the old block.

## The candidate

x^34 + x + 106 is irreducible over FP (computed). Candidate only: KATs, records and
Python/Rust parity must be regenerated before it is installed.
