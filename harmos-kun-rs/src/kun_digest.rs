//! kun_digest: the single place that names the KUN digest.
//!
//! KUN-FL S2b: every call site uses this module instead of
//! crate::wide_digest1536 directly, so the digest can be SWAPPED (S2c) without
//! touching seven modules again. VALUES ARE UNCHANGED: a pure alias.
pub use crate::wide_digest1536::hash1536 as hash_digest;
pub const DIGEST_BYTES: usize = crate::wide_digest1536::OUT_BYTES;
pub const DIGEST_ID: &[u8] = crate::wide_digest1536::HASH_ID;
