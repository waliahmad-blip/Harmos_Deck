//! HARMOS-W12032: 196-lane sponge, capacity 12032, output 12288 bits (24 squeezes).
pub const LANES: usize = 196;
pub const RATE_LANES: usize = 8;
pub const RATE_BYTES: usize = 64;
pub const OUT_BYTES: usize = 1536;
pub const CAPACITY_BITS: usize = LANES * 64 - RATE_LANES * 64;   // 12032, computed not typed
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
        let h = hash12032(d, dom);
        let lead = h[..8].to_vec();
        if !seen.contains(&lead) { seen.push(lead); }
    }
    seen.len()
}

pub fn hash12032(data: &[u8], domain: &[u8]) -> Vec<u8> {
    let hid = b"HARMOS-W12032-v2";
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
    const KAT_EMPTY: &str = "6376e63abcd2c57faef729b772c7c8ee006b2352a36b8109c2f2c54cb88253fbf6aabdc4a0c869fe219384a5eadbf691ae4c7be99be6431a8874001c33f1db7052d3bd48d506a8ffd499ab0d6e82f758b4abab0aa6d83cff60d181426b16aee428b6bcabe0a429920e405d32dd78f7496cb4b1c25852d43026dfbcc3d3b09014c649579e0021de107d231efe99afcf71b01b96e0e3ce5278e281913c04d003799ec70b1eb95bcf9056296328b3706c715900369073155b9cebbbcf05dfd61a41eb2b3e160269bff63183eb4da308e0da1b876cfdf37e1a14fc797585a99b98240f25ed8b1f234d28cd6284cbf0f3173bb2ff8b85dff380d15bc4d2203eba79f7c53379e5bc7df7207ca92135e8820de49eced2ddf8b87409ef349a49e4a33a846a651af9e4540623eea7fbec2ea1895c9130b66f1a12c1c0cacda577c9083107f510089203901ac0ef7c4cb16860a7039ab552148791f09453b483b1516c4ba2d973260616f2574e0aac73577853bf7f472946b7ff469027ae5f16fe710c48a36886e303c743a0d0d0caa0b11b6f58c700c5ca989c32687f7d56994c5266a612d68308db7e273de3c07c32513896b05b09d24d37f950ab86101859f791e0c0c226c6f81d3a32c1b370f4a0d468988a108c77a99d4790657465637a5431ce3128be5a951c95bf2fb3d7d003178fa96078bba28608a72efecba93a511881993d9f9e22cde67a14a8ecb0f749e953091101064fe39309b6f9d2eba660f215781b6b7846e0810b7460213382e9b94c0531d4f88a54edd0c0bc1b73816d1e3d378d3e739154e7325bf91fb5267015f9171b06e684ee782efb8f96f9735590b2c33d8a1c60c0f7b1423f677543e868141c93af5b65f6f08e9d21236580731af640e8cd206cfc041dcc10113bc9d38ad7a784a9ca702ea5546dd6baec986ea0b596b551336db6cd37d2105bceeb8d52213952eaf88e3893b41e1cb2ce6752649d28f66e982970b103c3baa3c6a474db647849549e9e7935016e8771e4599ccecdf5be946b022b28405d3100c37e9a6eff7f631bae1edb8231b5bf8d2aa7ad17d8cf9b2fa5e4f5d1bb0e7c2aa938b1b036f189f4ffcfc1ef01722c1b2caa02ef1da67b425b68deba728b469a567784676ce24c4d806ea04ccacd0f7697f0df101a32e53fa147b3b63ee0b9625fb79d44479246749cd3148f7a784c42c8a1e57c8ee72eb997f8f1120c6ab71ae421ed5fd1b069bd370247de61778132903793f168013cf500e74e0bf29d3e6e9c890fab43681f97fcdc2981d91e20b1d418fcccb54c8b7a3da9682dfdc24138df014824adb407e5d1897c76397a4dc0e94442f39bb07a68e8cdb13a995ec8940a20cd8c03ebe1970825575843a7aaa49bffa678caf992d2015c110ece254b720885d1af77b779aff3114a89d3e663a9707a2958e16e9488352eda767853cf3ab21d92c82c987b70e4271ef4df49fbef289d43455a298bb406e007b9c2d800adb4b02540fd26b2d4f8be1ce1807e01f8ce3fcc91966e1a5321c748bbf5826df1471657ee356dc30e383f6df2e8d79fc05072e0c9809756976a77e23ad868aad39ada176345ee1ff959859a436e910ed03dad10d492bc9f97fc30695b18437113775fcbc37e9d8a52cf7c0f460e6b82e3d8a16c919463dff6b679891f417db9efb89a276998537e29b34eaeb8044eebd1d377a101f6d1e3d6efaae71a278593ea7696fb31bf4eb1c5e11043f0ca6a29f3538e25963a48d59d6dd8fbc5d984da1814ba691e0c51c65b0d74c15c168efb99d5e494b218d233c0e7dfadc5e3fbf83516324695933cdf455e84738b0b60db2cfabcd9f75dd4576c095222df9b5bd644093b7e3c3a5c89de80a448cf4dc615f9fb7ac81f40915a9e12fb0bbcec886f61e7b23977bbff906a03051e0405672b817c9517c62e3dd9fd527ce2d3eefc8fab05a1c663505ce861617db669e3d9634a143757dfa7b7a7aa8ba891c05ec3909b5d28c92dcf2db1eff306f66331276b17a9067b4ff03ef40356e504428d49604fb7801cd2d493301a3ce2f9fc4b55af5f6187c043ecc368b7beb001d658a3161ca312cb0b9ea834f94c74a4b6389c98aad558954831620d5f4e32f81d18c023cf8d56c80f890bf08d195e1172239a6fe4f4096f3d8f7f35cf";
    const KAT_ABC: &str = "6c792337c224b9eb06d05131d5b38eddb41632c95c6012318f6e3d18d386908122db597166f22453f9302fe085a724ac0bc0c2349f8f997508cdf3af8415ddd04967d81a25905efc13c077c7bfb5a6aa44e0bdd3ce99298de0470feb2ec3c61b41477efa848ac6df362f9beb982e6c976f49cfdedafa0530f257b31eec34f2c8fb2e1ac397683c31f61ddf8ee876e10cd216536839202b423c66c9b1f5146a8d2fecdf86c6f4a6a00ac1ec21581dc2e0b46d095dce868249ff60bab926188a21afda244fcc4b97f5c233bf6637151a6b5eee864217339328ce31f7f8ca8c46eabe9f78aedb564d8abcae13f5651db70cb0d6713bb02c7a3b8f56adafddb7ac744b96d32100459b0d783743c6e05a6a114cacbcea2ec842d917b69e9271b21c3dd985f9e258706a4527ffc906efd84ef68ca3b42ba23bafc8d31c843b598487dd0c5c9773a10e83e41f96a9c2048abfeda14b0c4f546675bd252459dc4d65d59b3f2bf2bb7cba32b78cabf159d50078bbe1f3bb263b36af8337b20c154fcedd6ff4898eb658c5bab3c1c9a99ad39efd2d08b12ddd489846f68104f3088ee6d7ce64601b9ff699254d08718e8d3bbcd8b8b3bc5a78c139741f39ddf4ac9b2ee85e153114d235ca3bcb5d88d52af2835af59f950d01aeb0e74413ee0e04040fd9fa8195a8c661f4513b5d8bd2b7f14819eda6284003b4bb5e68a510bb4945f3ca30c99aafb65fb87292ddea49f24dd39e38f21089fd34211f952e41fa758533027536a1b2a2550aa93e171d7a0aa49ae90ace699889212e9a88ba607b6fc2f4b0bfc06da9a93a0266e8f86fffec79ca673eaa339659034141432e4a2e07ad34ba5b950fb03901095b38e80be259b372269cbdc682996d829122f2f6174232990b78e9494745d7c869400ef30bc15bbf8e7b41a7ac92a446af6d42554940d510fda9895ed67eb4d56bd911f3af84390a32d4dee19a9ccf4b2360fc54f1519b8a43f513d47c2b5b88931f15aa2e9d6c2d459f2254b076cc62f91a17ed7f9ca8111ef6463b52819b69a7158c272aa1f30a1ba27e2b7292771963e602fe902111829983336d87ef1ecb07fde4d33decef88100a4a6d2c9ebe8d320824364ec5d6a1f237beb3137e36095268f25c7906d157cbb60af42577353c025c4aa240bd4bedf1d36715b1d5cf31b50693a3bcde1a429e249f1e1565e8fcb560e67f70e042537f9eb81b5bf302be940a719ba462b3b536600475c99f9e7b996415acc29d3ee5320770a5932f5041b38e7464df81d72666f7663119db105a8e4e87a65a94a5cbc3bf63e7ff033186fe111eb01e09f7f732e7b513c0be396b7d072b524b48867318258929c0aed2e4ba94ba120092a5c855d779db7c92911adb2308aefec18ca91c2032272b24c6d013b28b55dfd35043830d2890bf48e76f8a0140574c42e6424aeaf46a545ac2b6910e224872d3bfda5f45a43a37a919f903e067268f301edf9bfd45636e52f951c4faac2f70c84a54ddd23762b3e4548f63b4eea3e1766e6b7b477ebb9c24e3a326ad3b2980368310790ae78f809c5106d12d15b64d7ad95b15cfa95462d5d4630cbe6d66cb17410b0d7c85a34508642e8abb371c5c5973fb608a82fe8be5f1e17703d00d771330c02aa93d21181572ccb620f9fc73496a828bbf8a767f5cf2c8dabbd87cc890c46027a3e71fa222f5dacafb41c270aee3b2a24033589713b7666ae201512d82d8ccdb07f5dac606e6ef0621f247efc7fd010d4b04372d7f618c3ab2f89533232904aee7b085b629053e4abb50f39dfb22aad5903940cb3e805a065e70da8a1899e869f4bc48e36fb8f5693dd94f3a2ae36c75a4be05bd4e5c30764098885ff2d6c605095b264e250dbd17f6379b41b84ad5a8378b760ea54ea78893e3382e78d3e90003ba681820f15585c2c42f8749fd09a25a7213880ed9c2c4f730ff69efe13c8ab438f5d4b2f034492bf404586ddbb8f975f19ba516a91349bd832f1f2e59b5370fac6cb49d9351821699d357434f159310d4b983d44b9f3849d3f64d49f1513244f61d6078a43d57654d40cf30db93ad2523af19953741267c966f1f64dc8cdb212ec5c1dd23a7919d923d3771cb5d57dd9f5654b9fe4efe9760676ecef476b80c8a1e957c0511305a935c2d39990f5933";
    fn hex(b: &[u8]) -> String { b.iter().map(|x| format!("{:02x}", x)).collect() }
    #[test]
    fn kat_empty_matches_python() { assert_eq!(hex(&hash12032(b"", b"kat")), KAT_EMPTY); }
    #[test]
    fn kat_abc_matches_python() { assert_eq!(hex(&hash12032(b"abc", b"kat")), KAT_ABC); }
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
