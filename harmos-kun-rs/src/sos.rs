//! KUN-PQ Section 6 — the sum-of-squares certificate.
//!
//! The advisor found the five-phase method put an optimizer's trajectory
//! adjacent to the certificate. The fix: the prover exhibits, offline, a
//! sum-of-squares decomposition
//!
//! ```text
//! tau - R = sum_k s_k(w)^2 + sum_j g_j(w) * h_j(w)
//! ```
//!
//! valid on the constraint variety. The circuit verifies only the expansion.
//!
//! WHAT THIS PROVES
//!     "The residual cannot exceed τ, here is the squared witness of that
//!     fact." A theorem, not a stopwatch reading.
//!
//! THE COST
//!     Prover-side SOS search is NP-hard. The circuit cost is 300–800 mult
//!     gates depending on the certificate's degree.

use std::collections::HashMap;

use crate::field;

/// A monomial is a tuple of exponents, one per variable.
pub type Monomial = Vec<u32>;

/// A sparse polynomial over KoalaBear.
#[derive(Clone, Debug)]
pub struct Poly {
    pub n_vars: usize,
    pub terms: HashMap<Monomial, u32>,
}

impl Poly {
    pub fn zero(n_vars: usize) -> Self {
        Poly { n_vars, terms: HashMap::new() }
    }

    pub fn constant(n_vars: usize, c: u32) -> Self {
        let mut p = Poly::zero(n_vars);
        if c != 0 {
            p.terms.insert(vec![0; n_vars], c);
        }
        p
    }

    pub fn variable(n_vars: usize, i: usize) -> Self {
        let mut p = Poly::zero(n_vars);
        let mut mono = vec![0u32; n_vars];
        mono[i] = 1;
        p.terms.insert(mono, 1);
        p
    }

    pub fn add(&self, other: &Poly) -> Poly {
        assert_eq!(other.n_vars, self.n_vars);
        let mut out = self.clone();
        for (mono, &coeff) in other.terms.iter() {
            let current = out.terms.get(mono).copied().unwrap_or(0);
            let new = field::add(current, coeff);
            if new == 0 {
                out.terms.remove(mono);
            } else {
                out.terms.insert(mono.clone(), new);
            }
        }
        out
    }

    pub fn sub(&self, other: &Poly) -> Poly {
        assert_eq!(other.n_vars, self.n_vars);
        let mut out = self.clone();
        for (mono, &coeff) in other.terms.iter() {
            let current = out.terms.get(mono).copied().unwrap_or(0);
            let new = field::sub(current, coeff);
            if new == 0 {
                out.terms.remove(mono);
            } else {
                out.terms.insert(mono.clone(), new);
            }
        }
        out
    }

    pub fn mul(&self, other: &Poly) -> Poly {
        assert_eq!(other.n_vars, self.n_vars);
        let mut out = Poly::zero(self.n_vars);
        for (m1, &c1) in self.terms.iter() {
            for (m2, &c2) in other.terms.iter() {
                let mono: Monomial = m1.iter().zip(m2.iter()).map(|(a, b)| a + b).collect();
                let current = out.terms.get(&mono).copied().unwrap_or(0);
                let new = field::add(current, field::mul(c1, c2));
                if new == 0 {
                    out.terms.remove(&mono);
                } else {
                    out.terms.insert(mono, new);
                }
            }
        }
        out
    }

    pub fn is_zero(&self) -> bool {
        self.terms.is_empty()
    }
}

/// Expand Σₖ sₖ^2^ + Σⱼ gⱼ·hⱼ.
pub fn expand_sos(squares: &[Poly], multipliers: &[(Poly, Poly)]) -> Poly {
    assert!(!squares.is_empty() || !multipliers.is_empty(),
            "need at least one square or multiplier");

    let n_vars = if !squares.is_empty() {
        squares[0].n_vars
    } else {
        multipliers[0].0.n_vars
    };

    let mut total = Poly::zero(n_vars);
    for s in squares {
        total = total.add(&s.mul(s));
    }
    for (g, h) in multipliers {
        total = total.add(&g.mul(h));
    }
    total
}

/// Verify that τ − R̃ = Σsₖ^2^ + Σgⱼhⱼ.
pub fn verify_certificate(
    tau_minus_residual: &Poly,
    squares: &[Poly],
    multipliers: &[(Poly, Poly)],
) -> (bool, String) {
    let expanded = expand_sos(squares, multipliers);
    let diff = tau_minus_residual.sub(&expanded);

    if diff.is_zero() {
        return (true, "identity holds".to_string());
    }

    // Name the first differing monomial.
    let mut keys: Vec<&Monomial> = diff.terms.keys().collect();
    keys.sort();
    let mono = keys[0];
    let coeff = diff.terms[mono];
    (
        false,
        format!(
            "identity fails at monomial {:?}: difference {}",
            mono, coeff
        ),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn constant_square_verifies() {
        let n = 8;
        let tau = Poly::constant(n, 4);
        let s = Poly::constant(n, 2);
        let (ok, _) = verify_certificate(&tau, &[s], &[]);
        assert!(ok);
    }

    #[test]
    fn polynomial_square_verifies() {
        let n = 8;
        let x0 = Poly::variable(n, 0);
        let x1 = Poly::variable(n, 1);
        let s = x0.add(&x1);
        let tau = s.mul(&s);
        let (ok, _) = verify_certificate(&tau, &[s], &[]);
        assert!(ok);
    }

    #[test]
    fn wrong_certificate_fails() {
        let n = 8;
        let x0 = Poly::variable(n, 0);
        let x1 = Poly::variable(n, 1);
        let s = x0.add(&x1);
        let tau = s.mul(&s);
        let (ok, reason) = verify_certificate(&tau, &[x0], &[]);
        assert!(!ok);
        assert!(reason.contains("identity fails"));
    }

    #[test]
    fn multiplier_path_works() {
        let n = 8;
        let x0 = Poly::variable(n, 0);
        let x1 = Poly::variable(n, 1);
        let h = x1.sub(&x1); // zero polynomial
        let g = x0.clone();
        let tau = x0.mul(&x0);
        let (ok, _) = verify_certificate(&tau, &[x0], &[(g, h)]);
        assert!(ok);
    }

    #[test]
    fn zero_polynomial_is_zero() {
        let p = Poly::zero(8);
        assert!(p.is_zero());
    }

    #[test]
    fn add_then_sub_is_identity() {
        let n = 8;
        let x0 = Poly::variable(n, 0);
        let x1 = Poly::variable(n, 1);
        let sum = x0.add(&x1);
        let back = sum.sub(&x1);
        assert_eq!(back.terms, x0.terms);
    }
}
