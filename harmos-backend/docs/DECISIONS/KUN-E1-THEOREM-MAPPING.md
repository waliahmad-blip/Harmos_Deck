# KUN E1 — Theorem-to-Parameter Mapping (CURRENT FriConfig)
_Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`._
_Status: MAPPED at current parameters; residuals: page-image confirmation
(eps_C formula-form, rate/alpha) and the smooth-code transfer hypothesis._
_NO_I300_END_TO_END_FIGURE_ESTABLISHED stands. No numeric term in
KUN-SOUNDNESS-LEDGER.md is changed by this mapping alone._

## Current parameters of record
| Axis | Value | Source |
|---|---|---|
| Field | KoalaBear p = 2130706433 | src/harmos/lib/kun/batched.py |
| Rate rho | 1/16 (blowup 16) | src/harmos/lib/kun/fri_config.py |
| Queries (KUN-REF) | 33 | fri_config.py TARGET config |
| Queries (I300-EXP) | 1000 adopted / 919 derived minimum | KUN-FOUNDER-RULING-I300-QUERIES.md Amendments 1-2 |
| Domain N | 2^20 (base-field reference) | Amendment 2 |
| Grinding | 24 bits | fri_config.py |
| Challenge (post-R1) | rho, rho_q in F_{p^4}, ~123.95 bits | challenge_sites.py TAG_RHO_EXT |

## E1-DEEP-FRI (docs/refs/2019-336.pdf, BGKS20)
**Statement (verbatim, Eq. 3-5):** for RS codes, E[delta_x] >=
min(delta_max, 1 - 3*sqrt(rho)) - o(1); with the DEEP sampling method and
Johnson-bound list sizes, the bound improves to min(delta_max, J(delta_V))
= min(delta_max, 1 - rho) - o(1). Main technical result: Theorem 4.1.
**Mapping to KUN:** DEEP-FRI requires sampling OUTSIDE the domain (z in
D-bar, |D-bar| >> |D|) with prover answers at z and -z, then local
modification of the folded function. KUN's current fold path does NOT
implement DEEP sampling — the verifier queries inside the domain only.
**What it proves for KUN:** nothing at current parameters until DEEP
sampling is implemented. The 1-3*sqrt(rho) bound (vs plain FRI's 1-3*rho)
is the headroom DEEP-FRI would unlock: at rho=1/16, 1-3*sqrt(1/16) = 0.25
vs 1-3/16 = 0.8125 — a far stronger worst-case-to-average-case reduction.
**What it does not prove:** no KUN figure may cite DEEP-FRI bounds while
the protocol is plain FRI. Ladder item R5 (DEEP-FRI/Proximity-Gaps
sourcing) is the path to consuming this.

## E1-PROXIMITY-GAPS (docs/refs/2020-654.pdf, BKKKSS20)
**Statement (Theorem 1.2, verbatim):** affine spaces in F_q^D display a
(delta, eps)-proximity gap w.r.t. RS[F_q, D, k] of rate rho = (k+1)/n for
any delta in (0, 1-rho), with eps piecewise: unique-decoding regime
(delta < (1-rho)/2): eps_U = n/q (Eq. 1.1); Johnson regime: eps_J =
n^2/(eta*rho)^O(1) / q with eta = 1 - sqrt(7*rho)/2 - delta (Eq. 1.2).
Theorem 1.4 (correlated agreement over lines) + Corollary 1.3
(concentration) are the batching-side results.
**Mapping to KUN:** this is the theorem behind the rho-combination
batching linkage (the K6 fold chain's random linear combinations). At
rho=1/16, KUN's fold distances sit in the Johnson regime. Remark 1.2
(extension-field sampling) applies directly to R1's F_{p^4} challenges:
sampling z from F_{p^4} replaces q with q' in the eps denominators —
the R1 ext-rho landing shrinks the batching eps by ~|F_{p^4}|/|F_p| = p^3.
**What it proves for KUN:** the correlated-agreement structure of the
batched fold chain, conditional on the domain being a smooth multiplicative
subgroup (KoalaBear: v2(p-1)=24 caps radix-two domains at 2^24 — recorded
in Amendment 2, N=2^20 is at the cap).
**What it does not prove:** the eps_J constant's O(1) exponent is not
pinned by the paper text; page-image confirmation residual stands.

## E1-BCI-BATCHED-FRI (ethSTARK Thm 3 = BCI+20 Thm 8.3)
**Statement (verbatim, Eq. 10):** eps_FRI(q, n, rho, m, s, t) =
sum_{i=0}^{s-1} 1/t_i + (m+21)*n^2/(2^m) * (1+1/(2*rho)) * (n+1)/sqrt(rho*q)
+ n/(2*rho^{3/2}*q). First two summands: COMMIT phase; last: QUERY phase.
**Mapping to KUN (V-C calibration, first-hand re-derived):**
alpha_0 at rho=1/16, m=2047: 0.0625153; bits/query = log2(1/alpha_0) =
3.9996; 76 queries = 303.97 bits; s=80 = 319.97 bits. The recorded
alpha=7/96 row: 3.7776 bits/query, 76q = 287.10 bits — reproduces.
**What it proves for KUN:** the V-C calibrated rows, conditional on the
eps_C formula-form page-image residual (advisor-flagged, open).
**What it does not prove:** eps_C = 2^-137 is RECORDED, not re-derived
from the formula; the formula-form cross-check against the page image
remains open.

## FRI Theorem 3.3 / 1.3 (ECCC TR17-134 rev2 / ICALP 2018) — the binding path
**Statement (Thm 3.3 item 2, verbatim):** query-phase acceptance at most
(1 - min{delta^(0), (1 - 3*rho - 2^eta/sqrt(|L^(0)|))/4})^l; soundness at
least 1 - (3|L^(0)|/|F| + (1 - min{...})^l). Thm 1.3 instantiates eta=2.
**Mapping at CURRENT parameters (exact arithmetic, first-hand):**
- 1 - 3*rho = 13/16 = 0.8125
- 2^eta/sqrt(N) at N=2^20 = 4/1024 = 0.00390625
- per-query acceptance (1-3rho - 2^eta/sqrtN)/4 = 207/1024 = 0.2021484375
- bits/query (proven regime) = 2.3065
- l=33: query term = 76.11 bits (NOT the 132 figure)
- l=919: 2119.69 bits; l=1000: 2306.51 bits
**The 132-bit figure is the JOHNSON/conjectured regime** (33 * log2(16) =
132), not the proven Theorem 3.3 regime. The V-B "~131.x bits" figure
rides the Johnson convention; the proven-regime figure at 33q is 76.11.
Both are recorded; never conflated (version discipline).
**The 919 derivation (Review-5 corrected):** the budget calculator uses
per-query acceptance = a = 1633/2048 = 0.797363 ALONE (0.3267 bits/query),
giving 300/0.3267 = 918.3 -> 919. The full Theorem 3.3 formula
(a * (1-3rho-2^eta/sqrtN)/4 = 0.16119, 2.6332 bits/query) would give 114
queries. The calculator's a-alone reading is the CONSERVATIVE choice and
is what the founder ruling pins. Recorded as a mapping fact: the 919 and
the 207/1024 formula are different per-query acceptances; the ruling's
919 stands under the conservative reading.
**Base-field NOT_CERTIFIABLE (Amendment 2, confirmed):** the commit-phase
term 2^-9.4 (9.4 bits) alone exceeds the 300-bit budget at N=2^20 base
field; 300 bits is only certifiable in the degree-11 extension where the
commit term is negligible.
**Smooth-code route (Remark 1.4/3.1):** Theorem 2/1.3 is stated for binary
additive RS codes; the smooth multiplicative variant (KoalaBear's route)
is asserted by the Remarks with the protocol adaptation q(X) = X^(2^eta).
Full soundness proof referenced to the full version — recorded as a
HYPOTHESIS, not a verified transfer. Open.

## R1 ext-rho effect (this session)
Challenge term: base-field rho was ~30.99 bits (ledger used 30); post-R1
rho/rho_q in F_{p^4} = log2(p^4) = 123.95 bits. The batching challenge
term is no longer the bottleneck; the FRI query term and the challenge
term itself (now ~124 bits) bound the end-to-end figure. No ledger number
changed by this mapping.

## Residuals (open, blocking E3 graduation)
1. eps_C formula-form vs page image (advisor-flagged).
2. rate/alpha page-image confirmation.
3. Smooth-code transfer hypothesis (Remark 1.4/3.1) — proof not in hand.
4. eps_J O(1) exponent not pinned by paper text.
5. E2 Haboeck theorem specification (separate doc, same residuals).

<!-- E1-PAGE-CORRECTIONS-BEGIN -->
## E1 page residuals - read from the PDFs (three corrections)

Sources and sha256s in dev/kun/kun_e1_page_sourcing.json.

1. **eps_J IS pinned.** BCI+20 Theorem 1.2, Eq (1.2), verbatim: for
   delta in [ (1-rho)/2, 1-sqrt(rho) ) with eta := 1 - sqrt(rho) - delta,
   `eps_J = (k+1)^2 / ( 2 * min(eta, sqrt(rho)/20)^2 * rho^{7/2} * q )`.
   The (eta*rho)^{O(1)} appears only in the right-hand "= O(...)" restatement;
   the defining formula is explicit. The earlier note "the eps_J constant's O(1)
   exponent is not pinned by paper text" is WITHDRAWN.
   Eq (1.1), unique-decoding regime: `eps_U = n/q`.

2. **alpha carries a square root.** BCI+20 Thm 8.3 and ethSTARK Thm 3 give
   `alpha = rho * sqrt(1 + 1/(2m))` (Haboeck: `alpha > sqrt(1+1/(2m))*rho`).
   The recorded calibration alpha_0 = 0.0625153 at rho=1/16, m=2047 equals
   rho*(1+1/(2m)) WITHOUT the sqrt. With it: 0.06250763, i.e. 3.99982 bits/query
   instead of 3.9996 - 0.013 bits over 76 queries. Recorded, not rounded.

3. **The eps_FRI line above is wrong** and is replaced by ethSTARK Eq (10) /
   BCI+20 Thm 8.3 as corrected in KUN-E2-THEOREM-SPEC.md (E2-EQ7-CORRECTION):
   commit-phase numerator `(m + 1/2)^7 * n^2 (2m+1)(n+1) * prod t_i` over
   `2 rho^{3/2} q`, plus a second field term, plus `(rho*sqrt(1+1/(2m)))^s`.

Residual after this: the **smooth-code transfer hypothesis** (ECCC TR17-134 rev2
Remarks 1.4/3.1) - a proof not in hand. Note the batching-layer theorems
(BCI+20 Thm 8.3 / Haboeck Thm 2) are stated for 2-smooth multiplicative cosets
directly, so the transfer question attaches to the ECCC Theorem 1.3/3.3 path,
not to the batched path.
<!-- E1-PAGE-CORRECTIONS-END -->

<!-- SMOOTH-CODE-RESIDUAL-DISCHARGED-BEGIN -->
## Smooth-code transfer residual - DISCHARGED by citation (no hypothesis)

Every quote + sha256 in dev/kun/kun_smooth_code_sourcing.json.

* **FRI (ICALP 2018) Remark "FRI for smooth codes"**: "Theorem 2 holds also with
  respect to the family of smooth RS codes" (full version referenced), and §2:
  "the construction and analysis can be immediately applied to RS codes
  evaluated over smooth multiplicative groups (of order 2^n)".
* **BCI+20 (published, docs/refs/10467091.pdf)**: Lemma 8.2 and Theorem 8.3 are
  stated for "a coset of a 2-smooth multiplicative group", and footnote 6
  records the translation explicitly: "The FRI protocol in [5] is stated for
  cosets of additive 2-smooth groups; Remark 3.1 in the online version of [5]
  translates the results to ...".
* **ethSTARK v1.2 documentation (docs/refs/2021-582.pdf)** is stated over
  multiplicative groups ("2-smooth multiplicative group ... the protocol can
  only be applied to AIR instances over such").

So the additive->multiplicative step is the authors' own, and the multiplicative
case is the stated setting of the batching-layer theorems. This residual is NOT a
proof we lack - it was a source we had not opened. No founder ruling required.
<!-- SMOOTH-CODE-RESIDUAL-DISCHARGED-END -->
