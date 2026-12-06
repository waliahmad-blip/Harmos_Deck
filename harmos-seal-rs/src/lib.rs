use pyo3::prelude::*;

pub mod merkle_tree;
pub mod revocation_list;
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
    hex::encode(crate::merkle_tree::leaf_hash(leaf_data))
}

#[pyfunction]
fn merkle_node(left_hex: &str, right_hex: &str) -> PyResult<String> {
    let left = hex::decode(left_hex)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
    let right = hex::decode(right_hex)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
    let mut l = [0u8; 64];
    let mut r = [0u8; 64];
    if left.len() != 64 || right.len() != 64 {
        return Err(pyo3::exceptions::PyValueError::new_err(
            "merkle_node needs two 64-byte hashes"));
    }
    l.copy_from_slice(&left);
    r.copy_from_slice(&right);
    Ok(hex::encode(crate::merkle_tree::node_hash(&l, &r)))
}

#[pyfunction]
fn merkle_root(leaf_hashes: Vec<String>) -> PyResult<String> {
    if leaf_hashes.is_empty() {
        return Ok(hex::encode(Sha512::digest(
            crate::merkle_tree::DOMAIN_EMPTY)));
    }
    let mut level: Vec<[u8; 64]> = Vec::with_capacity(leaf_hashes.len());
    for h in &leaf_hashes {
        let raw = hex::decode(h)
            .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
        if raw.len() != 64 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "merkle_root needs 64-byte leaf hashes"));
        }
        let mut buf = [0u8; 64];
        buf.copy_from_slice(&raw);
        level.push(buf);
    }
    while level.len() > 1 {
        let mut next: Vec<[u8; 64]> = Vec::with_capacity((level.len() + 1) / 2);
        let mut i = 0;
        while i < level.len() {
            if i + 1 < level.len() {
                next.push(crate::merkle_tree::node_hash(&level[i], &level[i + 1]));
                i += 2;
            } else {
                next.push(level[i]);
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
        // liboqs does the FIPS 204 §5.2 encoding internally when the context
        // API is used. Manual prepending produced a different byte string and
        // every cross-implementation signature failed. Use the native API.
        let secret_key = self.sig.secret_key_from_bytes(&self.secret_key)
            .ok_or_else(|| pyo3::exceptions::PyValueError::new_err(
                "invalid secret key bytes"))?;
        let signature = match context {
            Some(ctx) if !ctx.is_empty() => {
                self.sig.sign_with_ctx_str(data, ctx, &secret_key)
                    .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(
                        format!("sign_with_ctx_str failed: {:?}", e)))?
            }
            _ => {
                self.sig.sign(data, &secret_key)
                    .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(
                        format!("sign failed: {:?}", e)))?
            }
        };
        Ok(hex::encode(signature.into_vec()))
    }

    /// Verify signature with context binding.
    #[pyo3(signature = (data, signature_hex, context=None))]
    fn verify(&self, data: &[u8], signature_hex: &str, context: Option<&[u8]>) -> PyResult<bool> {
        let sig_bytes = hex::decode(signature_hex)
            .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
        let signature = self.sig.signature_from_bytes(&sig_bytes)
            .ok_or_else(|| pyo3::exceptions::PyValueError::new_err(
                "invalid signature bytes"))?;
        let public_key = self.sig.public_key_from_bytes(&self.public_key)
            .ok_or_else(|| pyo3::exceptions::PyValueError::new_err(
                "invalid public key bytes"))?;

        let result = match context {
            Some(ctx) if !ctx.is_empty() => {
                self.sig.verify_with_ctx_str(data, &signature, ctx, &public_key)
            }
            _ => self.sig.verify(data, &signature, &public_key),
        };
        Ok(result.is_ok())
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

        let result = match context {
            Some(ctx) if !ctx.is_empty() => {
                sig.verify_with_ctx_str(data, &signature, ctx, &public_key)
            }
            _ => sig.verify(data, &signature, &public_key),
        };
        Ok(result.is_ok())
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
    m.add_function(wrap_pyfunction!(canonical_json_bytes, m)?)?;
    m.add_function(wrap_pyfunction!(revocation_body_digest, m)?)?;
    m.add_function(wrap_pyfunction!(revocation_signed_bytes, m)?)?;
    m.add_class::<PQCSigner>()?;
    m.add_class::<revocation_list::PyRevocationList>()?;
    Ok(())
}

// ═══════════════════════════════════════════════════════════════════════════
// canonical_json_bytes — the seal layer's one byte representation
// ═══════════════════════════════════════════════════════════════════════════
//
// Contract, inherited from the Python implementation and not negotiable:
//   - object keys emitted in sorted order
//   - separators compact: "," and ":" with no whitespace
//   - strings escape to ASCII (\uXXXX for anything >= 0x7f)
//   - booleans REFUSED (platform repr drift)
//   - floats REFUSED (their repr is platform history)
//   - None becomes the literal null
//   - unknown types REFUSED
//
// The differential test proves byte-identity against the Python path for
// every input class. A mismatch names the input, so a divergence is found
// here rather than in a signed receipt.

use pyo3::exceptions::PyRuntimeError;
use pyo3::types::{PyBool, PyDict, PyFloat, PyInt, PyList, PyString, PyTuple};

pub(crate) fn escape_ascii(s: &str, out: &mut Vec<u8>) {
    out.push(b'"');
    for ch in s.chars() {
        match ch {
            '"' => out.extend_from_slice(b"\\\""),
            '\\' => out.extend_from_slice(b"\\\\"),
            '\n' => out.extend_from_slice(b"\\n"),
            '\r' => out.extend_from_slice(b"\\r"),
            '\t' => out.extend_from_slice(b"\\t"),
            '\u{08}' => out.extend_from_slice(b"\\b"),
            '\u{0c}' => out.extend_from_slice(b"\\f"),
            c if (c as u32) < 0x20 => {
                out.extend_from_slice(format!("\\u{:04x}", c as u32).as_bytes())
            }
            c if (c as u32) < 0x7f => out.push(c as u8),
            c => {
                let cp = c as u32;
                if cp <= 0xFFFF {
                    out.extend_from_slice(format!("\\u{:04x}", cp).as_bytes())
                } else {
                    let v = cp - 0x10000;
                    let hi = 0xD800 + (v >> 10);
                    let lo = 0xDC00 + (v & 0x3FF);
                    out.extend_from_slice(format!("\\u{:04x}\\u{:04x}", hi, lo).as_bytes())
                }
            }
        }
    }
    out.push(b'"');
}

/// Raise the SAME exception class Python raises (CanonicalJsonError),
/// not a plain ValueError. A caller doing `except CanonicalJsonError`
/// must catch both implementations' refusals — otherwise the seal
/// layer's error handling silently differs between Python and Rust.
fn canonical_error(obj: &Bound<'_, PyAny>, msg: &str) -> PyErr {
    // pyo3 0.22: Python::import_bound, not Python::import.
    // The fallback is PyRuntimeError, NOT PyValueError — CanonicalJsonError
    // is a SUBCLASS of ValueError, so falling back to the parent would make
    // `except CanonicalJsonError` miss the error again (the exact bug this
    // helper exists to fix).
    let py = obj.py();
    match py
        .import_bound("harmos.lib.merkle")
        .and_then(|m| m.getattr("CanonicalJsonError"))
        .and_then(|cls| cls.call1((msg,)))
    {
        Ok(exc) => PyErr::from_value_bound(exc),
        Err(e) => PyRuntimeError::new_err(format!(
            "CanonicalJsonError unavailable ({}); original: {}",
            e, msg
        )),
    }
}

fn encode_value(obj: &Bound<'_, PyAny>, out: &mut Vec<u8>) -> PyResult<()> {
    if obj.is_none() {
        out.extend_from_slice(b"null");
        return Ok(());
    }
    if obj.is_instance_of::<PyBool>() {
        return Err(canonical_error(obj, "booleans are outside the canonical receipt vocabulary"));
    }
    if let Ok(s) = obj.downcast::<PyString>() {
        escape_ascii(&s.to_string_lossy(), out);
        return Ok(());
    }
    if obj.is_instance_of::<PyFloat>() {
        return Err(canonical_error(obj, "float has no canonical JSON encoding"));
    }
    if let Ok(i) = obj.downcast::<PyInt>() {
        out.extend_from_slice(i.to_string().as_bytes());
        return Ok(());
    }
    if let Ok(l) = obj.downcast::<PyList>() {
        out.push(b'[');
        for (idx, item) in l.iter().enumerate() {
            if idx > 0 { out.push(b','); }
            encode_value(&item, out)?;
        }
        out.push(b']');
        return Ok(());
    }
    if let Ok(t) = obj.downcast::<PyTuple>() {
        out.push(b'[');
        for (idx, item) in t.iter().enumerate() {
            if idx > 0 { out.push(b','); }
            encode_value(&item, out)?;
        }
        out.push(b']');
        return Ok(());
    }
    if let Ok(d) = obj.downcast::<PyDict>() {
        let mut keys: Vec<String> = Vec::with_capacity(d.len());
        for (k, _v) in d.iter() {
            let ks = k.downcast::<PyString>().map_err(|_| {
                canonical_error(obj, "mapping keys must be str")
            })?;
            keys.push(ks.to_string_lossy().to_string());
        }
        keys.sort();
        out.push(b'{');
        for (idx, key) in keys.iter().enumerate() {
            if idx > 0 { out.push(b','); }
            escape_ascii(key, out);
            out.push(b':');
            let v = d.get_item(key.as_str())?
                .ok_or_else(|| canonical_error(obj, "object key vanished mid-encode"))?;
            encode_value(&v, out)?;
        }
        out.push(b'}');
        return Ok(());
    }
    let type_name = obj.get_type().name()?.to_string_lossy().to_string();
    Err(canonical_error(
        obj,
        &format!("{} has no canonical JSON encoding", type_name),
    ))
}

fn encode_canonical(value: &Bound<'_, PyAny>) -> PyResult<Vec<u8>> {
    let mut out: Vec<u8> = Vec::with_capacity(256);
    encode_value(value, &mut out)?;
    Ok(out)
}

#[pyfunction]
fn canonical_json_bytes(value: &Bound<'_, PyAny>) -> PyResult<Vec<u8>> {
    encode_canonical(value)
}

#[cfg(test)]
mod canonical_json_tests {
    use std::sync::Once;

    static INIT: Once = Once::new();

    fn init() {
        INIT.call_once(|| {
            pyo3::prepare_freethreaded_python();
        });
    }

    use super::encode_canonical;
    use pyo3::prelude::*;
    use pyo3::types::{PyDict, PyList, PyString};

    #[test]
    fn null_encodes() {
        Python::with_gil(|py| {
            assert_eq!(encode_canonical(py.None().bind(py)).unwrap(), b"null");
        });
    }

    #[test]
    fn int_encodes() {
        Python::with_gil(|py| {
            let v: i64 = 123;
            let obj = v.into_py(py);
            assert_eq!(encode_canonical(obj.bind(py)).unwrap(), b"123");
        });
    }

    #[test]
    fn string_ascii() {
        Python::with_gil(|py| {
            let v = PyString::new_bound(py, "abc");
            assert_eq!(encode_canonical(v.as_any()).unwrap(), b"\"abc\"");
        });
    }

    #[test]
    fn string_unicode_escaped() {
        Python::with_gil(|py| {
            let v = PyString::new_bound(py, "\u{00e9}");
            assert_eq!(encode_canonical(v.as_any()).unwrap(), b"\"\\u00e9\"");
        });
    }

    #[test]
    fn string_emoji_surrogate_pair() {
        Python::with_gil(|py| {
            let v = PyString::new_bound(py, "\u{1f510}");
            assert_eq!(
                encode_canonical(v.as_any()).unwrap(),
                b"\"\\ud83d\\udd10\""
            );
        });
    }

    #[test]
    fn list_encodes() {
        Python::with_gil(|py| {
            let l = PyList::new_bound(py, [1i64, 2, 3]);
            assert_eq!(encode_canonical(l.as_any()).unwrap(), b"[1,2,3]");
        });
    }

    #[test]
    fn dict_sorted() {
        Python::with_gil(|py| {
            let d = PyDict::new_bound(py);
            d.set_item("b", 1i64).unwrap();
            d.set_item("a", 2i64).unwrap();
            assert_eq!(
                encode_canonical(d.as_any()).unwrap(),
                b"{\"a\":2,\"b\":1}"
            );
        });
    }

    #[test]
    fn bool_refused() {
        Python::with_gil(|py| {
            let v: bool = true;
            let obj = v.into_py(py);
            assert!(encode_canonical(obj.bind(py)).is_err());
        });
    }

    #[test]
    fn float_refused() {
        Python::with_gil(|py| {
            let v: f64 = 1.5;
            let obj = v.into_py(py);
            assert!(encode_canonical(obj.bind(py)).is_err());
        });
    }

    #[test]
    fn nested_roundtrip() {
        Python::with_gil(|py| {
            let d = PyDict::new_bound(py);
            let inner = PyDict::new_bound(py);
            inner.set_item("y", 1i64).unwrap();
            d.set_item("x", inner).unwrap();
            assert_eq!(
                encode_canonical(d.as_any()).unwrap(),
                b"{\"x\":{\"y\":1}}"
            );
        });
    }
}

// ═══════════════════════════════════════════════════════════════════════════
// RevocationList — the two functions Python needs
// ═══════════════════════════════════════════════════════════════════════════
//
// Python owns the signing (PQCSigner). Rust owns the canonical bytes and the
// digest, so the two implementations can be compared without either signing.
// A differential test proves byte-identity; the signature follows from it.

pub(crate) fn revocation_error(py: Python<'_>, msg: &str) -> PyErr {
    // Raise the SAME class Python raises (RevocationError). The fallback is
    // PyRuntimeError, NOT PyValueError — RevocationError is a SUBCLASS of
    // ValueError, so a parent fallback would make `except RevocationError`
    // miss the error (the port-1 trap, repeated).
    match py
        .import_bound("harmos.lib.revocation")
        .and_then(|m| m.getattr("RevocationError"))
        .and_then(|cls| cls.call1((msg,)))
    {
        Ok(exc) => PyErr::from_value_bound(exc),
        Err(e) => PyRuntimeError::new_err(format!(
            "RevocationError unavailable ({}); original: {}", e, msg)),
    }
}

#[pyfunction]
fn revocation_body_digest(
    py: Python<'_>,
    schema_version: &str,
    algorithm: &str,
    digest_algorithm: &str,
    key_class: &str,
    plane: &str,
    sequence: i64,
    issued_at: i64,
    expires_at: i64,
    entries_json: &str,
) -> PyResult<String> {
    let list = crate::revocation_list::build_validated(
        schema_version, algorithm, digest_algorithm, key_class, plane,
        sequence, issued_at, expires_at, entries_json,
    ).map_err(|e| revocation_error(py, &e))?;
    Ok(list.body_digest_hex())
}

#[pyfunction]
fn revocation_signed_bytes(
    py: Python<'_>,
    schema_version: &str,
    algorithm: &str,
    digest_algorithm: &str,
    key_class: &str,
    plane: &str,
    sequence: i64,
    issued_at: i64,
    expires_at: i64,
    entries_json: &str,
) -> PyResult<Vec<u8>> {
    let list = crate::revocation_list::build_validated(
        schema_version, algorithm, digest_algorithm, key_class, plane,
        sequence, issued_at, expires_at, entries_json,
    ).map_err(|e| revocation_error(py, &e))?;
    Ok(list.signed_bytes())
}
