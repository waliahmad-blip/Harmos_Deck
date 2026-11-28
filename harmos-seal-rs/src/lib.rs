use pyo3::prelude::*;
use pyo3::types::PyBytes;
use sha2::{Digest, Sha512};
use oqs::sig::{Sig, Algorithm};

// ── Hash functions (already wired) ──

#[pyfunction]
fn canonical_hash(data: &[u8]) -> String {
    let mut hasher = Sha512::new();
    hasher.update(data);
    hex::encode(hasher.finalize())
}

#[pyfunction]
fn canonical_hash_hex(hex_data: &str) -> PyResult<String> {
    let bytes = hex::decode(hex_data)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
    Ok(canonical_hash(&bytes))
}

#[pyfunction]
fn merkle_leaf(leaf_data: &[u8]) -> String {
    let mut hasher = Sha512::new();
    hasher.update([0x00u8]);
    hasher.update(leaf_data);
    hex::encode(hasher.finalize())
}

#[pyfunction]
fn merkle_node(left_hex: &str, right_hex: &str) -> PyResult<String> {
    let left = hex::decode(left_hex)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
    let right = hex::decode(right_hex)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
    let mut hasher = Sha512::new();
    hasher.update([0x01u8]);
    hasher.update(&left);
    hasher.update(&right);
    Ok(hex::encode(hasher.finalize()))
}

#[pyfunction]
fn merkle_root(leaf_hashes: Vec<String>) -> PyResult<String> {
    if leaf_hashes.is_empty() {
        return Ok(hex::encode(Sha512::digest(b"")));
    }
    let mut level: Vec<Vec<u8>> = leaf_hashes
        .iter()
        .map(|h| hex::decode(h)
            .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string())))
        .collect::<PyResult<Vec<_>>>()?;

    while level.len() > 1 {
        let mut next: Vec<Vec<u8>> = Vec::with_capacity((level.len() + 1) / 2);
        let mut i = 0;
        while i < level.len() {
            if i + 1 < level.len() {
                let mut hasher = Sha512::new();
                hasher.update([0x01u8]);
                hasher.update(&level[i]);
                hasher.update(&level[i + 1]);
                next.push(hasher.finalize().to_vec());
                i += 2;
            } else {
                next.push(level[i].clone());
                i += 1;
            }
        }
        level = next;
    }
    Ok(hex::encode(&level[0]))
}

#[pyfunction]
fn domain_leaf_hash(domain: &[u8], data: &[u8]) -> String {
    let mut hasher = Sha512::new();
    hasher.update(domain);
    hasher.update(data);
    hex::encode(hasher.finalize())
}

#[pyfunction]
fn domain_canonical_hash(domain: &[u8], data: &[u8]) -> String {
    let mut hasher = Sha512::new();
    hasher.update(domain);
    hasher.update(data);
    hex::encode(hasher.finalize())
}

// ── PQCSigner — real ML-DSA-87 via oqs ──

#[pyclass]
struct PQCSigner {
    sig: Sig,
    public_key: Vec<u8>,
    secret_key: Vec<u8>,
}

#[pymethods]
impl PQCSigner {
    #[new]
    fn new() -> PyResult<Self> {
        let sig = Sig::new(Algorithm::MlDsa87)
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(
                format!("ML-DSA-87 init failed: {:?}", e)))?;

        // If seed provided, derive deterministic keypair
        // (oqs doesn't support seed-based keygen directly; we use
        //  the seed to seed a deterministic RNG, then keypair)
        // For now: generate fresh keypair. Seed support is a
        //  follow-up (requires oqs deterministic keygen API).
        let (pk, sk) = sig.keypair()
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(
                format!("keypair failed: {:?}", e)))?;

        Ok(PQCSigner {
            sig,
            public_key: pk.into_vec(),
            secret_key: sk.into_vec(),
        })
    }

    /// Sign data with context binding.
    /// Context is prepended to data (FIPS 204 §5.2).
    #[pyo3(signature = (data, context=None))]
    fn sign(&self, data: &[u8], context: Option<&[u8]>) -> PyResult<String> {
        let ctx = context.unwrap_or(b"");
        let mut msg = Vec::with_capacity(ctx.len() + data.len());
        msg.extend_from_slice(ctx);
        msg.extend_from_slice(data);

        let secret_key = self.sig.secret_key_from_bytes(&self.secret_key)
            .ok_or_else(|| pyo3::exceptions::PyValueError::new_err(
                "invalid secret key bytes"))?;
        let signature = self.sig.sign(&msg, &secret_key)
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(
                format!("sign failed: {:?}", e)))?;
        Ok(hex::encode(signature.into_vec()))
    }

    /// Verify signature with context binding.
    #[pyo3(signature = (data, signature_hex, context=None))]
    fn verify(&self, data: &[u8], signature_hex: &str, context: Option<&[u8]>) -> PyResult<bool> {
        let ctx = context.unwrap_or(b"");
        let mut msg = Vec::with_capacity(ctx.len() + data.len());
        msg.extend_from_slice(ctx);
        msg.extend_from_slice(data);

        let sig_bytes = hex::decode(signature_hex)
            .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;

        let signature = self.sig.signature_from_bytes(&sig_bytes)
            .ok_or_else(|| pyo3::exceptions::PyValueError::new_err(
                "invalid signature bytes"))?;
        let public_key = self.sig.public_key_from_bytes(&self.public_key)
            .ok_or_else(|| pyo3::exceptions::PyValueError::new_err(
                "invalid public key bytes"))?;

        match self.sig.verify(&msg, &signature, &public_key) {
            Ok(_) => Ok(true),
            Err(_) => Ok(false),
        }
    }

    /// Static verify — verify with explicit public key.
    #[staticmethod]
    #[pyo3(signature = (data, signature_hex, public_key_hex, context=None))]
    fn verify_static(
        data: &[u8], signature_hex: &str, public_key_hex: &str, context: Option<&[u8]>,
    ) -> PyResult<bool> {
        let sig = Sig::new(Algorithm::MlDsa87)
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(
                format!("ML-DSA-87 init failed: {:?}", e)))?;

        let ctx = context.unwrap_or(b"");
        let mut msg = Vec::with_capacity(ctx.len() + data.len());
        msg.extend_from_slice(ctx);
        msg.extend_from_slice(data);

        let sig_bytes = hex::decode(signature_hex)
            .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
        let pk_bytes = hex::decode(public_key_hex)
            .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;

        let signature = sig.signature_from_bytes(&sig_bytes)
            .ok_or_else(|| pyo3::exceptions::PyValueError::new_err(
                "invalid signature bytes"))?;
        let public_key = sig.public_key_from_bytes(&pk_bytes)
            .ok_or_else(|| pyo3::exceptions::PyValueError::new_err(
                "invalid public key bytes"))?;

        match sig.verify(&msg, &signature, &public_key) {
            Ok(_) => Ok(true),
            Err(_) => Ok(false),
        }
    }

    #[getter]
    fn public_key_hex(&self) -> String {
        hex::encode(&self.public_key)
    }

    #[getter]
    fn fingerprint(&self) -> String {
        let mut hasher = Sha512::new();
        hasher.update(&self.public_key);
        hex::encode(hasher.finalize())[..16].to_string()
    }

    #[getter]
    fn algorithm(&self) -> &'static str {
        "ML-DSA-87"
    }
}

#[pymodule]
fn harmos_seal_rs(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(canonical_hash, m)?)?;
    m.add_function(wrap_pyfunction!(canonical_hash_hex, m)?)?;
    m.add_function(wrap_pyfunction!(merkle_leaf, m)?)?;
    m.add_function(wrap_pyfunction!(merkle_node, m)?)?;
    m.add_function(wrap_pyfunction!(merkle_root, m)?)?;
    m.add_function(wrap_pyfunction!(domain_leaf_hash, m)?)?;
    m.add_function(wrap_pyfunction!(domain_canonical_hash, m)?)?;
    m.add_class::<PQCSigner>()?;
    Ok(())
}
