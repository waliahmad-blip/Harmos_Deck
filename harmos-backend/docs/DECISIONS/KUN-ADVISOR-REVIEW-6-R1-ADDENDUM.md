# KUN Advisor Review 6 — R1 Addendum: the adjacent-pair fold

**Decision: stop C1 as a direct transfer of the ordinary Reed–Solomon FRI theorem, and open the versioned K6 low-degree-test candidate.** Bit reversal can put the **right two evaluations** next to each other. It cannot turn `u + α·v` into the **right operation** on those evaluations. The one finding that would reopen C1 is evidence that the production verifier already enforces a change of representation—not merely a permutation of indices. <!-- HARMOS-STATUS:raw-fold-disposition --><span><strong>🔴 C1 transfer blocked; open K6</strong></span><!-- /HARMOS-STATUS:raw-fold-disposition -->

## 1. The exact convention to test

For a layer of length N (power of two), let omega have exact order N, let g be a nonzero coset offset, and use this index map:

    m        = log2(N)
    point(i) = g * pow(omega, reverse_exactly_m_bits(i))

For N=8, physical indices 0..7 carry exponents 0,4,2,6,1,5,3,7. Adjacent positions 2j and 2j+1 represent x and -x. Child position j represents x^2 when the next layer uses g_next = g*g and omega_next = omega*omega. Use that convention in an **independent fixture**. Do not retroactively declare it the REF convention unless production inputs can be traced into that order. **Even a perfect match of every index does not rescue the raw fold.**

## 2. Why no ordering alone fixes the arithmetic

For P(X)=E(X^2)+X*O(X^2), u=P(x), v=P(-x), the standard child evaluation is
G(x^2) = E(x^2) + alpha*O(x^2) = (u+v)/2 + alpha*(u-v)/(2x).

The P(X)=X fixture is decisive: standard fold gives the CONSTANT alpha on every fiber; KUN raw fold gives (1-alpha)*x, varying with x for alpha != 1.

**Ordering-independent regression test:** for any fixed permutation of distinct evaluation points, with pair-j points a_j, b_j: if the raw child a_j + alpha*b_j were constant across pairs for TWO distinct challenges, subtracting the two identities forces every b_j to be the same point — impossible with two or more disjoint pairs. **Two fixed challenges rule out every permutation-only explanation**, not just bit reversal.

## 3. Does a known batched-FRI variant justify u + alpha*v?

**Not for the role KUN assigns it on the reported evidence.** Three operations with similar-looking code but different mathematical inputs:

| Inputs to u + alpha*v | Meaning |
|---|---|
| Two columns at the same domain point | Random linear combination for batching; combined word still needs a low-degree test and a check linking it to the source columns |
| Even/odd components E(x^2), O(x^2) | Exactly the ordinary FRI child evaluation — but the verifier must establish these derive from the committed parent values |
| Two raw evaluations P(x), P(-x) | NOT the ordinary binary FRI fold — interpolation weights depend on x; a single global pair (1, alpha) omits that dependence |

Established result (narrow, precise): **the raw fold does not implement the RS folding identity on raw evaluations under any storage permutation.**

## 4. Smallest useful K6 commit

Implement ONE round, without changing REF: an explicit KoalaBear coset and index map, the verifier-side fiber equation above, and independent fixtures for P=1, P=X, P=X^2. Expected child polynomials in child variable Y=x^2: **1, alpha, Y** respectively. The third fixture checks the child coordinate as well as the weights. Keep the current raw fold as a comparison that FAILS the two-challenge linear fixture.

**Ledger wording:** "REF authenticates an adjacent-pair linear folding chain. No Reed–Solomon proximity bound has been transferred to that chain. K6 is implementing an explicit evaluation-domain low-degree test." This does NOT establish a forgery against REF; it establishes why neither 33 nor 1,000 queries can be credited with the sourced FRI exponent on the present evidence. <!-- HARMOS-STATUS:rs-fold-claim --><span><strong>🟣 RULE — an authenticated fold is not a low-degree test without its code identity</strong></span><!-- /HARMOS-STATUS:rs-fold-claim -->

## Sourcing leads (founder-fetched)

- Haböck, "A summary on the FRI low degree test" (eprint 2022/1216) — modern FRI reference; C1-replacement sourcing target once K6 exists.
- cslib-community/cslib-frontier PR #6700 — "smooth 2^s-to-1 folding for FRI and batched FRI": reference implementation of a correct smooth fold; diff target for the K6 fixture.
- Ashjeong, "Brain FRI-ed" (Medium) — independently confirms bit-reversal is a STORAGE optimization and batch linear combination is a SEPARATE step from the fold.
