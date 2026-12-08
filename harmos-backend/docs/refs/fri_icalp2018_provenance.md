# FRI Theorem 1.2 — sourcing provenance

Paper: Fast Reed-Solomon Interactive Oracle Proofs of Proximity
Authors: Eli Ben-Sasson (Technion), Iddo Bentov (Cornell),
         Yinon Horesh (Technion), Michael Riabzev (Technion)
Venue: ICALP 2018, LIPIcs vol. 107, article 14, pages 14:1-14:17
DOI: 10.4230/LIPIcs.ICALP.2018.14
Published: 2018-07-04. License: CC-BY 3.0.
Preprint: ECCC 2017/134 (2nd revision): https://eccc.weizmann.ac.il/report/2017/134
Sourced by: founder (Dagstuhl metadata, full record), 2026-12-08.

Abstract-level soundness shape (verbatim from the metadata abstract):
  "words that are delta-far from the code are rejected with probability
   min{delta * (1-o(1)), delta_0} where delta_0 is a positive constant
   that depends mainly on the code rate"
  prover arithmetic < 6N; verifier arithmetic <= 21*log N;
  query complexity 2*log N; constant soundness.

The exact o(1) term and delta_0 definition are sourced from the PDF body
(theorem statement + proof sketch), extracted in this turn's log.
