//! HARMOS-W1536: 2048-bit-state ARX sponge, byte-exact mirror of
//! harmos-backend/src/harmos/lib/kun/wide_digest1536.py.
//!
//! state 2048 bits (32 x u64) | rate 512 bits | capacity 1536 bits
//! output 1536 bits (192 B) | 12 rounds | pad10*1 | HASH_ID domain separation
//! classical collision 2^768, quantum collision (BHT) 2^512.
//!
//! The KAT below is taken from the committed Python record
//! (dev/kun/wide_digest1536_record.json), so a mismatch is a hard failure.

pub const LANES: usize = 32;
pub const RATE_LANES: usize = 8;
pub const RATE_BYTES: usize = 64;
pub const CAPACITY_BITS: usize = 1536;
pub const OUT_BYTES: usize = 192;
pub const ROUNDS: usize = 12;
pub const HASH_ID: &[u8] = b"HARMOS-W1536-v1";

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
            t[j] = s[(j * 5 + 3) % LANES];
        }
        t[0] ^= rc(r);
        *s = t;
    }
}

pub fn hash1536(data: &[u8], domain: &[u8]) -> [u8; OUT_BYTES] {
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

    const KAT_EMPTY: &str = "b8e73d9e3dc1111f42c5ced943e55523127f95447ec05c1306a86ca523b1a0289e30b202560246471036d93bee34f215deab33c2f2bbc6dd00056498d3514965de7d7c90791b70892244d8b154ee16ab5f6ba22ad1d25f42f737f042d08fe6945d0538780a0e31775d82a799f4254bdf177646c4616bc5ea5d2c450fdf5c3d94aed1e28aaad340717e5070d4c32c76b22036107d29db3d526f699b451c5434b000020473a69b540ef8ca66755b8c461164a24d410c61a8a2c09fe5b370715ea9";
    const KAT_ABC: &str = "c2554602f6bbaad84647eabcd5a57ff83f28bc7a66b36eb5783e32df27bf5f3d99a262374b1a53c1cc344025a35eadd06231064fff89ae74f603c66f06257aa74365e4ca1f6160feb0a105d1eef025a4d09a9afd921fdf7873be210f1327f6b9f38d61456abef9210ed5d5c6ca0b8a3c5a546ee3419a80ba0abcc5bac972a28cf65cda6b0feee14912de25c587b224f7581afa3a454325060fd755fd85b1f16d562e74792e3c0a9ebfc28eaef177a1faf668b3d978a5263c98acf5af686c9fa0";

    #[test]
    fn kat_empty_matches_python_record() {
        assert_eq!(hex(&hash1536(b"", b"kat")), KAT_EMPTY);
    }

    #[test]
    fn kat_abc_matches_python_record() {
        assert_eq!(hex(&hash1536(b"abc", b"kat")), KAT_ABC);
    }

    #[test]
    fn domain_separation() {
        assert_ne!(hash1536(b"hello", b"leaf"), hash1536(b"hello", b"node"));
    }

    #[test]
    fn output_length() {
        assert_eq!(hash1536(b"x", b"leaf").len(), OUT_BYTES);
    }

    #[test]
    fn speed_measurement() {
        let data = vec![b'x'; 136];
        let n = 2000usize;
        let t0 = std::time::Instant::now();
        for _ in 0..n {
            let _ = hash1536(&data, b"leaf");
        }
        let el = t0.elapsed().as_secs_f64();
        println!(
            "RUST_SPEED hashes_per_s={:.1} us_per_hash={:.3} n={}",
            (n as f64) / el,
            el * 1.0e6 / (n as f64),
            n
        );
    }
}
