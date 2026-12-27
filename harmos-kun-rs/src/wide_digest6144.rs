//! HARMOS-W6144: 104-lane sponge, capacity 6144, output 6144 bits (12 squeezes).
pub const LANES: usize = 104;
pub const RATE_LANES: usize = 8;
pub const RATE_BYTES: usize = 64;
pub const OUT_BYTES: usize = 768;
pub const CAPACITY_BITS: usize = LANES * 64 - RATE_LANES * 64;   // 6144, computed not typed
pub const ROUNDS: usize = 12;
pub const LANE_SHIFT: usize = 11;

fn rotl(x: u64, n: u32) -> u64 { x.rotate_left(n) }

fn mk_rc(i: u64) -> u64 {
    let mut x = 0x9E3779B97F4A7C15u64.wrapping_mul(i + 1);
    x ^= x >> 29;
    x = x.wrapping_mul(0xBF58476D1CE4E5B9);
    x ^= x >> 32;
    x
}

fn permute(s: &mut [u64; LANES]) {
    let rc: Vec<u64> = (0..ROUNDS as u64).map(mk_rc).collect();
    for r in 0..ROUNDS {
        let mut i = 0;
        while i < LANES {
            let (mut a, mut b, mut c, mut d) = (s[i], s[i+1], s[i+2], s[i+3]);
            a = a.wrapping_add(b); d ^= a; d = rotl(d, 16);
            c = c.wrapping_add(d); b ^= c; b = rotl(b, 12);
            a = a.wrapping_add(b); d ^= a; d = rotl(d, 8);
            c = c.wrapping_add(d); b ^= c; b = rotl(b, 7);
            s[i] = a; s[i+1] = b; s[i+2] = c; s[i+3] = d;
            i += 4;
        }
        ladder(s);
        let mut t = [0u64; LANES];
        for j in 0..LANES {
            let k = if j + LANE_SHIFT < LANES { j + LANE_SHIFT } else { j + LANE_SHIFT - LANES };
            t[j] = s[k];
        }
        s.copy_from_slice(&t);
        s[0] ^= rc[r];
    }
}


pub const LANE_ROT: u32 = 17;

/// Stride ladder diffusion, in place and forward.
/// For each doubling stride h, each lane xors a rotated copy of the lane h away.
/// The inverse runs the strides in reverse with j descending.
fn ladder(s: &mut [u64; LANES]) {
    let mut h: usize = 1;
    while h < LANES {
        for j in 0..LANES {
            let k = if j + h < LANES { j + h } else { j + h - LANES };
            s[j] ^= rotl(s[k], LANE_ROT);
        }
        h <<= 1;
    }
}

fn ladder_inv(s: &mut [u64; LANES]) {
    let mut strides: Vec<usize> = Vec::new();
    let mut h: usize = 1;
    while h < LANES {
        strides.push(h);
        h <<= 1;
    }
    for &h in strides.iter().rev() {
        for j in (0..LANES).rev() {
            let k = if j + h < LANES { j + h } else { j + h - LANES };
            s[j] ^= rotl(s[k], LANE_ROT);
        }
    }
}

fn quarter_inv(s: &mut [u64; LANES], i: usize) {
    let (mut a, mut b, mut c, mut d) = (s[i], s[i + 1], s[i + 2], s[i + 3]);
    b = b.rotate_right(7) ^ c;
    c = c.wrapping_sub(d);
    d = d.rotate_right(8) ^ a;
    a = a.wrapping_sub(b);
    b = b.rotate_right(12) ^ c;
    c = c.wrapping_sub(d);
    d = d.rotate_right(16) ^ a;
    a = a.wrapping_sub(b);
    s[i] = a; s[i + 1] = b; s[i + 2] = c; s[i + 3] = d;
}

pub fn permute_inv(s: &mut [u64; LANES]) {
    let rc: Vec<u64> = (0..ROUNDS as u64).map(mk_rc).collect();
    for r in (0..ROUNDS).rev() {
        s[0] ^= rc[r];
        let mut t = [0u64; LANES];
        for j in 0..LANES {
            let d = j + LANES - LANE_SHIFT;
            let k = if d < LANES { d } else { d - LANES };
            t[j] = s[k];
        }
        s.copy_from_slice(&t);
        ladder_inv(s);
        let mut i = 0;
        while i < LANES {
            quarter_inv(s, i);
            i += 4;
        }
    }
}

fn back_step(cone: &[bool; LANES], with_ladder: bool) -> [bool; LANES] {
    let mut rotated = [false; LANES];
    for j in 0..LANES {
        if cone[j] { rotated[(j + LANE_SHIFT) % LANES] = true; }
    }
    let mut mixed = rotated;
    if with_ladder {
        let mut h: usize = 1;
        while h < LANES {
            let snapshot = mixed;
            for j in 0..LANES {
                if snapshot[j] { mixed[(j + h) % LANES] = true; }
            }
            h <<= 1;
        }
    }
    let mut out = [false; LANES];
    for j in 0..LANES {
        if mixed[j] {
            let base = j - (j % 4);
            let mut k = 0;
            while k < 4 { out[base + k] = true; k += 1; }
        }
    }
    out
}

fn diffusion_cone_with(rounds: usize, with_ladder: bool) -> Vec<usize> {
    let mut cone = [false; LANES];
    cone[0] = true;
    let mut sizes: Vec<usize> = Vec::new();
    for _ in 0..rounds {
        cone = back_step(&cone, with_ladder);
        sizes.push(cone.iter().filter(|x| **x).count());
    }
    sizes
}

pub fn diffusion_cone(rounds: usize) -> Vec<usize> {
    diffusion_cone_with(rounds, true)
}

pub fn diffusion_cone_without_ladder(rounds: usize) -> Vec<usize> {
    diffusion_cone_with(rounds, false)
}

pub fn lead8_binding() -> usize {
    let cases: [(&[u8], &[u8]); 4] = [
        (b"", b"kat"), (b"abc", b"kat"), (b"probe", b"domain-a"), (b"probe", b"domain-b"),
    ];
    let mut seen: Vec<Vec<u8>> = Vec::new();
    for (d, dom) in cases.iter() {
        let h = hash6144(d, dom);
        let lead = h[..8].to_vec();
        if !seen.contains(&lead) { seen.push(lead); }
    }
    seen.len()
}

pub fn hash6144(data: &[u8], domain: &[u8]) -> Vec<u8> {
    let hid = b"HARMOS-W6144-v2";
    let mut msg: Vec<u8> = Vec::new();
    msg.extend_from_slice(hid); msg.push(0);
    msg.extend_from_slice(domain); msg.push(0);
    msg.extend_from_slice(data);
    msg.push(0x01);
    while msg.len() % RATE_BYTES != 0 { msg.push(0); }
    let last = msg.len() - 1; msg[last] |= 0x80;

    let mut s = [0u64; LANES];
    for off in (0..msg.len()).step_by(RATE_BYTES) {
        for i in 0..RATE_LANES {
            let mut w = 0u64;
            for j in (0..8).rev() { w = (w << 8) | msg[off + 8*i + j] as u64; }
            s[i] ^= w;
        }
        permute(&mut s);
    }
    let mut out = Vec::with_capacity(OUT_BYTES);
    for _ in 0..(OUT_BYTES / RATE_BYTES) {
        for i in 0..RATE_LANES {
            let mut v = s[i];
            for _ in 0..8 { out.push((v & 0xFF) as u8); v >>= 8; }
        }
        permute(&mut s);
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    const KAT_EMPTY: &str = "a8f378e19495b8842a85aa58eb238db4e06cb4537ef00d1b728352c21cacccebb36afccfddd5cdd9b58d602f576e41a01a14271df7292118c9378d3e56e1bed20acfe9b869e01afe7d68dd8ea37115152fc2e4701c6efc81be10e14ed4ce559d68f1a95f3a3d5eaf7a40c18d37388ff85b31ec515325dfe43a4c24e10c68935986e3e97b3ed15a62bf994d58d8637f7af3b3d089781b269f38d75f8b7af60c54b269e89203f865a2f584a00e10478ef2fd05b1e475e9a534bbf2e06750f263ad745bd45791c56b0dc2a521793cb346ab101b4b70179ebc58143e8471a099dffb4d2f5ba18d9aa9d09b460924d125982a566352df0ae1eedd795a627c41c42c8acc0e1b76ba527bf84dbb588b7a9ca72ac054d438bfb25e1f018ad80991dc1d716e73545318dfa8df89aec9a2540c6bffbddc03a77236d2ffd0bf162c4cca1e2dbcfbf4ec4dd81ac26e837578e684dbfb3d05975572f01e8e21f6e6ecdaafddd1aef69927a46eb9ad510c8ca5d57c50d7b5ecbac2c62e29a4d8963c9e9b5a8dc772fb6739449d7c2eed411bbba8fc59ca3cff7fe549787fe6d9f37ace632954a55724ac5eb487e101ae711f1f75de38bc19b87a4278b6f45c917933ccc2122f1ed157f462b2b0c3496bb9a814bb5b8ab7640005cc0d9eaf216ffd8528950225283f3937a2b3070e5b6f53f5c4a3035b3a4d9b1b15bea78be4a8bd6c977622a60bffbcbe7223919cb20b15520b518bb00552370f6d012a6e6be9867239e9120635c802fb6e90bd37366d14fcdf2a7ed47f8753d56c1a2d23ba87ca2b0a056d7ae89a22c1cd93e776dd24fe83c88ea383a58efec840109d55de53a698b11ea88815a044e840cd5df1df49cbe24b2bc4fb1766fc468d78faf7f085b7b5a232f082605206d467bcc9a159d0bbb5bcd69eb661fe5448d4c841870a7d58dc880028f1d4d8dd70856b23b102869c10bb3fb3f59f9876085d0f855a36ec98f551e789f598a696c0f364c17d14b09257a0a6eedad149624153c5dc483775a870af3a0ff92b1fbd2142ed63873385c8bdc9cee45010bd9bc274970a198d4e085aac418ece56";
    const KAT_ABC: &str = "ed562cd22babe9ae06cecc495f96fc6ebf3b08a838b6fc7effc8a3d4781186d859f01dd6a815cce44d328251829bd270934338dcc7b0e706427806f0abe3a6a3a7f3e1285a7d37ed7c32744549df78406e8a71c57b28ebf34f4127b218dbb2d1493a95d54ce3af33133b9602f6f0991d4f4ec116ff204dc18c1244544be450075eb7942be6a3e29abbe5f8f04c41c2267842311ec7c99e2e306c05cd9794c6b1a34a28d9c9e9f6bd9586a9c2cc884c239908f7d7e2e4e380f0a285bfe8c0c992026810012c7b9d8d6e610a22e295cdd26adc3efa36f20cc1a4ec7ed050f8bb4d27cff475183f3de2c72508aeec2823a32cbfb8a6942227bd23a227657e45565f212b7cf643f91a067f8486d5faa996ff1f9b51a50161e5c21da182339794bcab7a7e888365f6c9ce3ab55c816e0109a45a33498916a60f37c068808a7f8c30f7b75d13e628e75d9e05b3eef2bffb4bd3d0a0009cc9cba68ef9cce1347231a6af6928b79f07207a13044f6df7cc7da6220bf2114aec7e46dacbe46d9647e47c551be796e566068d1bee9a254efb73e65139b85556586ff3109c05069beb0bc91b095f2b1761f14a0626ca0a0d86b28d44a12a147f93c872fbeb2cd578f300645a4c1241300ce75de512fd6280d2d28d8372213d4fb681d71697289abe4d675ef26376090d22768dfbc85abc42928612624d913141c3ec09df279a9f221c005d6998b384f1d711c98025a27e216cee55a36719c9ed03241cf0d3c106699f8625bf9bb1a17bdf78856fc013cce58e92190126e9fb641064bac03cf63ccd5d5f5f1545c7f2cf6e14e47ae6a5b16025e014d1989632b06f589fa52c660fc771de685cf4f7de5eda416171bc5737d09987dae8cd39124d4c02ca4cacfa9d9b440c7b27bc6989b292c60539a7b84de2f744d87f186a791db2f9ab0e90200302ad6b986f7050ea630bdec187a9c58b3f074ba88d5f4b8ca156b8be9d9b822f008387c9a7e16db0d80debb0c12de3c55bf40b1a0315fa70408d79677a0fbc7c3384870dacf2b558f7caee3f67ab6f9bcbbbb9ac6e6f718b550033e1ec0bccbf96d866d519";
    fn hex(b: &[u8]) -> String { b.iter().map(|x| format!("{:02x}", x)).collect() }
    #[test]
    fn kat_empty_matches_python() { assert_eq!(hex(&hash6144(b"", b"kat")), KAT_EMPTY); }
    #[test]
    fn kat_abc_matches_python() { assert_eq!(hex(&hash6144(b"abc", b"kat")), KAT_ABC); }
}


#[cfg(test)]
mod ladder_tests {
    use super::*;

    #[test]
    fn cone_is_full_state_at_round_one() {
        let sizes = diffusion_cone(ROUNDS);
        assert_eq!(sizes[0], LANES);
        assert_eq!(sizes[ROUNDS - 1], LANES);
    }

    #[test]
    fn cone_without_ladder_is_short_at_round_one() {
        let sizes = diffusion_cone_without_ladder(1);
        assert!(sizes[0] < LANES, "the pre-ladder permutation must fail this test");
    }

    #[test]
    fn lead8_binds_message_and_domain() {
        assert_eq!(lead8_binding(), 4);
    }

    #[test]
    fn permute_round_trip() {
        let mut s = [0u64; LANES];
        for (i, v) in s.iter_mut().enumerate() {
            *v = (i as u64).wrapping_mul(0x9E3779B97F4A7C15) ^ 0xA5A5A5A5A5A5A5A5;
        }
        let orig = s;
        permute(&mut s);
        permute_inv(&mut s);
        assert_eq!(s, orig);
    }
}
