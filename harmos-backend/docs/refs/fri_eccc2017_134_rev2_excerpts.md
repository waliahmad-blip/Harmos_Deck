# FRI — ECCC TR17-134 revision 2 (full version) — verbatim theorem excerpts

Provenance: founder-scraped full text of ECCC TR17-134 revisions 1 and 2
(session 2026-12-08; the curl fetch failed, the scrape succeeded — the full
paper text is in the session record). Companion to docs/refs/fri_icalp2018.pdf
(ICALP 2018 proceedings version). Authors: Ben-Sasson, Bentov, Horesh,
Riabzev. Rev2 dated January 12, 2018.

## NUMBERING RECONCILIATION (critical, turn 24b)

- ECCC rev2 MAIN theorem = **Theorem 1.3** ("Main — FRI properties").
- ECCC **Theorem 1.2 is a REMARK** ("Computational model for decision
  complexity") — NOT a soundness theorem. The scaffold's earlier citation
  "Theorem 1.2" matches NEITHER version's main theorem and is reconciled:
  ECCC main = Theorem 1.3; ICALP main = Theorem 2; the DETAILED amplified
  statement = **Theorem 3.3** (both versions).
- Theorem 3.3 is general in the localization parameter eta; Theorem 1.3
  instantiates eta = 2.

## Theorem 1.3 (Main — FRI properties) — soundness bullet, verbatim

"Soundness: There exists delta_0 >= (1/4)(1 - 3*rho) - 1/sqrt(N) such that
every f that is delta-far in relative Hamming distance from the code, is
rejected with probability at least min{delta, delta_0} - 3N/|F|."

(Preconditions verbatim: binary additive RS code family of rate
rho = 2^-R, R >= 2, R in N; rho*N > 16. Prover < 6N; proof length < N/3;
round complexity <= log_2(N)/2; query complexity 2 log N; verifier
decision <= 21 log N arithmetic operations.)

## Theorem 3.3 (Main properties of the FRI protocol) — items 1-2, verbatim

Distance convention (Definition 3.2 / eq. 5-7): the analysis uses the
BLOCK-WISE distance Delta^(i) over cosets of L_0^(i); eq. (7):
1 - rho >= Delta^(i)(f^(i), RS^(i)) >= Delta_H(f^(i), RS^(i))
(block-wise >= Hamming). The Theorem 1.3 proof notes the soundness bound
"holds also with respect to the relative Hamming distance measure".

Item 2 (Soundness), verbatim: "Suppose delta^(0) = Delta^(0)(f^(0), RS^(0)) > 0.
Then with probability at least 1 - 3|L^(0)|/|F|   (8)
over the randomness of the verifier during the COMMIT phase, and for any
(adaptively chosen) prover oracles f^(1),...,f^(r), the QUERY protocol with
repetition parameter 'l' outputs accept with probability at most

(1 - min{delta^(0), (1 - 3*rho - 2^eta/sqrt(|L^(0)|))/4})^l   (9)

Consequently, the soundness of FRI is at least

s^-(delta^(0)) = 1 - (3|L^(0)|/|F| +
                     (1 - min{delta^(0), (1 - 3*rho - 2^eta/sqrt(|L^(0)|))/4})^l).  (10)"

Item 1 (Completeness): perfect — accept with probability 1 for honest
prover on a codeword.

## Conjecture 3.4 (rev2) — verbatim (the amplified form is a CONJECTURE)

"...with probability at least 1 - ((k^(0))^2 * 2^eta)/(epsilon * eta^2 * |F|)
(11) over the randomness of the verifier during the COMMIT phase, the
probability of rejection during the QUERY phase is at least
1 - delta^(0)(1 - epsilon). Setting epsilon = (k^(0) * 2^(eta/2))/(eta * sqrt|F|),
the overall rejection probability of f^(0) by the FRI verifier is at least
delta^(0) - (2 * k^(0) * 2^(eta/2))/(eta * sqrt|F|)."

Conjecture 1.5 (rev2): "The soundness limit delta_0 of Theorem 1.3
approaches 1 - rho" — the corollary at eta = 2.

## Remark 1.4 / 3.1 (smooth codes) — verbatim basis for KoalaBear applicability

"We call a multiplicative group H subset F_q smooth if its order (|H|) is
2^k for k in N. ... Theorem 1.3 holds also with respect to the family of
smooth RS codes, with somewhat smaller constants than 6 and 21 for the
prover and verifier arithmetic complexity."

(The main theorem is stated for BINARY ADDITIVE RS codes; the smooth
multiplicative variant is asserted by Remarks 1.4/3.1 with the protocol
adaptation q^(i)(X) = X^(2^eta). KoalaBear is a PRIME field whose
multiplicative group has smooth subgroups of order up to 2^24 — the
smooth variant is the applicable route; its full soundness proof is
referenced to the full version and is recorded as a hypothesis, not a
verified transfer.)

## Table 1 concrete-instance condition, verbatim

"all results stated for binary additive RS codes with rate rho = 1/8
evaluated over a sufficiently large set S, |S| = N satisfying N/|F| < 0.001
with proximity parameter delta < delta_0 (cf. Theorem 1.3) and soundness at
least 0.99*delta; i.e., the rejection probability of delta-far words is at
least 0.99*delta for delta < delta_0."
