//! HARMOS-W2304: 2816-bit-state ARX sponge, byte-exact mirror of
//! harmos-backend/src/harmos/lib/kun/wide_digest2304.py.
//!
//! state 2816 bits (44 x u64) | rate 512 bits | capacity 2304 bits
//! output 2048 bits (256 B) | 12 rounds | pad10*1 | HASH_ID domain separation
//! classical collision 2^1152, quantum collision (BHT) 2^768.
//!
//! The lane count must be a multiple of four: the quarter rounds act on groups
//! of four lanes, so 41 lanes (capacity 2112) is inadmissible.
//!
//! LANE DIFFUSION: rotation by LANE_SHIFT = 13 lanes (order 44 mod 44).
//! NOTE: j -> (j + 11) mod 44 has gcd(11,44) = 11 -> order 4, the same failure
//! class as the rejected W2048 affine map (481/2048 avalanche). Only a shift
//! coprime to 44 is admissible.
pub const LANES: usize = 44;
pub const RATE_LANES: usize = 8;
pub const RATE_BYTES: usize = 64;
pub const CAPACITY_BITS: usize = 2304;
pub const OUT_BYTES: usize = 320;
pub const ROUNDS: usize = 12;
pub const LANE_SHIFT: usize = 13;
pub const HASH_ID: &[u8] = b"HARMOS-W2304-v1";

#[inline(always)]
fn rc(i: usize) -> u64 {
    let mut x = 0x9E37_79B9_7F4A_7C15u64.wrapping_mul((i as u64) + 1);
    x ^= x >> 29;
    x = x.wrapping_mul(0xBF58_476D_1CE4_E5B9);
    x ^= x >> 32;
    x
}

pub fn permute(s: &mut [u64; LANES]) {
    for r in 0..ROUNDS {
        let mut i = 0;
        while i < LANES {
            let mut a = s[i];
            let mut b = s[i + 1];
            let mut c = s[i + 2];
            let mut d = s[i + 3];
            a = a.wrapping_add(b);
            let q = d ^ a; d = q.rotate_left(16);
            c = c.wrapping_add(d);
            let q = b ^ c; b = q.rotate_left(12);
            a = a.wrapping_add(b);
            let q = d ^ a; d = q.rotate_left(8);
            c = c.wrapping_add(d);
            let q = b ^ c; b = q.rotate_left(7);
            s[i] = a; s[i + 1] = b; s[i + 2] = c; s[i + 3] = d;
            i += 4;
        }
        let mut t = [0u64; LANES];
        for j in 0..LANES {
            t[j] = s[(j + LANE_SHIFT) % LANES];
        }
        t[0] ^= rc(r);
        *s = t;
    }
}

pub fn hash2304(data: &[u8], domain: &[u8]) -> [u8; OUT_BYTES] {
    let mut msg: Vec<u8> = Vec::with_capacity(
        HASH_ID.len() + 2 + domain.len() + data.len() + RATE_BYTES);
    msg.extend_from_slice(HASH_ID);
    msg.push(0);
    msg.extend_from_slice(domain);
    msg.push(0);
    msg.extend_from_slice(data);
    msg.push(0x01);
    while msg.len() % RATE_BYTES != 0 { msg.push(0); }
    let last = msg.len() - 1;
    msg[last] |= 0x80;
    let mut s = [0u64; LANES];
    let mut off = 0usize;
    while off < msg.len() {
        for i in 0..RATE_LANES {
            let mut b = [0u8; 8];
            b.copy_from_slice(&msg[off + 8 * i..off + 8 * i + 8]);
            s[i] ^= u64::from_le_bytes(b);
        }
        permute(&mut s);
        off += RATE_BYTES;
    }
    let mut out = [0u8; OUT_BYTES];
    let mut o = 0usize;
    while o < OUT_BYTES {
        for i in 0..RATE_LANES {
            out[o + 8 * i..o + 8 * i + 8].copy_from_slice(&s[i].to_le_bytes());
        }
        permute(&mut s);
        o += RATE_BYTES;
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    fn hex(b: &[u8]) -> String {
        let mut s = String::with_capacity(b.len() * 2);
        for x in b { s.push_str(&format!("{:02x}", x)); }
        s
    }
    const KAT_EMPTY: &str = "4ca62ae2130a10daae04890e350480152557256b072216994cd352ab1754c083279d530235d02845eca3db01bc3c002de469320709031b4244a867c2aa7dda8744045d46021fa346c2fef5f81ce4465a6e7b4e3c0789940cfb5e14346ac5ee7212c36d1d07372398906c4c1e413a00f06818c1d239220ecbcc7ebf02aedf768f9dafebff8ac7fe5af1224cafdc995fe4035d3f0272ca29c88a607e49f1508268d4983be7a9ddc7fddbc2da998887c93421dfd3f3d303b900d7a67e67b2eed213573b49b51ce4f75e615285417cf4576b8416eb8a86be5d98d09e8b553ea9e16cf6953d270fed9405339fd3b4786cdfd68037c97345d774f16d9596519a09acb347557927bf8828c420c1bfdb80f4b21b9cb0e6f8f5a6813227a223eaa8e24f2768beacc397a69e45566d58d362d381d436fdb98ab38cc8f3073ccc6667c86896";
    const KAT_ABC: &str = "33b2e2500fec0f951da44a80cbc6a8bde0f363d69fd537be825b2136cb27b686cc1c76ef7b2eb747ef5263eb193b229acea8355e049c5a74cf0fb8c46ef0e2bb5e5ee4eafb6750a08f483604edd2b11ac5ff369141bb39bb1a77ebf7fa2661610a341ecd1e6b0e143e68090356e52442274ac6b407dceff44c9863c60661e311d9188b41059eba43cb9c3d057d649ce6b0382fc20efba9acb41e1020afc181bca8c251b700fb2faa932f0f8386ce338cc88292bc4636a80f3537e8e2d9fc646fcd8a0ca075752b593c2208a1b72cf6b89c9009310c79ba881a604d7f225b7ade6242bfac9eeada6d3f025ef2d9986a8d0e0d9cf338bef2aca3aecb5f78d46fa7bfa3b22284d0b9761dc6272ae6d02255e93b4a203f3e36c7a70411ae2af1a40a9f8cb3628e795013bcc3000e1897ef86ac441c1c4e81658068395207706bccbb";
    #[test]
    fn kat_empty_matches_python_record() { assert_eq!(hex(&hash2304(b"", b"kat")), KAT_EMPTY); }
    #[test]
    fn kat_abc_matches_python_record() { assert_eq!(hex(&hash2304(b"abc", b"kat")), KAT_ABC); }
    #[test]
    fn output_length() { assert_eq!(hash2304(b"x", b"leaf").len(), OUT_BYTES); }
    #[test]
    fn lane_diffusion_is_a_bijection() {
        let mut seen = [false; LANES];
        for j in 0..LANES { seen[(j + LANE_SHIFT) % LANES] = true; }
        assert!(seen.iter().all(|x| *x));
    }
    #[test]
    fn lane_shift_is_coprime_to_the_lane_count() {
        fn gcd(a: usize, b: usize) -> usize { if b == 0 { a } else { gcd(b, a % b) } }
        assert_eq!(gcd(LANE_SHIFT, LANES), 1);
        assert_ne!(gcd(11, LANES), 1); // j+11 mod 44 has order 4 - forbidden
    }
}
