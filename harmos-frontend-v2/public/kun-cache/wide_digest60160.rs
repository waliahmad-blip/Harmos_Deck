//! HARMOS-W60160: 1880-lane sponge, capacity 60160, output 120064 bits (2 squeezes).
//!
//! State 1880 x 64 = 120320 bits; rate 60160 bits (7520 bytes); capacity 60160 bits;
//! output 60160 bits (7520 bytes, one squeeze).
//!
//! Permutation: quarter rounds on aligned blocks of 4 lanes (ChaCha style), then
//! the stride ladder, then the lane rotation by LANE_SHIFT, then the round
//! constant. The ladder XORs a rotated copy of the lane h away for each doubling
//! stride h, in place and forward; the inverse runs the strides in reverse with j
//! descending. Invariant: the backward dependency cone of lane 0 reaches the full
//! state at round 1.
//!
//! Byte-identical to the python oracle in
//! harmos-backend/src/harmos/lib/kun/wide_digest60160.py.
pub const LANES: usize = 1880;
pub const RATE_LANES: usize = 940;
pub const RATE_BYTES: usize = 7520;
pub const OUT_BYTES: usize = RATE_BYTES;
pub const CAPACITY_BITS: usize = LANES * 64 - RATE_LANES * 64;
pub const ROUNDS: usize = 12;
pub const LANE_SHIFT: usize = 11;
pub const LANE_ROT: u32 = 17;
pub const HASH_ID: &[u8] = b"KUN-W120320-v3";

const LADDER_COUNT: usize = 11;

const fn ladder_strides() -> [usize; LADDER_COUNT] {
    let mut out = [0usize; LADDER_COUNT];
    let mut s = 1usize;
    let mut i = 0;
    while s < LANES {
        out[i] = s;
        s *= 2;
        i += 1;
    }
    out
}

pub const LADDER_STRIDES: [usize; LADDER_COUNT] = ladder_strides();

const fn mk_rc(i: usize) -> u64 {
    let mut x = 0x9E37_79B9_7F4A_7C15u64.wrapping_mul(i as u64 + 1);
    x ^= x >> 29;
    x = x.wrapping_mul(0xBF58_476D_1CE4_E5B9);
    x ^= x >> 32;
    x
}

const fn round_constants() -> [u64; ROUNDS] {
    let mut a = [0u64; ROUNDS];
    let mut i = 0;
    while i < ROUNDS {
        a[i] = mk_rc(i);
        i += 1;
    }
    a
}

pub const ROUND_CONSTANTS: [u64; ROUNDS] = round_constants();

#[inline(always)]
fn fwd(j: usize, h: usize) -> usize {
    let mut k = j + h;
    if k >= LANES {
        k -= LANES;
    }
    k
}

#[inline(always)]
fn back(j: usize, h: usize) -> usize {
    let mut k = j + LANES - h;
    if k >= LANES {
        k -= LANES;
    }
    k
}

#[inline(always)]
fn ladder(s: &mut [u64; LANES]) {
    for &h in LADDER_STRIDES.iter() {
        for j in 0..LANES {
            s[j] ^= s[fwd(j, h)].rotate_left(LANE_ROT);
        }
    }
}

#[inline(always)]
fn ladder_inv(s: &mut [u64; LANES]) {
    for &h in LADDER_STRIDES.iter().rev() {
        for j in (0..LANES).rev() {
            s[j] ^= s[fwd(j, h)].rotate_left(LANE_ROT);
        }
    }
}

pub fn permute(s: &mut [u64; LANES]) {
    permute_rounds(s, ROUNDS);
}

pub fn permute_rounds(s: &mut [u64; LANES], rounds: usize) {
    let mut t = [0u64; LANES];
    for r in 0..rounds {
        let mut i = 0;
        while i < LANES {
            let mut a = s[i];
            let mut b = s[i + 1];
            let mut c = s[i + 2];
            let mut d = s[i + 3];
            a = a.wrapping_add(b);
            let mut q = d ^ a;
            d = q.rotate_left(16);
            c = c.wrapping_add(d);
            q = b ^ c;
            b = q.rotate_left(12);
            a = a.wrapping_add(b);
            q = d ^ a;
            d = q.rotate_left(8);
            c = c.wrapping_add(d);
            q = b ^ c;
            b = q.rotate_left(7);
            s[i] = a;
            s[i + 1] = b;
            s[i + 2] = c;
            s[i + 3] = d;
            i += 4;
        }
        ladder(s);
        for j in 0..LANES {
            t[j] = s[fwd(j, LANE_SHIFT)];
        }
        s.copy_from_slice(&t);
        for j in 0..LANES { s[j] ^= mk_rc(r * LANES + j); }
    }
}

pub fn permute_inv(s: &mut [u64; LANES]) {
    let mut t = [0u64; LANES];
    for r in (0..ROUNDS).rev() {
        for j in 0..LANES { s[j] ^= mk_rc(r * LANES + j); }
        for j in 0..LANES {
            t[j] = s[back(j, LANE_SHIFT)];
        }
        s.copy_from_slice(&t);
        ladder_inv(s);
        let mut i = 0;
        while i < LANES {
            let mut a = s[i];
            let mut b = s[i + 1];
            let mut c = s[i + 2];
            let mut d = s[i + 3];
            b = b.rotate_right(7) ^ c;
            c = c.wrapping_sub(d);
            d = d.rotate_right(8) ^ a;
            a = a.wrapping_sub(b);
            b = b.rotate_right(12) ^ c;
            c = c.wrapping_sub(d);
            d = d.rotate_right(16) ^ a;
            a = a.wrapping_sub(b);
            s[i] = a;
            s[i + 1] = b;
            s[i + 2] = c;
            s[i + 3] = d;
            i += 4;
        }
    }
}

fn cone(rounds: usize, with_ladder: bool) -> Vec<usize> {
    let mut set = vec![false; LANES];
    set[0] = true;
    let mut sizes = Vec::with_capacity(rounds);
    for _ in 0..rounds {
        let mut s1 = vec![false; LANES];
        for j in 0..LANES {
            if set[j] {
                s1[fwd(j, LANE_SHIFT)] = true;
            }
        }
        if with_ladder {
            for &h in LADDER_STRIDES.iter() {
                let snap = s1.clone();
                for j in 0..LANES {
                    if snap[j] {
                        s1[fwd(j, h)] = true;
                    }
                }
            }
        }
        let mut out = vec![false; LANES];
        for j in 0..LANES {
            if s1[j] {
                let base = j - (j % 4);
                for k in base..base + 4 {
                    out[k] = true;
                }
            }
        }
        set = out;
        sizes.push(set.iter().filter(|b| **b).count());
    }
    sizes
}

pub fn diffusion_cone(rounds: usize) -> Vec<usize> {
    cone(rounds, true)
}

pub fn diffusion_cone_without_ladder(rounds: usize) -> Vec<usize> {
    cone(rounds, false)
}

pub fn lead8_binding() -> usize {
    let mut seen: Vec<[u8; 8]> = Vec::new();
    let samples: [(&[u8], &[u8]); 4] = [
        (b"", b"kat"),
        (b"abc", b"kat"),
        (b"probe", b"domain-a"),
        (b"probe", b"domain-b"),
    ];
    for (data, domain) in samples.iter() {
        let h = hash60160(data, domain);
        let mut head = [0u8; 8];
        head.copy_from_slice(&h[..8]);
        if !seen.contains(&head) {
            seen.push(head);
        }
    }
    seen.len()
}

pub fn hash60160(data: &[u8], domain: &[u8]) -> Vec<u8> {
    let mut msg = Vec::with_capacity(HASH_ID.len() + 2 + domain.len() + data.len() + RATE_BYTES);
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
    for blk in msg.chunks_exact(RATE_BYTES) {
        for i in 0..RATE_LANES {
            let mut w = [0u8; 8];
            w.copy_from_slice(&blk[8 * i..8 * i + 8]);
            s[i] ^= u64::from_le_bytes(w);
        }
        permute(&mut s);
    }
    let mut out = Vec::with_capacity(OUT_BYTES);
    for _ in 0..((OUT_BYTES + RATE_BYTES - 1) / RATE_BYTES) {
        for i in 0..RATE_LANES {
            out.extend_from_slice(&s[i].to_le_bytes());
        }
        permute(&mut s);
    }
    out.truncate(OUT_BYTES);
    out
}

#[cfg(test)]
mod ladder_tests {
    use super::*;

    fn hex(b: &[u8]) -> String {
        let mut s = String::with_capacity(b.len() * 2);
        for x in b {
            s.push_str(&format!("{:02x}", x));
        }
        s
    }

    #[test]
    fn cone_reaches_full_state_at_round_one() {
        let c = diffusion_cone(ROUNDS);
        assert_eq!(c[0], LANES, "cone at round 1 must be the full state");
    }

    #[test]
    fn cone_without_ladder_is_short() {
        let c = diffusion_cone_without_ladder(ROUNDS);
        assert!(c[0] < LANES, "without the ladder the cone must be short");
    }

    #[test]
    fn lead8_binds_four_inputs() {
        assert_eq!(lead8_binding(), 4);
    }

    #[test]
    fn permute_round_trip_is_exact() {
        let mut s = [0u64; LANES];
        for (i, v) in s.iter_mut().enumerate() {
            *v = (i as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15);
        }
        let orig = s;
        permute(&mut s);
        permute_inv(&mut s);
        assert_eq!(s, orig);
    }

    #[test]
    fn kat_matches_the_python_oracle() {
        let path = concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../dev/kun/wide_digest60160_kat.json"
        );
        let text = std::fs::read_to_string(path).expect("kat file");
        let v: serde_json::Value = serde_json::from_str(&text).expect("kat json");
        let empty = v["empty_domain_kat"].as_str().expect("empty");
        let abc = v["abc_domain_kat"].as_str().expect("abc");
        assert_eq!(hex(&hash60160(b"", b"kat")), empty);
        assert_eq!(hex(&hash60160(b"abc", b"kat")), abc);
    }
}

pub fn hash60160_prefix(data: &[u8], domain: &[u8], nbytes: usize) -> Vec<u8> {
    if nbytes > OUT_BYTES {
        return Vec::new();
    }
    let mut msg = Vec::with_capacity(HASH_ID.len() + 2 + domain.len() + data.len() + RATE_BYTES);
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
    for blk in msg.chunks_exact(RATE_BYTES) {
        for i in 0..RATE_LANES {
            let mut w = [0u8; 8];
            w.copy_from_slice(&blk[8 * i..8 * i + 8]);
            s[i] ^= u64::from_le_bytes(w);
        }
        permute(&mut s);
    }
    let need = (nbytes + RATE_BYTES - 1) / RATE_BYTES;
    let mut out = Vec::with_capacity(need * RATE_BYTES);
    for _ in 0..need {
        for i in 0..RATE_LANES {
            out.extend_from_slice(&s[i].to_le_bytes());
        }
        permute(&mut s);
    }
    out.truncate(nbytes);
    out
}

#[cfg(test)]
mod advisor_tests {
    use super::*;

    fn seed_state(tag: u64) -> [u64; LANES] {
        let mut s = [0u64; LANES];
        for j in 0..LANES {
            s[j] = mk_rc((tag.wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ (j as u64)) as usize);
        }
        s
    }

    #[test]
    fn round_is_not_affine() {
        // An affine map over GF(2) satisfies f(a)^f(b)^f(c) = f(a^b^c).
        // The quarter-round's modular addition breaks this; verify it does.
        let a = seed_state(1);
        let b = seed_state(2);
        let c = seed_state(3);
        let mut pa = a; permute(&mut pa);
        let mut pb = b; permute(&mut pb);
        let mut pc = c; permute(&mut pc);
        let mut abc = [0u64; LANES];
        for j in 0..LANES { abc[j] = a[j] ^ b[j] ^ c[j]; }
        let mut pabc = abc; permute(&mut pabc);
        let mut diff = 0u64;
        for j in 0..LANES {
            diff |= pa[j] ^ pb[j] ^ pc[j] ^ pabc[j];
        }
        assert_ne!(diff, 0, "permutation is affine over GF(2): quarter-round has no effective addition");
    }

    #[test]
    fn period4_subspace_not_invariant() {
        // States with period 4 in the lane index must NOT map to period-4 states.
        // Before per-lane constants this subspace was nearly invariant.
        let mut s = [0u64; LANES];
        let quad = [
            0x0123_4567_89AB_CDEFu64,
            0xFEDC_BA98_7654_3210u64,
            0xDEAD_BEEF_CAFE_BABEu64,
            0x1234_5678_9ABC_DEF0u64,
        ];
        for j in 0..LANES { s[j] = quad[j % 4]; }
        permute(&mut s);
        let mut period4 = true;
        for j in 0..LANES - 4 {
            if s[j] != s[j + 4] { period4 = false; break; }
        }
        assert!(!period4, "period-4 subspace is invariant: per-lane constants missing");
    }

    #[test]
    fn constants_match_derivation() {
        // From the all-zero state, one round is QR(0)=0, ladder(0)=0, rot(0)=0,
        // then injection: lane j must receive mk_rc(0 * LANES + j) = mk_rc(j).
        let mut s = [0u64; LANES];
        permute_rounds(&mut s, 1);
        for j in 0..LANES {
            assert_eq!(s[j], mk_rc(j), "lane {} constant does not match mk_rc derivation", j);
        }
    }
}
