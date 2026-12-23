//! kun_digest: the single place that names the KUN digest.
//!
//! KUN-FL S2c-flip-1: HARMOS-W2048 (capacity 2048, output 256 B, quantum 682).
pub use crate::wide_digest2048::hash2048 as hash_digest;
pub const DIGEST_BYTES: usize = crate::wide_digest2048::OUT_BYTES;
pub const DIGEST_ID: &[u8] = crate::wide_digest2048::HASH_ID;
