# ethSTARK v1.2 - Theorem 3 (Batched FRI soundness) + example

Verbatim from docs/refs/2021-582.pdf. Thm 3 = [BCI+20, Thm 8.3],
the modern proven batched-FRI bound. SOURCED for the K6 mapping.

```
Theorem 3 (Batched FRI soundness error). Let U = u0 +span{u1 , . . . , ul } ⊂ FD
q be the affine space
D
U (⃗
spanned by u1 , . . . , ul ∈ Fq and shifted by u0 . Suppose the batched FRI verifier VFRI
t, s) described
above is invoked for checking proximity of U = u0 + span(u1 , . . . , ul ) to V . For an integer m ≥ 3 let
7
Pr−1


s
m + 21 · n2 (2m + 1) · (n + 1)
1
√
i=0 ti
⃗
ϵFRI (q, n, ρ, m, s, t) =
+
·
+
ρ· 1+
. (10)
√
ρ
q
2m
2ρ3/2 q
Page 30

Suppose there exists a batched FRI prover P∗FRIU such that
 U

Pr ⟨VFRI
(⃗t, s) ↔ P∗FRIU (⃗t)⟩ = accept ≥ ϵFRI (q, n, ρ, m, s, ⃗t).
Then there exists S ⊂ D and v0 , . . . , vl ∈ V satisfying

√
1
• Density: |S|/|D| ≥ ρ 1 + 2m
, and
• Correlated agreement: for all i ∈ {0, . . . , l}, the functions ui and vi agree on all of S, i.e.,
∀x ∈ S, ui (x) = vi (x).
Remark 4. We point out that the first two summands in Eq. (10) correspond to the probability
of error during the FRI COMMIT phase, and the third and last summand corresponds to the FRI
QUERY phase (see [BCI+ 20, Theorem 8.3]). This distinction will be relevant to the suggested
parameter settings for ethSTARK, as discussed in Section 5.10.2 and Eq. (21).

5.5

The Knowledge Extractor

In this section we describe the extractor that will be used to prove the knowledge soundness in
Section 5.6. The extractor will use the correlated list decoder, described next.
Definition 5 (Correl
```

```
(not located)

```


## CALIBRATION FINDING (turn 33b) — a discrepancy IN the sourced example

The BCI+20 numerical example states rho = 2^-4 (k+1 = 2^16) but its own
alpha arithmetic corresponds to rho = 2^-2: alpha_0 = rho(1+1/2m) at
rho=1/4, m=2047 gives 0.250061 = 2^-1.9996, and alpha_0^8^ = 2^-129.98 —
reproducing the paper's printed 0.25006 and 2^-129.97 EXACTLY. At the
stated rho=2^-4 the formula gives 0.0625153 (2^-4.0002) — a factor-4
mismatch. Cross-check: the ethSTARK doc's own suggested parameters
(section 5.10.1) use rho = 1/4, consistent with the alpha arithmetic.
FLAGGED FOR ADVISOR: either the example's stated rate is a typo (2^-4
should read 2^-2, k+1 = 2^18) or its alpha line is. Our calibration
proceeds at rho=1/4 (the alpha-consistent reading); our OWN sweep uses
our actual rate rho=1/16 with the correctly-computed alpha_0 = 0.0625153.


## WITHDRAWN (turn 34, per Review-7 R2a)

The turn-33b "typo" finding is WITHDRAWN. 2^-2 and 1/4 are the same
number; the request's superscripts were paste-mangled, making the
comparison unreliable. The banked text's exact rate expression is now
recorded machine-readably in ethstark_rate_record.json. Any residual
tension between the example's stated rate and its alpha line is an
internal tension in the source, resolvable only against the page image.


## WITHDRAWN (turn 34, per Review-7 R2a)

The turn-33b "typo" finding is WITHDRAWN. 2^-2 and 1/4 are the same
number; the request's superscripts were paste-mangled, making the
comparison unreliable. The banked text's exact rate expression is now
recorded machine-readably in ethstark_rate_record.json. Any residual
tension between the example's stated rate and its alpha line is an
internal tension in the source, resolvable only against the page image.
