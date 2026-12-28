//! harmos_kun_rs — the KUN-PQ prover, in Rust.
//!
//! Python is the reference. This crate is the prover. A differential test
//! proves they agree byte-for-byte on every input class.
//!
//! WHAT IS HERE
//!     field.rs     — KoalaBear arithmetic, one prime, one reduction
//!     sparse.rs    — SparseMatrix, the operator's storage
//!     operator.rs  — the six operator terms and the assembly
//!
//! WHAT IS NOT HERE YET
//!     Section 2 (Leverrier–Faddeev), Section 3 (Newton identities),
//!     Section 4 (eigenpair residual), Section 5 (fixed-point range
//!     discipline), Section 6 (convergence certificates). Each is drawn
//!     after the founder reads the previous one.

use pyo3::prelude::*;

pub mod field;
pub mod folded_prover;
pub mod folding;
pub mod transcript;
pub mod poseidon2_hb;
pub mod blake3;
pub mod operator;
pub mod scaling;
pub mod threshold;
pub mod leverrier;
pub mod newton;
pub mod eigenpair;
pub mod range;
pub mod sos;
pub mod r1cs;
pub mod sparse;

use operator::OperatorParams;
use sparse::SparseMatrix;

/// Assemble the operator and return its non-zero entries as JSON.
///
/// The interface is JSON-in, JSON-out so the Python differential test can
/// compare without a shared struct definition. The output is sorted, so two
/// runs produce identical bytes.
#[pyfunction]
fn operator_entries_json(n: usize, params_json: &str) -> PyResult<String> {
    #[derive(serde::Deserialize)]
    struct Params {
        laplacian_coeff: u32,
        w0: u32,
        w1: u32,
        #[serde(default)]
        free_entries: Vec<(usize, usize, u32)>,
        kick: u32,
        m_sites: usize,
        g1: u32, g2: u32, g3: u32,
        s1: u32, s2: u32, s3: u32,
        a1: u32, a2: u32,
    }

    let p: Params = serde_json::from_str(params_json)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("params: {}", e)))?;

    let params = OperatorParams {
        laplacian_coeff: p.laplacian_coeff,
        w0: p.w0,
        w1: p.w1,
        free_entries: p.free_entries,
        kick: p.kick,
        m_sites: p.m_sites,
        g1: p.g1, g2: p.g2, g3: p.g3,
        s1: p.s1, s2: p.s2, s3: p.s3,
        a1: p.a1, a2: p.a2,
    };

    let k: SparseMatrix = operator::assemble_operator(n, &params);
    let entries = k.sorted_entries();

    let out = serde_json::json!({
        "dim": k.dim,
        "nnz": k.nnz(),
        "entries": entries,
    });

    Ok(out.to_string())
}

/// The non-zero count only. Cheaper than the full entries when the test
/// only needs to compare sizes.
#[pyfunction]
fn operator_nnz(n: usize, params_json: &str) -> PyResult<usize> {
    #[derive(serde::Deserialize)]
    struct Params {
        laplacian_coeff: u32,
        w0: u32,
        w1: u32,
        #[serde(default)]
        free_entries: Vec<(usize, usize, u32)>,
        kick: u32,
        m_sites: usize,
        g1: u32, g2: u32, g3: u32,
        s1: u32, s2: u32, s3: u32,
        a1: u32, a2: u32,
    }

    let p: Params = serde_json::from_str(params_json)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("params: {}", e)))?;

    let params = OperatorParams {
        laplacian_coeff: p.laplacian_coeff,
        w0: p.w0,
        w1: p.w1,
        free_entries: p.free_entries,
        kick: p.kick,
        m_sites: p.m_sites,
        g1: p.g1, g2: p.g2, g3: p.g3,
        s1: p.s1, s2: p.s2, s3: p.s3,
        a1: p.a1, a2: p.a2,
    };

    Ok(operator::assemble_operator(n, &params).nnz())
}

/// Section 23 generator bridge: Rust profile_for(Q) as JSON, Python is the oracle.
#[pyfunction]
fn profile_scale_json(q_target: u64, grinding: u64, l: f64, query_cap: u64) -> PyResult<String> {
    match crate::profile_scale::profile_for(q_target, grinding, l, query_cap) {
        Ok(p) => serde_json::to_string(&p)
            .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("profile_scale: {}", e))),
        Err(e) => Err(pyo3::exceptions::PyValueError::new_err(e)),
    }
}

#[pymodule]
fn harmos_kun_rs(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(operator_entries_json, m)?)?;
    m.add_function(wrap_pyfunction!(profile_scale_json, m)?)?;
    m.add_function(wrap_pyfunction!(operator_nnz, m)?)?;
    m.add_function(wrap_pyfunction!(power_sums_json, m)?)?;
    m.add_function(wrap_pyfunction!(newton_coefficients_json, m)?)?;
    m.add_function(wrap_pyfunction!(eigenpair_residual_json, m)?)?;
    m.add_function(wrap_pyfunction!(range_check_json, m)?)?;
    m.add_function(wrap_pyfunction!(prove_reduction_json, m)?)?;
    m.add_function(wrap_pyfunction!(sos_verify_json, m)?)?;
    m.add_function(wrap_pyfunction!(r1cs_matmul_cell_check, m)?)?;
    m.add_function(wrap_pyfunction!(r1cs_purity_check, m)?)?;
    m.add_function(wrap_pyfunction!(r1cs_power_sums_check, m)?)?;
    Ok(())
}

// ═══════════════════════════════════════════════════════════════════════════
// Sections 2-6 — the pyo3 bridge
// ═══════════════════════════════════════════════════════════════════════════
//
// JSON in, JSON out. The Python differential test compares without a shared
// struct definition. Every function returns a sorted, deterministic result.

/// Section 2: power sums p_k = Tr(ρ^k).
#[pyfunction]
fn power_sums_json(rho_json: &str, d: usize) -> PyResult<String> {
    use crate::leverrier::power_sums;

    let rho: Vec<Vec<(f64, f64)>> = serde_json::from_str(rho_json)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("rho: {}", e)))?;

    let sums = power_sums(&rho, d);
    let out: Vec<(f64, f64)> = sums;
    Ok(serde_json::to_string(&out).unwrap())
}

/// Section 3: Newton's identities → characteristic polynomial.
#[pyfunction]
fn newton_coefficients_json(power_sums_json: &str, d: usize) -> PyResult<String> {
    use crate::newton::char_poly_from_newton;

    let p: Vec<(f64, f64)> = serde_json::from_str(power_sums_json)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("power_sums: {}", e)))?;

    let coeffs = char_poly_from_newton(&p, d);
    let out: Vec<(f64, f64)> = coeffs;
    Ok(serde_json::to_string(&out).unwrap())
}

/// Section 4: eigenpair residual Mv − λv.
#[pyfunction]
fn eigenpair_residual_json(
    m_json: &str,
    v_json: &str,
    lam_re: f64,
    lam_im: f64,
) -> PyResult<String> {
    use crate::eigenpair::eigenpair_residual;

    let m: Vec<Vec<(f64, f64)>> = serde_json::from_str(m_json)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("m: {}", e)))?;
    let v: Vec<(f64, f64)> = serde_json::from_str(v_json)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("v: {}", e)))?;

    let r = eigenpair_residual(&m, &v, (lam_re, lam_im));
    let out: Vec<(f64, f64)> = r;
    Ok(serde_json::to_string(&out).unwrap())
}

/// Section 5: range check. Returns (ok, limbs).
#[pyfunction]
fn range_check_json(value: u64, max_bits: u32) -> PyResult<String> {
    use crate::range::range_check;

    let (ok, limbs) = range_check(value, max_bits);
    let out = serde_json::json!({ "ok": ok, "limbs": limbs });
    Ok(out.to_string())
}

/// Section 5: reduction proof. Returns (quotient, remainder).
#[pyfunction]
fn prove_reduction_json(product: u64, modulus: u64) -> PyResult<String> {
    use crate::range::prove_reduction;

    let (q, r) = prove_reduction(product, modulus);
    let out = serde_json::json!({ "quotient": q, "remainder": r });
    Ok(out.to_string())
}

/// Section 6: SOS verification. Returns (ok, reason).
#[pyfunction]
fn sos_verify_json(
    tau_json: &str,
    squares_json: &str,
    multipliers_json: &str,
) -> PyResult<String> {
    use crate::sos::{verify_certificate, Poly};

    #[derive(serde::Deserialize)]
    struct PolyWire {
        n_vars: usize,
        terms: Vec<(Vec<u32>, u32)>,
    }

    fn to_poly(w: &PolyWire) -> Poly {
        let mut p = Poly::zero(w.n_vars);
        for (mono, coeff) in &w.terms {
            p.terms.insert(mono.clone(), *coeff);
        }
        p
    }

    let tau_w: PolyWire = serde_json::from_str(tau_json)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("tau: {}", e)))?;
    let squares_w: Vec<PolyWire> = serde_json::from_str(squares_json)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("squares: {}", e)))?;
    let mults_w: Vec<(PolyWire, PolyWire)> = serde_json::from_str(multipliers_json)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("multipliers: {}", e)))?;

    let tau = to_poly(&tau_w);
    let squares: Vec<Poly> = squares_w.iter().map(to_poly).collect();
    let multipliers: Vec<(Poly, Poly)> = mults_w
        .iter()
        .map(|(g, h)| (to_poly(g), to_poly(h)))
        .collect();

    let (ok, reason) = verify_certificate(&tau, &squares, &multipliers);
    let out = serde_json::json!({ "ok": ok, "reason": reason });
    Ok(out.to_string())
}

// ═══════════════════════════════════════════════════════════════════════════
// R1CS — the bridge
// ═══════════════════════════════════════════════════════════════════════════

#[pyfunction]
fn r1cs_matmul_cell_check(
    a_json: &str,
    b_json: &str,
    products_json: &str,
    sum_value: u32,
) -> PyResult<bool> {
    use crate::r1cs::{matmul_cell, R1CS, WitnessBuilder};

    let a: Vec<u32> = serde_json::from_str(a_json)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("a: {}", e)))?;
    let b: Vec<u32> = serde_json::from_str(b_json)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("b: {}", e)))?;
    let products: Vec<u32> = serde_json::from_str(products_json)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("products: {}", e)))?;

    let mut w = WitnessBuilder::new();
    let a_vars = w.alloc_many(&a);
    let b_vars = w.alloc_many(&b);
    let mut r = R1CS::new();
    let c = matmul_cell(&mut r, &mut w, &a_vars, &b_vars, 2, 0, 0, "matmul");

    // Set the intermediate products and the sum.
    for (i, p) in products.iter().enumerate() {
        // Index 0 is the constant 1, so products start at 1 + len(a) + len(b).
        w.values[1 + a_vars.len() + b_vars.len() + i] = *p;
    }
    w.values[c as usize] = sum_value;

    Ok(r.check(&w.values).is_ok())
}

#[pyfunction]
fn r1cs_purity_check(
    rho_re_json: &str,
    rho_im_json: &str,
    d: usize,
) -> PyResult<String> {
    use crate::r1cs::{purity_constraints, R1CS, WitnessBuilder};

    let rho_re: Vec<Vec<u32>> = serde_json::from_str(rho_re_json)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("rho_re: {}", e)))?;
    let rho_im: Vec<Vec<u32>> = serde_json::from_str(rho_im_json)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("rho_im: {}", e)))?;

    let mut w = WitnessBuilder::new();
    let mut r = R1CS::new();
    let purity_var = purity_constraints(&mut r, &mut w, &rho_re, &rho_im, d);

    match r.check(&w.values) {
        Ok(()) => Ok(serde_json::json!({
            "ok": true,
            "purity": w.values[purity_var as usize],
            "constraints": r.num_constraints(),
        }).to_string()),
        Err(e) => Ok(serde_json::json!({
            "ok": false,
            "error": e,
            "constraints": r.num_constraints(),
        }).to_string()),
    }
}

#[pyfunction]
fn r1cs_power_sums_check(
    rho_re_json: &str,
    rho_im_json: &str,
    d: usize,
) -> PyResult<String> {
    use crate::r1cs::{power_sums_constraints, R1CS, WitnessBuilder};

    let rho_re: Vec<Vec<u32>> = serde_json::from_str(rho_re_json)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("rho_re: {}", e)))?;
    let rho_im: Vec<Vec<u32>> = serde_json::from_str(rho_im_json)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("rho_im: {}", e)))?;

    let mut w = WitnessBuilder::new();
    let mut r = R1CS::new();
    let p_vars = power_sums_constraints(&mut r, &mut w, &rho_re, &rho_im, d);

    match r.check(&w.values) {
        Ok(()) => {
            let p_vals: Vec<u32> = p_vars.iter().map(|&v| w.values[v as usize]).collect();
            Ok(serde_json::json!({
                "ok": true,
                "power_sums": p_vals,
                "constraints": r.num_constraints(),
            }).to_string())
        }
        Err(e) => Ok(serde_json::json!({
            "ok": false,
            "error": e,
            "constraints": r.num_constraints(),
        }).to_string()),
    }
}

pub mod section2_power_sums_r1cs;

pub mod section2_spectral_verify_r1cs;

pub mod section3_newton_r1cs;

pub mod section4_eigenpair_r1cs;

pub mod section5_range_r1cs;

pub mod section5_lookup_argument;

pub mod biorthogonality_r1cs;

pub mod zk_blinding;

pub mod sha256;

pub mod fri;

pub mod cross_field;

pub mod sha512;

pub mod section6_sos_r1cs;

pub mod challenge_sites;
pub mod challenge_sites_v3;

pub mod batched;

pub mod batched_r1cs;

pub mod recursion;

pub mod accumulate;

pub mod wide_digest1536;
pub mod kun_digest;
pub mod wide_digest2048;
pub mod wide_digest2304;
pub mod wide_digest6144;
pub mod ext_field254;
pub mod wide_digest12032;
pub mod ext_field768;
pub mod wide_digest30208;
pub mod wide_digest60160;
pub mod merkle60160;
pub mod profile_kun10000;
pub mod challenge_sites768;
pub mod fold768;
pub mod merkle30208;
pub mod profile_kun2000;
pub mod profile_scale;
pub mod h1_h2a_record;
pub mod merkle6144;
pub mod fri2000;
pub mod fri10000;
pub mod fri10000_compact;
pub mod fri2000_compact;
pub mod ext_field34;
pub mod ext_field128;
pub mod fold128;
pub mod challenge_sites_ext34;
pub mod challenge_sites128;
pub mod batched_v4;
pub mod batched_v4_lifted;
pub mod fri_ext;
pub mod fri_lifted;
pub mod fri_lifted_deep;

pub mod rung;
