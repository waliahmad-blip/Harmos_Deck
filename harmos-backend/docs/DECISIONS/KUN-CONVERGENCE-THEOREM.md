# KUN-PQ — The Convergence Theorem (K5-F2)

**Status:** the theorem the advisor demanded. States what the SOS
certificate proves, what convergence requires, and the bridge between
them.
**Authority:** the founder. This document is the record.
**Last updated:** 2026-12-05

---

## 1. The problem the advisor named

A finite field has no compatible order. A sum of squares in KoalaBear
does not, by itself, establish nonnegativity or decrease over the reals.
The circuit proves "these steps were executed," not "the iteration
converges."

This document separates the two claims and states the bridge.

---

## 2. What the SOS certificate proves (the field claim)

**Theorem 2.1 (Field SOS).** Let F = KoalaBear, p = 2^31 - 2^24 + 1.
Let the KUN iteration be a sequence of field operations
x_{k+1} = f(x_k) with f a polynomial map over F. The SOS certificate
proves:

    ∃ s_1, ..., s_m ∈ F[x] :  C(x) = Σ s_i(x)^1^

where C(x) is the convergence certificate polynomial.

**What this means:** C(x) is a sum of squares in F[x]. This is a
**field identity** — it holds for every x ∈ F^n.

**What this does NOT mean:** C(x) ≥ 0 for every x ∈ R^n. A sum of
squares in a finite field is not a sum of squares over the reals.

**The proof:** the certificate is checked by the R1CS constraints
(section 6). The constraints verify the polynomial identity
C(x) = Σ s_i(x)^1^ in F. This is a finite check, and it is sound.

---

## 3. What convergence requires (the real claim)

**Definition 3.1 (Convergence).** The iteration x_{k+1} = f(x_k)
converges to a fixed point x* if:

    lim_{k→∞} ||x_k - x*|| = 0

for some norm ||·|| on R^n.

**Theorem 3.2 (Contraction).** If there exists a Lyapunov function
V: R^n → R≥0 and a constant 0 < ρ < 1 such that:

    V(f(x)) ≤ ρ · V(x)  for all x in a domain D

then the iteration converges to a fixed point in D, and the rate is
geometric: V(x_k) ≤ ρ^k · V(x_0).

**What this requires:** a real-valued function V, a real-valued
contraction constant ρ, and a domain D where the inequality holds.

**What the field SOS certificate provides:** none of these directly.
The certificate is a field identity; the contraction is a real
inequality.

---

## 4. The bridge — fixed-point encoding

**The encoding.** The KUN iteration runs over F. To connect it to the
real iteration, we use a fixed-point encoding:

    φ: R → F,  φ(x) = round(x · 2^s) mod p

where s is the fraction bits (the scale). The inverse:

    φ^{-1}: F → R,  φ^{-1}(y) = y / 2^s

**The rounding error.** For every x in the domain D:

    |φ^{-1}(φ(x)) - x| ≤ 2^{-s-1}

**The bridge theorem.**

**Theorem 4.1 (Field-to-real).** Let the field iteration be
y_{k+1} = f_F(y_k) where f_F is the field version of f. Let the real
iteration be x_{k+1} = f(x_k). If:

1. The field SOS certificate holds: C(y) = Σ s_i(y)^1^ in F.
2. The real contraction holds: V(f(x)) ≤ ρ · V(x) in D.
3. The rounding error is bounded: |φ^{-1}(φ(x)) - x| ≤ 2^{-s-1}.
4. The field operations do not wrap: every intermediate value is in
   [0, p).

Then the field iteration tracks the real iteration:

    ||φ^{-1}(y_k) - x_k|| ≤ ε(s, k)

where ε(s, k) = O(2^{-s} · (1 + ρ + ... + ρ^{k-1})) is the accumulated
rounding error.

**The proof sketch:**
- By induction on k.
- Base case: ||φ^{-1}(y_0) - x_0|| ≤ 2^{-s-1} by the encoding.
- Inductive step: the field operation f_F differs from the real
  operation f by at most the rounding error at each step. The
  contraction ρ bounds the accumulation.
- The no-wrap condition ensures the field arithmetic is exact (no
  modular reduction changes the value).

**The honest boundary:** the bridge theorem requires the no-wrap
condition. If any intermediate value exceeds p, the field arithmetic
wraps and the bridge breaks. The circuit must enforce the no-wrap
condition via range checks (section 5).

---

## 5. The no-wrap condition

**The constraint.** For every intermediate value v in the iteration:

    0 ≤ v < p

**The enforcement.** The range checks (section 5) constrain every
intermediate value to [0, p). This is the R1CS range argument.

**The cost.** The range checks dominate the circuit size (the section 5
table shows "dominating" for the bit/limb/lookup checks).

**The honest boundary:** the range checks prove the field values are in
[0, p). They do NOT prove the real values are in the domain D. The
domain D is a real-valued condition; the field values are the encoding.

---

## 6. The theorem statement (the honest version)

**Theorem 6.1 (KUN convergence, honest).** Let:

- F = KoalaBear, p = 2^31 - 2^24 + 1.
- The KUN iteration be x_{k+1} = f(x_k) over R^n.
- The field version be y_{k+1} = f_F(y_k) over F^n.
- The fixed-point encoding be φ with s fraction bits.
- The SOS certificate C(y) = Σ s_i(y)^1^ hold in F.
- The real contraction V(f(x)) ≤ ρ · V(x) hold in D.
- The no-wrap condition hold for every intermediate value.

Then:

1. **The field iteration is well-defined:** y_k ∈ F^n for every k.
2. **The field iteration tracks the real iteration:**
   ||φ^{-1}(y_k) - x_k|| ≤ ε(s, k) for every k.
3. **The real iteration converges:** x_k → x* with rate ρ.
4. **The field iteration converges to the encoding of x*:**
   φ^{-1}(y_k) → x* with rate ρ + O(2^{-s}).

**What this proves:** the field computation is a faithful encoding of
the real iteration, and the real iteration converges.

**What this does NOT prove:** that the SOS certificate alone implies
convergence. The certificate is one of four hypotheses; the contraction
is another; the encoding is a third; the no-wrap is a fourth.

---

## 7. The honest claim

**The circuit proves:** the field SOS certificate holds, the range
checks pass, and the R1CS constraints are satisfied.

**The circuit does NOT prove:** the real contraction, the domain D, or
the convergence rate.

**The honest name:** the circuit proves a **verified finite
trajectory** — a finite sequence of field operations that satisfies the
SOS certificate and the range checks. Whether that trajectory converges
over the reals is a separate theorem (Theorem 6.1), which requires the
contraction and the encoding as hypotheses.

**The deck's claim:** "SOS convergence certificate constraining
iterative proofs." This is accurate if "constraining" means "the
certificate holds," not "the iteration converges." The distinction
should be stated.

---

## 8. What would make it a full convergence proof

To prove convergence (not just a verified trajectory), the circuit
would need to enforce:

1. **The contraction:** V(f(x)) ≤ ρ · V(x) for a real-valued V. This
   requires encoding V in the field and proving the inequality via
   range checks.
2. **The domain:** x ∈ D. This requires encoding D as a field
   constraint.
3. **The rate:** the geometric decay. This follows from the contraction
   by induction.

**The cost:** the contraction and domain constraints add to the circuit
size. The section 5 range checks already dominate; adding V and D would
add more.

**The recommendation:** state the honest claim (verified finite
trajectory) and prove Theorem 6.1 on paper. The full convergence proof
is a K6 candidate.

---

## 9. The one-line summary

The SOS certificate proves a field identity. Convergence requires a
real-valued contraction. The bridge is the fixed-point encoding plus the
no-wrap condition. The circuit proves a verified finite trajectory; the
convergence theorem (Theorem 6.1) connects it to the real iteration.
The honest claim is the trajectory, not the convergence.
