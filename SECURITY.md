# Security Policy

## Scope

This repository contains a proof system (KUN), its commitment sponge (HARMOS-W2304), a
deterministic gate of 62 assertions, and the tests and record generators that reproduce
every published figure.

## What has and has not been done

The sponge has been **tested**: known-answer tests, single-bit avalanche (50.8%),
lane-map order 44, Python and Rust parity. It has **not been externally cryptanalysed**.
That is stated as an open item in the whitepaper (§20.7) and it is repeated here so that
no one mistakes test coverage for analysis.

The 512-bit quantum claim is stated with its obligations, not asserted. See the
whitepaper §20 for what is closed, stated, and open.

## Reporting a finding

Send a description, the affected file and commit, and a minimal reproduction to
**core@harmos.ai** with the subject line `SECURITY`.

Please do not open a public issue for a suspected vulnerability before it has been
acknowledged. We will confirm receipt and give an assessment within seven days.

## Out of scope

Denial-of-service against any host, attacks on live infrastructure, and reports produced
entirely by automated scanners without a working reproduction.
