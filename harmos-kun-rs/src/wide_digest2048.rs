//! HARMOS-W2048: 2560-bit-state ARX sponge, byte-exact mirror of
//! harmos-backend/src/harmos/lib/kun/wide_digest2048.py.
//!
//! state 2560 bits (40 x u64) | rate 512 bits | capacity 2048 bits
//! output 2048 bits (256 B) | 12 rounds | pad10*1 | HASH_ID domain separation
//! classical collision 2^1024, quantum collision (BHT) 2^682 (+170 over 512).
//!
//! LANE DIFFUSION: rotation by LANE_SHIFT = 11 lanes (order 40 mod 40).
//! NOTE: an affine map j -> (m*j + c) mod 40 has order 4 for EVERY unit m
//! ((Z/40)* has exponent 4); with m = 7 the measured avalanche was 481/2048.
//! See dev/kun/wide_digest2048_record.json.
//!
//! The KAT below is taken from the committed Python record
//! (dev/kun/wide_digest2048_record.json), so a mismatch is a hard failure.
pub const LANES: usize = 40;
pub const RATE_LANES: usize = 8;
pub const RATE_BYTES: usize = 64;
pub const CAPACITY_BITS: usize = 2048;
pub const OUT_BYTES: usize = 256;
pub const ROUNDS: usize = 12;
pub const LANE_SHIFT: usize = 11;
pub const HASH_ID: &[u8] = b"HARMOS-W2048-v1";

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
            let q = d ^ a;
            d = q.rotate_left(16);
            c = c.wrapping_add(d);
            let q = b ^ c;
            b = q.rotate_left(12);
            a = a.wrapping_add(b);
            let q = d ^ a;
            d = q.rotate_left(8);
            c = c.wrapping_add(d);
            let q = b ^ c;
            b = q.rotate_left(7);
            s[i] = a;
            s[i + 1] = b;
            s[i + 2] = c;
            s[i + 3] = d;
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

pub fn hash2048(data: &[u8], domain: &[u8]) -> [u8; OUT_BYTES] {
    let mut msg: Vec<u8> = Vec::with_capacity(
        HASH_ID.len() + 2 + domain.len() + data.len() + RATE_BYTES);
    msg.extend_from_slice(HASH_ID);
    msg.push(0);
    msg.extend_from_slice(domain);
    msg.push(0);
    msg.extend_from_slice(data);
    msg.push(0x01);
    while msg.len() % RATE_BYTES != 0 {
        msg.push(0);
    }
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
        for x in b {
            s.push_str(&format!("{:02x}", x));
        }
        s
    }

    const KAT_EMPTY: &str = "8b52e9bdf3bece66658d448aedb6a4db41d96cc0d3f94c5591868a4eaea0ec20e58ccba4ddded291d43fa2eec87a498917b1515fb0b028f979097ff56754c8cad49a485fcc2154cdc5af9353ca25e35cfa03e934061c8a7da4c891dfd89f6bd84143472596d26d9dbfdd1a3681c0f3b66e3152f79b50e46b8644f6d2cb08f79aebc5a3a59974ceedb8873f49f91a5e4c686141733f835855375ceb66b42364d24ebb46cc75282fd28b2de19622a15abc94c8c6f80bc4febe575575f683bb2155fb0f6339cb5ee41f520db9cacc0815e3f06cf814de870a4fa1f1db537837d0606bb42e84b6596d02bbc0cf56bac7312a8ad0124fcaefa7e98e1dccaf1ce68331";
    const KAT_ABC: &str = "00f19c8f2317a49a5ae9bda3c321fea42fb79628c643a824e714ee9e30facf524df56a239a5980d299de96a3d7eeb7448814f7fd52925dbcf359ebcdee7a4ef1af792bb478e1034b6c16af064b2ff5b46ad2695beee52014930d2aa1a2a88d8a03ba1cf73ef4cdbcaced88d41a9790654d087bf47a51b9f300b6b294ee997eff0ba3f12444a1b9bdb2f0936a649c94bf23835cac1f92f4eb37f79274a9d17363c751fddc648e6db7fea19ccee88e7a2057663496383d764c50c27cc533aa1b1090c7d64a06171907e85fcfa7f7765e8538c551f082ce4fbf334c1bdc944d3e9298e88d6508d06b68f61b8d9f2388c95d9ec2992937125db01e31114a5d296af6";

    #[test]
    fn kat_empty_matches_python_record() {
        assert_eq!(hex(&hash2048(b"", b"kat")), KAT_EMPTY);
    }

    #[test]
    fn kat_abc_matches_python_record() {
        assert_eq!(hex(&hash2048(b"abc", b"kat")), KAT_ABC);
    }

    #[test]
    fn domain_separation() {
        assert_ne!(hash2048(b"hello", b"leaf"), hash2048(b"hello", b"node"));
    }

    #[test]
    fn output_length() {
        assert_eq!(hash2048(b"x", b"leaf").len(), OUT_BYTES);
    }

    #[test]
    fn lane_diffusion_is_a_bijection() {
        let mut seen = [false; LANES];
        for j in 0..LANES {
            seen[(j + LANE_SHIFT) % LANES] = true;
        }
        assert!(seen.iter().all(|x| *x));
    }
}
