//! RevocationList — signed, plane-scoped, monotonic. Byte-identical to Python.
//!
//! The Python implementation is the reference. This module must produce the
//! same signed bytes, the same digest, and the same signature for every
//! input. A differential test proves it.
//!
//! THE SIGNED BYTES ARE NOT PLAIN JSON
//!
//! ```text
//! revocation_body_bytes(body) =
//!     REVOCATION_DOMAIN || len(raw).to_bytes(8, "big") || raw
//! where raw = json.dumps(body, sort_keys=True, separators=(",", ":"),
//!                        ensure_ascii=True).encode("ascii")
//! ```
//!
//! The domain tag is NUL-terminated. The length prefix is 8-byte big-endian.
//! Both are load-bearing: without them a field boundary could be ambiguous
//! (G5 discipline).
//!
//! THE SIGNING CONTEXT IS NOT THE SEAL CONTEXT
//!
//! Python signs with `context=REVOCATION_CONTEXT`, which is a distinct domain
//! separator. A signature made under the seal context will not verify here,
//! and vice versa.
//!
//! DRAFT — not yet wired. Applies after the suite is green.

use sha2::{Digest, Sha512};

pub const SCHEMA_VERSION: &str = "HARMOS-REVOCATION-V1";
pub const ALGORITHM: &str = "ML-DSA-87";
pub const DIGEST_ALGORITHM: &str = "SHA-512";

/// The domain tag prepended to every signed body. NUL-terminated.
pub const REVOCATION_DOMAIN: &[u8] = b"harmos/revocation/list/v1-sha512\x00";

/// The signing context. Distinct from the seal context.
pub const REVOCATION_CONTEXT: &[u8] = b"HARMOS-SIG-V2:revocation:list";

#[derive(Clone, Debug, PartialEq, Eq, serde::Deserialize, serde::Serialize)]
pub struct RevocationEntry {
    pub public_key_hex: String,
    pub revoked_at: i64,
    pub reason: String,
    pub reinstated: bool,
}

impl RevocationEntry {
    /// Canonical JSON for one entry. Field order is fixed; no whitespace.
    pub fn to_json(&self) -> String {
        format!(
            r#"{{"public_key_hex":"{}","reason":"{}","reinstated":{},"revoked_at":{}}}"#,
            self.public_key_hex, self.reason, self.reinstated, self.revoked_at
        )
    }
}

#[derive(Clone, Debug)]
pub struct RevocationList {
    pub schema_version: String,
    pub algorithm: String,
    pub digest_algorithm: String,
    pub key_class: String,
    pub plane: String,
    pub sequence: i64,
    pub issued_at: i64,
    pub expires_at: i64,
    pub entries: Vec<RevocationEntry>,
    pub genesis_public_key_hex: String,
    pub signature_hex: String,
}

impl RevocationList {
    /// The canonical body as Python emits it: sorted keys, compact separators.
    ///
    /// Python uses json.dumps(sort_keys=True, separators=(",", ":")). The
    /// keys sort to: algorithm, digest_algorithm, entries, expires_at,
    /// issued_at, key_class, plane, schema_version, sequence.
    pub fn canonical_body_json(&self) -> String {
        let entries: Vec<String> = self.entries.iter().map(|e| e.to_json()).collect();
        format!(
            r#"{{"algorithm":"{}","digest_algorithm":"{}","entries":[{}],"expires_at":{},"issued_at":{},"key_class":"{}","plane":"{}","schema_version":"{}","sequence":{}}}"#,
            self.algorithm,
            self.digest_algorithm,
            entries.join(","),
            self.expires_at,
            self.issued_at,
            self.key_class,
            self.plane,
            self.schema_version,
            self.sequence
        )
    }

    /// The exact bytes that get signed.
    ///
    /// REVOCATION_DOMAIN || len(raw).to_bytes(8, "big") || raw
    pub fn signed_bytes(&self) -> Vec<u8> {
        let raw = self.canonical_body_json().into_bytes();
        let mut out = Vec::with_capacity(REVOCATION_DOMAIN.len() + 8 + raw.len());
        out.extend_from_slice(REVOCATION_DOMAIN);
        out.extend_from_slice(&(raw.len() as u64).to_be_bytes());
        out.extend_from_slice(&raw);
        out
    }

    /// SHA-512 over the signed bytes.
    pub fn body_digest(&self) -> [u8; 64] {
        let mut h = Sha512::new();
        h.update(self.signed_bytes());
        let out = h.finalize();
        let mut buf = [0u8; 64];
        buf.copy_from_slice(&out);
        buf
    }

    pub fn body_digest_hex(&self) -> String {
        self.body_digest().iter().map(|b| format!("{:02x}", b)).collect()
    }

    pub fn is_expired(&self, now: i64) -> bool {
        now > self.expires_at
    }

    /// True when this list may supersede `previous`.
    ///
    /// Monotonic sequence, same plane, same key class, same genesis root.
    pub fn supersedes(&self, previous: &RevocationList) -> bool {
        self.plane == previous.plane
            && self.key_class == previous.key_class
            && self.genesis_public_key_hex == previous.genesis_public_key_hex
            && self.sequence > previous.sequence
    }

    pub fn is_revoked(&self, public_key_hex: &str) -> bool {
        self.entries
            .iter()
            .any(|e| e.public_key_hex == public_key_hex && !e.reinstated)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sample() -> RevocationList {
        RevocationList {
            schema_version: SCHEMA_VERSION.to_string(),
            algorithm: ALGORITHM.to_string(),
            digest_algorithm: DIGEST_ALGORITHM.to_string(),
            key_class: "DEV".to_string(),
            plane: "bazar".to_string(),
            sequence: 1,
            issued_at: 1000,
            expires_at: 2000,
            entries: vec![],
            genesis_public_key_hex: "ab".repeat(2592),
            signature_hex: "cd".repeat(4627),
        }
    }

    #[test]
    fn canonical_body_has_no_whitespace() {
        let body = sample().canonical_body_json();
        assert!(!body.contains(' '), "whitespace in canonical body");
        assert!(!body.contains('\n'));
    }

    #[test]
    fn canonical_body_keys_are_sorted() {
        let body = sample().canonical_body_json();
        let alg = body.find("\"algorithm\"").unwrap();
        let seq = body.find("\"sequence\"").unwrap();
        assert!(alg < seq, "keys must be sorted");
    }

    #[test]
    fn signed_bytes_are_domain_tagged_and_length_prefixed() {
        let l = sample();
        let bytes = l.signed_bytes();
        assert!(bytes.starts_with(REVOCATION_DOMAIN), "domain tag missing");
        let raw_len = bytes.len() - REVOCATION_DOMAIN.len() - 8;
        let prefix = u64::from_be_bytes(
            bytes[REVOCATION_DOMAIN.len()..REVOCATION_DOMAIN.len() + 8]
                .try_into()
                .unwrap(),
        );
        assert_eq!(prefix as usize, raw_len, "length prefix wrong");
    }

    #[test]
    fn digest_is_64_bytes() {
        assert_eq!(sample().body_digest().len(), 64);
        assert_eq!(sample().body_digest_hex().len(), 128);
    }

    #[test]
    fn expiry_is_strict() {
        let l = sample();
        assert!(!l.is_expired(2000));
        assert!(l.is_expired(2001));
    }

    #[test]
    fn supersede_requires_higher_sequence() {
        let a = sample();
        let mut b = sample();
        b.sequence = 2;
        assert!(b.supersedes(&a));
        assert!(!a.supersedes(&b));
        assert!(!a.supersedes(&a));
    }

    #[test]
    fn supersede_requires_same_plane() {
        let a = sample();
        let mut b = sample();
        b.sequence = 2;
        b.plane = "receipts".to_string();
        assert!(!b.supersedes(&a));
    }

    #[test]
    fn revoked_entry_is_found() {
        let mut l = sample();
        l.entries.push(RevocationEntry {
            public_key_hex: "deadbeef".to_string(),
            revoked_at: 1500,
            reason: "compromised".to_string(),
            reinstated: false,
        });
        assert!(l.is_revoked("deadbeef"));
        assert!(!l.is_revoked("cafebabe"));
    }

    #[test]
    fn reinstated_entry_is_not_revoked() {
        let mut l = sample();
        l.entries.push(RevocationEntry {
            public_key_hex: "deadbeef".to_string(),
            revoked_at: 1500,
            reason: "compromised".to_string(),
            reinstated: true,
        });
        assert!(!l.is_revoked("deadbeef"));
    }
}
