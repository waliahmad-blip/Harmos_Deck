//! RevocationList — signed, plane-scoped, monotonic. Byte-identical to Python.
//!
//! The Python implementation is the reference. This module produces the same
//! signed bytes and the same digest for every input. A differential test
//! proves it; a mismatch names the input.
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
//! Both are load-bearing: without them a field boundary could be ambiguous.
//!
//! THE SIGNING CONTEXT IS NOT THE SEAL CONTEXT
//!
//! Python signs with `context=REVOCATION_CONTEXT`. A signature made under the
//! seal context will not verify here, and vice versa.

use sha2::{Digest, Sha512};

use crate::escape_ascii;

pub const SCHEMA_VERSION: &str = "HARMOS-REVOCATION-V1";
pub const ALGORITHM: &str = "ML-DSA-87";
pub const DIGEST_ALGORITHM: &str = "SHA-512";
pub const REVOCATION_DOMAIN: &[u8] = b"harmos/revocation/list/v1-sha512\x00";
pub const REVOCATION_CONTEXT: &[u8] = b"HARMOS-SIG-V2:revocation:list";
pub const MAX_LIST_ENTRIES: usize = 4096;
pub const MAX_LIST_LIFETIME_SECONDS: i64 = 90 * 24 * 3600;
pub const MAX_REASON_LENGTH: usize = 256;
pub const PUBLIC_KEY_HEX_LEN: usize = 5184;
pub const SIGNATURE_HEX_LEN: usize = 9254;

fn is_lower_hex(s: &str) -> bool {
    !s.is_empty() && s.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

fn require_hex(value: &str, length: usize, label: &str) -> Result<(), String> {
    if value.len() != length {
        return Err(format!("{} must be exactly {} hex characters", label, length));
    }
    if !is_lower_hex(value) {
        return Err(format!("{} must be lowercase hex", label));
    }
    Ok(())
}

fn require_text(value: &str, label: &str, max_length: usize) -> Result<(), String> {
    if value.is_empty() {
        return Err(format!("{} must be a non-empty string", label));
    }
    if value.chars().count() > max_length {
        return Err(format!("{} exceeds {} characters", label, max_length));
    }
    if value.contains('\n') || value.contains('\r') || value.contains('\0') {
        return Err(format!("{} must contain no newline or NUL", label));
    }
    Ok(())
}

fn valid_plane(plane: &str) -> bool {
    let n = plane.len();
    if n == 0 || n > 64 {
        return false;
    }
    plane
        .bytes()
        .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'_' || b == b'-')
}

#[derive(Clone, Debug, PartialEq, Eq, serde::Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RevocationEntry {
    pub public_key_hex: String,
    pub revoked_at: i64,
    pub reason: String,
    pub reinstated: bool,
}

impl RevocationEntry {
    fn validate(&self) -> Result<(), String> {
        require_hex(&self.public_key_hex, PUBLIC_KEY_HEX_LEN, "entry public_key_hex")?;
        if self.revoked_at < 0 {
            return Err("entry revoked_at must be >= 0".into());
        }
        require_text(&self.reason, "entry reason", MAX_REASON_LENGTH)?;
        Ok(())
    }

    /// Canonical JSON for one entry. Keys sort to:
    /// public_key_hex, reason, reinstated, revoked_at.
    fn to_json(&self, out: &mut Vec<u8>) {
        out.extend_from_slice(b"{\"public_key_hex\":");
        escape_ascii(&self.public_key_hex, out);
        out.extend_from_slice(b",\"reason\":");
        escape_ascii(&self.reason, out);
        out.extend_from_slice(b",\"reinstated\":");
        out.extend_from_slice(if self.reinstated { b"true" } else { b"false" });
        out.extend_from_slice(b",\"revoked_at\":");
        out.extend_from_slice(self.revoked_at.to_string().as_bytes());
        out.push(b'}');
    }
}

fn validate_body(
    schema_version: &str,
    algorithm: &str,
    digest_algorithm: &str,
    key_class: &str,
    plane: &str,
    sequence: i64,
    issued_at: i64,
    expires_at: i64,
    entries: &[RevocationEntry],
) -> Result<Vec<RevocationEntry>, String> {
    if schema_version != SCHEMA_VERSION {
        return Err("unknown revocation schema version".into());
    }
    if algorithm != ALGORITHM {
        return Err("unknown algorithm — no fallback exists".into());
    }
    if digest_algorithm != DIGEST_ALGORITHM {
        return Err("unknown digest_algorithm — no fallback exists".into());
    }
    if key_class != "DEV" && key_class != "PROD" {
        return Err("key_class must be DEV or PROD".into());
    }
    if !valid_plane(plane) {
        return Err("plane must match [a-z0-9_-]{1,64}".into());
    }
    if sequence < 1 {
        return Err("sequence must be >= 1".into());
    }
    if issued_at < 0 {
        return Err("issued_at must be >= 0".into());
    }
    if expires_at < 1 {
        return Err("expires_at must be >= 1".into());
    }
    if expires_at <= issued_at {
        return Err("expires_at must be after issued_at".into());
    }
    if expires_at - issued_at > MAX_LIST_LIFETIME_SECONDS {
        return Err("list lifetime exceeds the 90-day cap".into());
    }
    if entries.len() > MAX_LIST_ENTRIES {
        return Err("too many entries in one list".into());
    }
    let mut seen = std::collections::HashSet::new();
    for e in entries {
        e.validate()?;
        if !seen.insert(e.public_key_hex.clone()) {
            return Err("duplicate public key in list entries".into());
        }
        if e.revoked_at > issued_at {
            return Err("entry revoked_at is after the list's issued_at".into());
        }
    }
    let mut ordered = entries.to_vec();
    ordered.sort_by(|a, b| a.public_key_hex.cmp(&b.public_key_hex));
    Ok(ordered)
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
    /// Canonical body as Python emits it. Keys sort to:
    /// algorithm, digest_algorithm, entries, expires_at, issued_at,
    /// key_class, plane, schema_version, sequence.
    pub fn canonical_body_json(&self) -> Vec<u8> {
        let mut out = Vec::with_capacity(256);
        out.extend_from_slice(b"{\"algorithm\":");
        escape_ascii(&self.algorithm, &mut out);
        out.extend_from_slice(b",\"digest_algorithm\":");
        escape_ascii(&self.digest_algorithm, &mut out);
        out.extend_from_slice(b",\"entries\":[");
        for (i, e) in self.entries.iter().enumerate() {
            if i > 0 {
                out.push(b',');
            }
            e.to_json(&mut out);
        }
        out.extend_from_slice(b"],\"expires_at\":");
        out.extend_from_slice(self.expires_at.to_string().as_bytes());
        out.extend_from_slice(b",\"issued_at\":");
        out.extend_from_slice(self.issued_at.to_string().as_bytes());
        out.extend_from_slice(b",\"key_class\":");
        escape_ascii(&self.key_class, &mut out);
        out.extend_from_slice(b",\"plane\":");
        escape_ascii(&self.plane, &mut out);
        out.extend_from_slice(b",\"schema_version\":");
        escape_ascii(&self.schema_version, &mut out);
        out.extend_from_slice(b",\"sequence\":");
        out.extend_from_slice(self.sequence.to_string().as_bytes());
        out.push(b'}');
        out
    }

    /// REVOCATION_DOMAIN || len(raw).to_bytes(8, "big") || raw
    pub fn signed_bytes(&self) -> Vec<u8> {
        let raw = self.canonical_body_json();
        let mut out = Vec::with_capacity(REVOCATION_DOMAIN.len() + 8 + raw.len());
        out.extend_from_slice(REVOCATION_DOMAIN);
        out.extend_from_slice(&(raw.len() as u64).to_be_bytes());
        out.extend_from_slice(&raw);
        out
    }

    pub fn body_digest(&self) -> [u8; 64] {
        let mut h = Sha512::new();
        h.update(self.signed_bytes());
        let out = h.finalize();
        let mut buf = [0u8; 64];
        buf.copy_from_slice(&out);
        buf
    }

    pub fn body_digest_hex(&self) -> String {
        self.body_digest()
            .iter()
            .map(|b| format!("{:02x}", b))
            .collect()
    }

    /// Refuse an expired or not-yet-valid list. Loud, never silent.
    /// Python refuses at now >= expires_at, not only after it.
    pub fn assert_fresh(&self, now: i64) -> Result<(), String> {
        if now < self.issued_at {
            return Err("revocation list is not yet valid (issued_at in the future)".into());
        }
        if now >= self.expires_at {
            return Err("revocation list has expired — a newer signed list is required".into());
        }
        Ok(())
    }

    /// Monotonicity + scope + one-way revocation against the prior list.
    pub fn assert_supersedes(
        &self,
        previous: Option<&RevocationList>,
        expected_key_class: &str,
        expected_plane: &str,
    ) -> Result<(), String> {
        if self.key_class != expected_key_class {
            return Err(format!(
                "list key_class {} does not match the pinned {}",
                self.key_class, expected_key_class
            ));
        }
        if self.plane != expected_plane {
            return Err(format!(
                "list plane {} does not match the pinned {}",
                self.plane, expected_plane
            ));
        }
        let prev = match previous {
            Some(p) => p,
            None => return Ok(()),
        };
        if prev.key_class != self.key_class || prev.plane != self.plane {
            return Err("cannot compare lists across scopes".into());
        }
        if self.sequence <= prev.sequence {
            return Err("list sequence does not advance — stale list replay refused".into());
        }
        let new_map: std::collections::HashMap<&str, &RevocationEntry> = self
            .entries
            .iter()
            .map(|e| (e.public_key_hex.as_str(), e))
            .collect();
        for old in &prev.entries {
            if old.reinstated {
                continue;
            }
            let new = match new_map.get(old.public_key_hex.as_str()) {
                Some(n) => *n,
                None => {
                    return Err(
                        "newer list silently drops a revoked key — revocation is one-way \
                         without an explicit signed reinstatement"
                            .into(),
                    )
                }
            };
            if new.reinstated {
                continue;
            }
            if new.revoked_at != old.revoked_at {
                return Err("revoked_at moved for a still-revoked key — refusing".into());
            }
        }
        Ok(())
    }

    /// True when the key is on this list and not explicitly reinstated.
    /// Malformed input refuses — it never silently answers False.
    pub fn is_revoked(&self, key: &str) -> Result<bool, String> {
        require_hex(key, PUBLIC_KEY_HEX_LEN, "public key")?;
        Ok(self
            .entries
            .iter()
            .any(|e| e.public_key_hex == key && !e.reinstated))
    }
}

/// Parse entries_json, validate every body field, and return the list.
/// The two pyfunctions call this so a malformed body refuses in Rust
/// exactly as it refuses in Python.
pub fn build_validated(
    schema_version: &str,
    algorithm: &str,
    digest_algorithm: &str,
    key_class: &str,
    plane: &str,
    sequence: i64,
    issued_at: i64,
    expires_at: i64,
    entries_json: &str,
) -> Result<RevocationList, String> {
    let entries: Vec<RevocationEntry> = serde_json::from_str(entries_json)
        .map_err(|e| format!("entries_json: {}", e))?;
    let ordered = validate_body(
        schema_version,
        algorithm,
        digest_algorithm,
        key_class,
        plane,
        sequence,
        issued_at,
        expires_at,
        &entries,
    )?;
    Ok(RevocationList {
        schema_version: schema_version.to_string(),
        algorithm: algorithm.to_string(),
        digest_algorithm: digest_algorithm.to_string(),
        key_class: key_class.to_string(),
        plane: plane.to_string(),
        sequence,
        issued_at,
        expires_at,
        entries: ordered,
        genesis_public_key_hex: String::new(),
        signature_hex: String::new(),
    })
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

    fn entry(key: &str, revoked_at: i64, reason: &str, reinstated: bool) -> RevocationEntry {
        RevocationEntry {
            public_key_hex: key.to_string(),
            revoked_at,
            reason: reason.to_string(),
            reinstated,
        }
    }

    #[test]
    fn canonical_body_has_no_whitespace() {
        let body = sample().canonical_body_json();
        assert!(!body.contains(&b' '), "whitespace in canonical body");
        assert!(!body.contains(&b'\n'));
    }

    #[test]
    fn canonical_body_keys_are_sorted() {
        let body = sample().canonical_body_json();
        let text = String::from_utf8(body).unwrap();
        let alg = text.find("\"algorithm\"").unwrap();
        let seq = text.find("\"sequence\"").unwrap();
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
    fn expiry_is_strict_at_the_boundary() {
        let l = sample();
        assert!(l.assert_fresh(1000).is_ok());
        assert!(l.assert_fresh(1999).is_ok());
        assert!(l.assert_fresh(2000).is_err(), "expires_at must refuse");
        assert!(l.assert_fresh(2001).is_err());
        assert!(l.assert_fresh(999).is_err(), "before issued_at must refuse");
    }

    #[test]
    fn supersede_requires_higher_sequence() {
        let a = sample();
        let mut b = sample();
        b.sequence = 2;
        assert!(b.assert_supersedes(Some(&a), "DEV", "bazar").is_ok());
        assert!(a.assert_supersedes(Some(&b), "DEV", "bazar").is_err());
        assert!(a.assert_supersedes(Some(&a), "DEV", "bazar").is_err());
    }

    #[test]
    fn supersede_requires_same_plane() {
        let a = sample();
        let mut b = sample();
        b.sequence = 2;
        b.plane = "receipts".to_string();
        assert!(b.assert_supersedes(Some(&a), "DEV", "receipts").is_err());
    }

    #[test]
    fn silent_drop_of_a_revoked_key_refuses() {
        let key = "ab".repeat(2592);
        let mut a = sample();
        a.entries.push(entry(&key, 900, "compromised", false));
        let mut b = sample();
        b.sequence = 2;
        assert!(b.assert_supersedes(Some(&a), "DEV", "bazar").is_err());
    }

    #[test]
    fn explicit_reinstatement_is_accepted() {
        let key = "ab".repeat(2592);
        let mut a = sample();
        a.entries.push(entry(&key, 900, "compromised", false));
        let mut b = sample();
        b.sequence = 2;
        b.entries.push(entry(&key, 900, "rotated", true));
        assert!(b.assert_supersedes(Some(&a), "DEV", "bazar").is_ok());
        assert!(!b.is_revoked(&key).unwrap());
    }

    #[test]
    fn moved_revoked_at_refuses() {
        let key = "ab".repeat(2592);
        let mut a = sample();
        a.entries.push(entry(&key, 900, "compromised", false));
        let mut b = sample();
        b.sequence = 2;
        b.entries.push(entry(&key, 800, "compromised", false));
        assert!(b.assert_supersedes(Some(&a), "DEV", "bazar").is_err());
    }

    #[test]
    fn revoked_entry_is_found_and_reinstated_is_not() {
        let key = "ab".repeat(2592);
        let mut l = sample();
        l.entries.push(entry(&key, 900, "compromised", false));
        assert!(l.is_revoked(&key).unwrap());
        let mut l2 = sample();
        l2.entries.push(entry(&key, 900, "rotated", true));
        assert!(!l2.is_revoked(&key).unwrap());
    }

    #[test]
    fn malformed_key_refuses() {
        let l = sample();
        assert!(l.is_revoked("zz").is_err());
        assert!(l.is_revoked(&"AB".repeat(2592)).is_err());
    }

    #[test]
    fn validation_refuses_every_bad_field() {
        assert!(build_validated(
            SCHEMA_VERSION, ALGORITHM, DIGEST_ALGORITHM, "DEV", "receipts",
            1, 1000, 2000, "[]",
        ).is_ok());
        let cases: Vec<(&str, &str, &str, &str, &str, i64, i64, i64)> = vec![
            ("WRONG", ALGORITHM, DIGEST_ALGORITHM, "DEV", "receipts", 1, 1000, 2000),
            (SCHEMA_VERSION, "WRONG", DIGEST_ALGORITHM, "DEV", "receipts", 1, 1000, 2000),
            (SCHEMA_VERSION, ALGORITHM, "WRONG", "DEV", "receipts", 1, 1000, 2000),
            (SCHEMA_VERSION, ALGORITHM, DIGEST_ALGORITHM, "dev", "receipts", 1, 1000, 2000),
            (SCHEMA_VERSION, ALGORITHM, DIGEST_ALGORITHM, "DEV", "Receipts", 1, 1000, 2000),
            (SCHEMA_VERSION, ALGORITHM, DIGEST_ALGORITHM, "DEV", "", 1, 1000, 2000),
            (SCHEMA_VERSION, ALGORITHM, DIGEST_ALGORITHM, "DEV", "receipts", 0, 1000, 2000),
            (SCHEMA_VERSION, ALGORITHM, DIGEST_ALGORITHM, "DEV", "receipts", 1, -1, 2000),
            (SCHEMA_VERSION, ALGORITHM, DIGEST_ALGORITHM, "DEV", "receipts", 1, 1000, 1000),
        ];
        for (sv, alg, dig, kc, pl, seq, iss, exp) in cases {
            assert!(
                build_validated(sv, alg, dig, kc, pl, seq, iss, exp, "[]").is_err(),
                "case {:?} {:?} {:?} {:?} {:?} {} {} {} must refuse",
                sv, alg, dig, kc, pl, seq, iss, exp
            );
        }
    }

    #[test]
    fn escaping_matches_python_json_dumps() {
        let mut out = Vec::new();
        escape_ascii("has \"quote\"", &mut out);
        assert_eq!(out, b"\"has \\\"quote\\\"\"");
        let mut out2 = Vec::new();
        escape_ascii("caf\u{00e9}", &mut out2);
        assert_eq!(out2, b"\"caf\\u00e9\"");
        let mut out3 = Vec::new();
        escape_ascii("\u{1f510}", &mut out3);
        assert_eq!(out3, b"\"\\ud83d\\udd10\"");
    }
}
