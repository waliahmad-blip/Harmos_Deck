//! Pure-Rust BLAKE3 — mirror of harmos.lib.kun.blake3_reference.
//! House style (sha512.rs precedent): hand-rolled, no crates, auditable.
//!
//! SEMANTICS (validated against the OFFICIAL BLAKE3 test vectors,
//! 35 cases, all three modes — the Python KAT is the reference):
//!   - keyed_hash: the 32-byte key is padded to 64 B; its first 8 words
//!     are used DIRECTLY as the chaining value for ALL compressions
//!     (chunks + parents), with KEYED on every compression.
//!   - derive_key: context compressed with DERIVE_KEY_CONTEXT|START|END|ROOT
//!     (single chunk -> ROOT on the final compression); then material
//!     through the tree with DERIVE_KEY_MATERIAL, ctx_key as both
//!     chunk-init and parent-CV.
//!   - unkeyed: IV is the chaining value; no mode flags.
//!
//! PARENT-CV SEMANTICS (the latent bug, fixed 2026-12-05): parent
//! compressions take the TREE KEY as the input chaining value — IV for
//! unkeyed, the key for keyed_hash, the context CV for derive_key. The
//! first landing used IV unconditionally; unkeyed multi-chunk masked it
//! (key == IV) and keyed single-chunk masked it (no parents). Only the
//! official keyed multi-chunk vectors discriminate.

pub const IV: [u32; 8] = [
    0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
    0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19,
];
const MSG_PERM: [usize; 16] = [2,6,3,10,7,0,4,13,1,11,12,5,9,14,15,8];
pub const CHUNK_START: u32 = 1;
pub const CHUNK_END: u32 = 2;
pub const PARENT: u32 = 4;
pub const ROOT: u32 = 8;
pub const KEYED: u32 = 16;
pub const DERIVE_KEY_CONTEXT: u32 = 32;
pub const DERIVE_KEY_MATERIAL: u32 = 64;
pub const CHUNK: usize = 1024;

#[inline]
fn g(s: &mut [u32; 16], a: usize, b: usize, c: usize, d: usize, mx: u32, my: u32) {
    s[a] = s[a].wrapping_add(s[b]).wrapping_add(mx);
    s[d] = (s[d] ^ s[a]).rotate_right(16);
    s[c] = s[c].wrapping_add(s[d]);
    s[b] = (s[b] ^ s[c]).rotate_right(12);
    s[a] = s[a].wrapping_add(s[b]).wrapping_add(my);
    s[d] = (s[d] ^ s[a]).rotate_right(8);
    s[c] = s[c].wrapping_add(s[d]);
    s[b] = (s[b] ^ s[c]).rotate_right(7);
}

fn compress(cv: &[u32; 8], block: &[u32; 16], counter: u64, block_len: u32, flags: u32) -> [u32; 16] {
    let mut s = [0u32; 16];
    s[..8].copy_from_slice(cv);
    s[8..12].copy_from_slice(&IV[..4]);
    s[12] = counter as u32;
    s[13] = (counter >> 32) as u32;
    s[14] = block_len;
    s[15] = flags;
    let mut m = *block;
    for r in 0..7 {
        g(&mut s, 0, 4,  8, 12, m[0],  m[1]);
        g(&mut s, 1, 5,  9, 13, m[2],  m[3]);
        g(&mut s, 2, 6, 10, 14, m[4],  m[5]);
        g(&mut s, 3, 7, 11, 15, m[6],  m[7]);
        g(&mut s, 0, 5, 10, 15, m[8],  m[9]);
        g(&mut s, 1, 6, 11, 12, m[10], m[11]);
        g(&mut s, 2, 7,  8, 13, m[12], m[13]);
        g(&mut s, 3, 4,  9, 14, m[14], m[15]);
        if r < 6 {
            let mut perm = [0u32; 16];
            for i in 0..16 { perm[i] = m[MSG_PERM[i]]; }
            m = perm;
        }
    }
    for i in 0..8 {
        s[i] ^= s[i + 8];
        s[i + 8] ^= cv[i];
    }
    s
}

fn words(blk: &[u8]) -> [u32; 16] {
    // partial-word handling: blk[j:j+4] for every 4-byte offset
    let mut w = [0u32; 16];
    let n_words = (blk.len() + 3) / 4;
    for j in 0..n_words {
        let start = j * 4;
        let end = std::cmp::min(start + 4, blk.len());
        let mut buf = [0u8; 4];
        buf[..end - start].copy_from_slice(&blk[start..end]);
        w[j] = u32::from_le_bytes(buf);
    }
    w
}

fn chunk_cv(init_cv: &[u32; 8], chunk: &[u8], counter: u64, root: bool,
            extra: u32) -> [u32; 8] {
    let mut cv = *init_cv;
    let nb = std::cmp::max(1, (chunk.len() + 63) / 64);
    for i in 0..nb {
        let start = i * 64;
        let end = std::cmp::min(start + 64, chunk.len());
        let blk = &chunk[start..end];
        let mut flags = extra;
        if i == 0 { flags |= CHUNK_START; }
        if i == nb - 1 {
            flags |= CHUNK_END;
            if root { flags |= ROOT; }
        }
        let out = compress(&cv, &words(blk), counter, blk.len() as u32, flags);
        cv.copy_from_slice(&out[..8]);
    }
    cv
}

fn build(cvs: &[[u32; 8]], lo: usize, hi: usize, root: bool,
         extra: u32, parent_key: &[u32; 8]) -> [u32; 8] {
    let n = hi - lo;
    if n == 1 { return cvs[lo]; }
    let k = 1usize << ((n - 1).ilog2());
    let l = build(cvs, lo, lo + k, false, extra, parent_key);
    let r = build(cvs, lo + k, hi, false, extra, parent_key);
    let mut block = [0u32; 16];
    block[..8].copy_from_slice(&l);
    block[8..].copy_from_slice(&r);
    let flags = PARENT | extra | if root { ROOT } else { 0 };
    let out = compress(parent_key, &block, 0, 64, flags);
    let mut cv = [0u32; 8];
    cv.copy_from_slice(&out[..8]);
    cv
}

fn tree(data: &[u8], chunk_init: &[u32; 8], extra: u32,
        parent_key: &[u32; 8]) -> [u32; 8] {
    let n = data.len();
    if n == 0 {
        let out = compress(chunk_init, &[0u32; 16], 0, 0,
                           CHUNK_START | CHUNK_END | ROOT | extra);
        let mut cv = [0u32; 8];
        cv.copy_from_slice(&out[..8]);
        return cv;
    }
    if n <= CHUNK {
        return chunk_cv(chunk_init, data, 0, true, extra);
    }
    let chunks: Vec<&[u8]> = data.chunks(CHUNK).collect();
    let cvs: Vec<[u32; 8]> = chunks.iter().enumerate()
        .map(|(i, ch)| chunk_cv(chunk_init, ch, i as u64, false, extra))
        .collect();
    build(&cvs, 0, cvs.len(), true, extra, parent_key)
}

fn pack(cv: &[u32; 8]) -> [u8; 32] {
    let mut out = [0u8; 32];
    for i in 0..8 {
        out[i*4..(i+1)*4].copy_from_slice(&cv[i].to_le_bytes());
    }
    out
}

pub fn blake3(data: &[u8]) -> [u8; 32] {
    pack(&tree(data, &IV, 0, &IV))
}

pub fn mac(key: &[u8; 32], data: &[u8]) -> [u8; 32] {
    let mut padded = [0u8; 64];
    padded[..32].copy_from_slice(key);
    let w = words(&padded);
    let mut key_cv = [0u32; 8];
    key_cv.copy_from_slice(&w[..8]);
    pack(&tree(data, &key_cv, KEYED, &key_cv))
}

pub fn derive_key(context: &[u8], material: &[u8]) -> [u8; 32] {
    assert!(1 <= context.len() && context.len() <= 64,
            "context must be 1..64 bytes");
    let mut padded = [0u8; 64];
    padded[..context.len()].copy_from_slice(context);
    let w = words(&padded);
    let out = compress(&IV, &w, 0, context.len() as u32,
                       DERIVE_KEY_CONTEXT | CHUNK_START | CHUNK_END | ROOT);
    let mut ctx_key = [0u32; 8];
    ctx_key.copy_from_slice(&out[..8]);
    pack(&tree(material, &ctx_key, DERIVE_KEY_MATERIAL, &ctx_key))
}

#[cfg(test)]
mod tests {
    use super::*;
    fn hex(b: &[u8]) -> String { b.iter().map(|x| format!("{:02x}", x)).collect() }
    #[test]
    fn empty_anchor() {
        assert_eq!(hex(&blake3(b"")),
            "af1349b9f5f9a1a6a0404dea36dcc9499bcb25c9adc112b7cc9a93cae41f3262");
    }
}
