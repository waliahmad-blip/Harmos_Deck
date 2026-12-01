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
pub mod operator;
pub mod scaling;
pub mod threshold;
pub mod leverrier;
pub mod newton;
pub mod eigenpair;
pub mod range;
pub mod sos;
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

#[pymodule]
fn harmos_kun_rs(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(operator_entries_json, m)?)?;
    m.add_function(wrap_pyfunction!(operator_nnz, m)?)?;
    Ok(())
}
