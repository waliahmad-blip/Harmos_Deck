//! kun_digest: the single place that names the KUN digest.
//!
//! KUN-FL W2304-flip: HARMOS-W2304 (capacity 2304, output 256 B;
//! digest quantum bound 2048/3, corrected down from an overstated 768).
//! Invariant: DIGEST_ID and DIGEST_BYTES come from wide_digest2304;
//! no cryptographic figure is typed here. KUN-2000 uses wide_digest6144.
pub use crate::wide_digest2304::hash2304 as hash_digest;
pub const DIGEST_BYTES: usize = crate::wide_digest2304::OUT_BYTES;
pub const DIGEST_ID: &[u8] = crate::wide_digest2304::HASH_ID;
