//! HARMOS-W30208: 480-lane sponge, capacity 30208, output 30208 bits (59 squeezes).
pub const LANES: usize = 480;
pub const RATE_LANES: usize = 8;
pub const RATE_BYTES: usize = 64;
pub const OUT_BYTES: usize = 3776;
pub const CAPACITY_BITS: usize = LANES * 64 - RATE_LANES * 64;   // 30208, computed not typed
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
        let h = hash30208(d, dom);
        let lead = h[..8].to_vec();
        if !seen.contains(&lead) { seen.push(lead); }
    }
    seen.len()
}

/// Hash with the pinned W30208 sponge and return the leading `nbytes` bytes.
///
/// `nbytes` is clamped to `OUT_BYTES`; a request wider than the digest width is
/// never extended. The returned bytes are identical to the leading bytes of
/// [`hash30208`], which is the full width entry point.
pub fn hash30208_prefix(data: &[u8], domain: &[u8], nbytes: usize) -> Vec<u8> {
    let hid = b"HARMOS-W30208-v2";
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
    for _ in 0..((nbytes.min(OUT_BYTES) + RATE_BYTES - 1) / RATE_BYTES) {
        for i in 0..RATE_LANES {
            let mut v = s[i];
            for _ in 0..8 { out.push((v & 0xFF) as u8); v >>= 8; }
        }
        permute(&mut s);
    }
    out.truncate(nbytes.min(OUT_BYTES));
    out
}

/// Full width W30208 digest over the pinned sponge.
pub fn hash30208(data: &[u8], domain: &[u8]) -> Vec<u8> {
    hash30208_prefix(data, domain, OUT_BYTES)
}

#[cfg(test)]
mod tests {
    use super::*;
    const KAT_EMPTY: &str = "c09f92879926c302c4c9378f150c934a3e427bd33aca2d9ea92892c2fc1e01c52556877ca74ae3878261cb39ac56be732cad4b14ab30390b9222c0fa92299e3e371719829cf89f5d6545eb55c617c6f02225560d0c2577f70f4b62112e9631d7d559c816b350ec753d10c73dba1e75eed8a95cf7d223b71e7fbc5a8b6de213bad4efc5280b91f7274ed152b9c1304fac26e4576583d32bb2e3c0f373cb8294aeb57c6e372a5aa1e4752538d3bd4c465162b979d41937f785a9c0450c07a78032fab0ebcfc9e9faf19d619604443cac665d03c54b1bb1e12b7618ffbb99bb522ccea51ca2ef5a589038ed9f9f7c86d6760383bd35ec441976972392b5aadad3216762d05c8d72d22f677d5f9cec5f073d4d1637709de905694c1cbdcaf1e19ef62007cedb12095522d0dfecd678b8d156bf9db5cc1ecb7cb7d3d07a7d429ca5da56713e96efbcd7c1b5abe5a1a11c80d155cc78eb820a28f6ed8320c36cee36c4e51909b0938ebfc6567e58b3ea9e9bd04d673cf681919276e70851e892cba6c6e6aa049ab63125e73882f8988efaa3c311c2b9e648ecb967b482de9f088d0e7e5ddb62a39b225867b36f295e7e5b5a0223641285cebd3096df44c3e9a9b76644185aee4ce33e44914f2e472d8f67d65248a5dcd72bbcd5b440256bff2d070b655265c680cc6ef642a28ea8862f06201b76152a7add670b57d69a3d05cb458111d8befd19ecf8d7486d944e9efcbb8fac33de07eef3488c55a4e7187abee192e00b774a4b3a57e43d0cc4a5ed555119d7023e0ae7010f806235feaa0f751871c21949534f7d280e3e420e791b81f7fdd199bba57ba0dd8938f355f88629e83dfdb67d86b69066904f70dc89081ce6140039f70fba27fac448023601fe95b2b5dae5bb5eb64123d81125be8f9bbdfa12310e1ab4aa456bd6d371c444bd428c78b93f57c9f93d3f06fa5b9847d4c31bebcd7fae0d574ccf616c4837c3e3e6f4092025c9c712ffcde0aec92dbd9164aa7f22dc21a5185b4428f2b1bd218f69c5212848b9a9b1c997dc1ffb105b3551d60bfa51679790b68954bdcd3a8ff29dfc351ff56618d657868a058bc88c7c9618ecf8f7dc358f5927107527035f926912844e67b754fbe7e0b9bd22bfa659dab9cf1208fc54caac9f47d34205034ab9d2abed088cd04e020f791e87d29a84488ea1bc8ca940579a2abe741f9825f0fba767b11022f0d560fb2d9ecde6ddfa1ffbbb055074893648c298e6030ec4e689beaad7ea5a1c044f6c345f42a8da8c2afbd95ef73af8d4fb2f9b47fdeee50cfcc256a43b7192f644aa5b94b2791605a5103a3e3e9cba5562c4ec9d8f41eeef5713582b353d03a3d4ef0e210a000977ce8bc2d10cd20eea3c65723117bc4566dc455aa0d80c88cad7a664366b0c526fa553597a9cf100c497e26e7969151df4245c508b3750455c6b3b37fd378dd9e83727681fd3d9e546b69bd84246a105a6f1b8971fd6c3937d6e6944a2fd0d5297cac667c4d518b423718eaba41e5507e599a0fd6591f54deb9561ee775648b7417f5bb2a09eac68d35e66510cccc7b593d0eb9874a4da3e3624ff47f26f2a971fe965e981d8d63234263a4fd4b50d7d0c9c0d8b03ff9f5bdc38c04f3936434df3068583401075c70442f278919781d235cec4d1721c5dc97a3f673c22e264fa7fd310ec9d047e474f64d0a8087d69416b0eb167f896a3351ce28859d5bf51e61d6d9a478f2fa2973a634b4d3e61299010c4cf459fc063724f6b662028889aa890e78715034bc127004ec2d8171ee2efdab9c700df601e03ab955933fe8876fe60fce8c3ae1fd42801418be34318ec19cd1c2f1ebf6b73aaa801060ce4331baab10936fcb3ef71af4ba52b4962543c3a7d6fda1a8ae8ac8b45be6fd1bb6648bc234c1227b3fe862d0ab95831761fd0c90a4fe621630fc2a2710165fe280d976990e0cf7d92d9d3cfb230f8ed7494f003dcaa5d853c6fb1d747eac62fe51ff8f10d41043ca492f7b3243f92665c21163e71bb336683cdef1a01a77e43cba858c869d96d1a4044b47138239cf0e051520b237e429b6d5f7888a439f8bd6159ff02cdeb9ae8355a60badc5814e0567d217242ccd3599825dcebb33880b21029e324911eb2c6629d5b51ed051ca110c5ecdd621f7fa0abd3aa7528e56be5fe1e80ffe668243cd56a3a3e5aff078d859d817c2c79f98e9526fcc139af3ea78839e0ba32b437022fbec0f4633ff5f9b42823aa3be2078a2fbcb5ccef2f266c29dd77992f1ac164b36023f11e695eee067c74ca567d84c097d31dd9d04383f869bf7a3bb20e3b01dca1011e1764af199da5130fb159730bf7c32ad0c8ad76857aed6c61d8c5a2d8b7f6f1a7f55e15d031739032227afc99cf8e3e36fbef23cad63af9de1a37404087addc900335f2d8239f9233c322ba47453a92a783b5fa79f821cd220072023b83d7d37ca5d8147f4a8791064c94d3b7b425db5677a51455336333812107b3d3d6a5cb8d2eb0be878baa50af09d35c97a618b6fce4e80f1a569f59f9bda8d7275b924082e2471d9c61fcdae17c1240e11f11fffe618b2afaa7f4e74527206b4d181754f3bccb3a53942eb2f8d5f0c45917adcf417bb626a121f2fc0c8d10c39f170cdf88662185398d4fc05e93340442a0e9543c0f159923971993ffda0026d8580868af190318f6310caf71060b307ba12ad42ca181beb75a5fa4d27693b5322cb8fdb5c199a2dd8849e6fa033945b8b617327eb8fcbb0e4cc648b42d1765bb6c98cdd583a2f7ea670aa36242e558317aef64fbfb881b1831904ac29370baffdf4d83cf0ea8fa88986420004cd88753b845d8c98788b66d2fb44aae43bbc0c18486e15644b29f02af7e5024cd4cdfb20ac21e9184e19b093b783ef0ad31cda1d094ffb694abe29d5e33ca24c0272441cde0897863c41889492804a6845f9c2b56dfc688e4f4c2bf6970231c8d1333ee6a9084c39447c89fa0f8002a1ad9f16b7e081f3ff2078010721291d21907b9cc44003dd8752ed6a8f84f9fba09f1b146c662e7474cd4a5d3586fd12260d4503097adcbdee9ab474bae8c9f110c054e905524f4d87edfbc4dfb8e9106f5f26a1eb7b75b0beb2b4b5f6b02c4252d2dab406964566b901a964c79b631644a1ccddaa00dd40b4d04ef4314900b017110e5b2442be14ced7e74723b97e93618570adfbdfd5c528188c9832906c91ae3ba4a8085110fef2acd99c161bb03859ba9b2f8dd442c3fd9cb39c0a124174c739a68e2b07845ca7167d4a02235bde502ae1e21b1d1dda82fa111e6dfc24ec18918932e50f214e5d7d68c43c3343150aa7fe6918dccba779c5ab1ae6fd870afa77fe5eda80fa03ebf0f23778cbddaa99e1b8c786bf097e1064f6dcc202a3a0f9330b64affffc413bf4c22ff52093efe5ab71607fb6104250f8cac127ac93d8c9672e1da6746ceea4c9114a50f391efdba5f16dbcaa2cc2810bced70dd25227d75cbe0b1d34c4a3b2db412f243a2dbf36c8f6a227a59945fc9c88333efba823c7bff41108d18bd37fc9ea9369f50dc0a48da36298bfd654fca1f9423d612a6c171ce7e4ca711aec7c987c63b7f6755ce0bfee3d509eead793e417bd155d0f272b8cba903616166d29848dd07e63741a8ef619ad9356951e6467233984db058d8bb0f18b97a65f479058c022609b2556c491d6aa00e198a2097c057a7bf9e75ee532ebf2ba330c3dfe9c95565b866b484cd943512d08888be990d600a3cffde072c87ccb052252db6d4f5187e09ffffd7a225170b1d2a35371087cafaaef9fcea7fe9b3a3ac185b85471057457b527caf846e96bc0f77b21b03f8c1ca8925ce1111610c51e583183b98a1dca94ab29b8ffbf81dd1f857534e7d8449f59ec3e48b29ac4c1f59c856cd826c150acf8d847424f2db889231894280280e2f36bb0c9985d9f7dbc0b09540c5f1ff7608105b7e36021fb4a3d0eaf2d044ee5da47ecfb639b93aa6b5388b7e7424a2267fd315612b19eeb60e16cabca848c0e6a48fa4f02edef0b19e7014e2093f7093d31f0e3c8d0cd685bd0f64f2f36a20f62c50f4da372539f6d02cc4cb661f3e748c0562122fb314b99eefcaed30afe6e24bb43ec7e9aa00f764fb3b89cdf5a8f8203a02a0cc48d8fe7c5da19fecbbe1e8fc5c8c2d37064dc46e209230468ed9f5a788e81ebd2f25f5d42a6ce43f4da03611beaa9750a150d7d494a3bd70577121a278c044b00c268fb1f7f055f477b62b22e52722e6ead5a74674cec4dc7a9cd5d7bded70e5197877a8bdc0eb71abec21800525236fe35325cefafe288732fe913940b7d6e733f2f35ec0edd9e8ee71f7ed910eee65b9c66731c498b5f37b489eb6d38f7188e544e62953578ead5738a9d3d72676cf188678376561ba6c569b74fc3fcce6ccfb61112a47c4401b66e174541b3d0f0c717e49e1a123ea8fa066ddc60538a641afdaa56d07b4dc941ecd5ac87870feb6487d722c863ff2869cf83da4ff69afd8dd06608600040eb708c480c5a5288a9e1d9950653942681d075329898739e44e7e6f64171c927b70dd975661ff419c493c8161d3d5e9775b3ad03b6f2406d029128d1bd6fa743e69f89b964bec8d7b341a005ef0a88a6d5e2c07624a4231dee6c5c3bb943d6677231dea77ee1dec981273292472f65b4c39a69cea9b9d87c867d73eb9e768f06447fbcfcc0cab7b829763402e415bdb92cf918f4209e5ac4e1333764a90f351686dbb379f7e46ec344afc4765918ab1368f48e79d3bba6ada3a1109ab1fba752fe812a5cc33349d837ef5f2a877a9fa14e93d3c22d523c34e406bd0ce51b3a5387d884992b3401b093f29323246a96dba2d77580dfe7929be2ea53d51ff6c76b717dc0f58726879e0c4694fad894911bd53934258603a7dfbb48b65d6d9a44f3648ae8d49e0c4a330444c8d676774893f7cb43af82da22d22cf7f22c6429a127319ba29abff06fe9a82426dc72ad7e0b6cf158c9b9f3677023305e997961aa38c1d6a47a0b7f01350a1c509c719c309de6aebf7bd19d56e5a98234f1d648323900c60d4a6481bfa9c9a07bcb290219f06db803044841e6fdb68baf948b43c04509e056a505ec038664ffee6ef68f3214dfebcb62df8a431659a4e061682672aa7c3a11ff04d099434c7f163e1cd3b1ae7566910d6322863652e7df27fe9921ef5a9ec4b78a47781e5bdc4b394ea6b016e5ecae51e0bfd382e8bb7aee4cb50d5cf44ed556e6da93ea37317e65f90abfc6a9a8e3ff32f7d4fa0c18ad35ec8c82ee74224fbd4da0033f6e2b64cc6dd926c33b3f13323609061cfde33fabee7";
    const KAT_ABC: &str = "e24d712f22b6da6be7c414fb7c7b772c12c3ada5df3449d7e0469987d7c2bdcbeb23c43e89425057ad738cfc17815bc9220a3549b118db712974952c768ceda1d3fe86351e13c831c7f41a2350c2c02cd9cff2c6d225cb762b1338283455418067f5a319fc4301694498ec21240ab43459c7f402efd20947710393d446fbee11953a32ab2efe9ed5f55c29229fe7bd8a6ee293f552d0418948423bee6a3c186d71161bfe7a18a8a0d8976256a25a29c9297469b7633cae77af56b1e78749eee9c941a0ec0513a8c409ed0703f3a19019c76b4fe4147612851827d4153ac559414f8ba7bef4262c9454f981a6849c689329d3331c7f4b185fd1be8783f4267d11daf8e406024ee794fc99744666b726569d6c31ad1373ab8d3f1de0b1012b55eeef079aa786e4ba6277595fc5383d588bd76c46c7aa3dc15650850e03e48062a1a49ff48a68a50cebf16912261ce1abde67cf3844c00d1b563ef81e666f6e4902427cf31dc0471d725fb03f80d97c6979d7a4efc02f3fa8b14434ae77632c325cd5fc61b49a28403091698ae68dbb4adaa9f99bef30a2070718b4a28229764d60cd535fbf54f220c2541c7f6e033b27311eee2a9a0b59288adb629f06f1904a07488306d0c3e9ed91d26d4c94a900fe74903416b8eae86af57f962f0eeed5a96b1aae90d3660781cf9960c2922070cc257470988bf7d73ac55eedfada2050247895c801481ca7b78e060aa9e97731837025c114b164637700ada8a00d8d266b8ace6c0fd50ef91f1b3a5c6809c10fdb719cdc5d7441646cac7cdb2bbde48469b2bfb7b909881a8376d06831402e4579f58ce78adbef2d399acd64560a68a6ba400957e53811f87d79009f2a2a0f8a70c99e932d735c824ba7cab90393b3a568b436616839d1209afe833c6b17f7b9054a26b65bcb94100843a6024d2f7d8feaeef4990a1a06b7c2bf896f202f59b75715440ff846fbcd652256151cc3fb31d3afb96a9cd84d18f783efd49767f6a065a5be889b7a74c9eb50d22a32371b7aaca9de42005588dd5240abe19c8d9107ef7e7f7f379ddfff3066cf52b6491494f732095e568bcdca1747076a35f7f14a098f2712417c3c77cfa560d18dff1498a18a0aec009eea457ce84a924c066b162d8f5fa60d564da9866c3c73352408096a6e5b60def1511416d191537dc946fac224be314b9ce85fbf4fec90ace4a1167d9fd9ca9e421d18db70d1f1001f5add869989da484d2153ba98d396b58dc31c88bdc65222a525359946b6f8086acd996c5b3e1aa61389e533114f60138024a08d818fc2aee39fdb272bd5222ac81591b709d5e5a6a58f1da55d816c7577e2229f86903099e5f84b5310cba4d3938d8b4826561f27a361ffac170573bf3dc6a1ffdc31eba96492161aa4f0fc062e748c1c37a4f604c36a4aedba6298c5b569bcd2fdf9fc849fdb3ef1c8330d90e129a9e9f57ea2f09408faf15f0e2829861a0adf28d90696d6ef93fe0aa7bfc8e362a6e42eae7382ded39797e261fd6927aa100def76bc8786a34ee55c6eae49f13b8fb5b70e3c2266628aa151150c185eccf8e4a9ef2f6f22b2c7e6dce93b19f17f1284d5ea7e95a2f59d9d49b159b46c7367455ee0fb66e2b8898d92d4d374081f9bdabb8ba79213d4de1a77e700d72340b9ed90e0a6b7b3d5932e1207b36c6a63a6e25e2052809b3446f981e01cbb883caa1e8f32cc74767af101b7679c8c94eeb8edc0af2820cc439f24c4235c1e003b42a0fb06a1bd56dd97efcd4bcc2699d856a03c32d2355f75be9db8450f074568c70bd62b859f2903fc6d2efc00186d8681cf49405f1b92aeaef75b96bfec7da74571776b9afb48dbd4b6c2db922799a36241e235bac59daa24b5f952ee8bcd089df0dae9a925aa11bf2647603dbed492dad53713f483aa816d46d16afb0f723674a44de49b81f83dc12f936e26a2aed2f03210afe9584f1d7d41f50e0faa7f33d3bdc47c19711ebbdc5247ba6cb06c4c2c7219d8ab990e2ac7f36e74c6f764dff0c32cd92d53267ee00ee73a10606172208e8699cc16bb7954b0d0f8708e65c0354e4ba1d46083de71a8d2a043d0fb9dc237b0881058899f233c40a8889c291a75c4b0b516ded79ef04b93c7ebc11c20a11f5077e8174b5fde671452e1633544b18ed3b0eb681d24c06d1420fe067b923112e0a73f928df0e23ef589145e1e31b3e37125bce33d307b0ff2f710dc8e60f4b15a8d8c53083836134e7b64e535fa18b2f219258aaf0d2f12cce71cc257eee5df5f2224691e040af9d8a11de7836aa508932ec698745abbbbb0750833a5ac7d645cb5596a7571ed62739b9c1727c5403d1dc9685c4b1eaf2e64ea2cf35149941dfb49de383957489c0efe5e53568cea41048012735b7a1f628f286e8e14db1d039a45bd26aef1472cbd1635161edc2f818966d400092b7dbd3fdd3264eb1e022425ba0db0581ae2e86871b97572bddec37f84ad35c2f98c05495c0c84767a7400172b2671a23fd1964dd3afbe3c64b1e2157c57ecbc2e862c6a98eece6f4c560063a7b7068edb95d8ef4adc95f0dac50fec5fd3045c89e3702d422756791c8ce55ce119b0f7a428937f65009839ba725746466f44253bd9eb33d8dd3b2369c719208f1844b298ec3a22b96d4e2a331a81ffbbe35cac9b9d25c8177acbe5fb3f0536e2358c7dde5ef5763909f21374441e9f1b93ca14eb0a8d660f84acec1d006536f4b135dcf74b5ca5f63125de90f39bbc266fe812af0afcdb7da05755e1e0a147754ce622edd4d2fe98ff49685295513800ca05152b19dc4521f4082d78974ac231e3646f695d0cfafb08977bbc74a5dd1f4d90c9d658342acb9bed96c8f9fb363ba849c4fecaa5342f7553485b8f3c05e6b94dd8b559ed645251f18b18c7c588fce5d3e59de674b95876c104657d4e80880428bcdd856525023489cc49678343769c0691b262d5bdc7b041bd5830dada1b51e2ef71ebfb398e65e243584ba1a009e8ace0454da92e2802595b3a072f1b2b8587584c83360757701f8728cb11926dd2059a48c93f59028686e46eb5c16d11dee3ff2d042ef7c82940a239811d4879f786d81684e35edb7e49783cf2a52ca326f5cd18d29d0303b7225a5e2af1dfca5eee2ae0a1e9cf55eec1d4c3055501889a8ac7900d266a3bc9654bc9dfce12c45ab08545f6cef9422ea7955e3ee9505659aabf67501a5656e2c8acce2394a43a065483001c646cfed274e7db6f18a08d0ac4ff8a75f51d2969b9a96f86afa472a995a7f8709b4cce4a757abd84d09836c9fdd1614ab311a7a20e564db649f2abe5cb552b2bfde9ed97b0cbdedb9fdbee4a267740b9f5911cd865f4b7b7dddf342e38234d058df39f6903a6da66eb0dfaea8357c3e7e0af486278a3d8f6173a37a64cfeaa08cc83ff0b8390210e45e89a060f830d3934e028b6067e0b06488a93568c45c140adc2b98af3053b67a6643fef50eb778327c0a8fd87305ae7c7a42b733e02ecb95ae9b99ebe390404562f84573874d85eca69a79b2632da8f923e75cd9867c9357064163cfaa006d8c1c3362f8b36e9dbd2a5e20f2c54b348ff11df4ac1b85589cb7bc7863b6c6d7e33c3151b4037e583d3ab6610b0bbae5334ee92b5ca499cd68ec0abaa8c025cf547b80778c539dd52ecddbef38144bdf2c6450c0de5119acf15df5c09b41800145744e66def6bfd33582430045507902a69be9f7dd8745f1db7cac7ac76d6bd0a528ac8c310224f6b02d57d85d9fd7cbcdd78af7a619e3570ccc0fbe920ea9057d8d295d713ac51393433dbaa9ea4209a90d60fbea0b4810147d10810f1cc08c044e3e66e07e27997510c8660ce256bef52103bde2374cd5d4494c36595393e69babf7fe3f1f1259d9ba2ebdbddfed9670f4974cabb3920fddac132469816e22fcc8037e10f3be14066fd96eb6ca854e574d68661d66246ce373ee519284684ef24b112afb74aae83f13a3b786ce3b32b93d4c39fe78e43962fd570300c5e4643fe37f63a0a7a6f4153a9db4b2e19857046213f5c51d19d5ca50fca0fa3d296cf5ece0504f5a72253fada78ad8a3edb2883859791f75bdfb3279b133ee80998d21ccc13d78cb3508e7fcb20c4133491526ba78c9e259d84c21629f09b6135c50041e1265748a9e137584db2c93053c715107e424a09a192c8395d7a26898316f3570a1f50512384ceebda667e47e7d90a8eac3ec5d66114389405fec5ec6545bc993c66a3d0e097b3b3e3b6e3c1b798e511743aaa60e6efb629d81cb37467df8c371eeeb5a63009452926dd9186061bf87f1a4dc02a6ad715120e1788d50c549b2e17e07dbe25acb95304916bbcf7caefe06710f0aaa46c468482de4cfb09bcd48a0121d03415f6f3f5e24416f0447c7cd1eec0f1cc66fd5ed8e63736b5af1512a479feb026c24391666aa51b52ec4396472b2394c1b979f550a1a4b979bb5ff94ed95ebfd7e0fde233fc84cc265a41dd6df2a0e0ab66fdd372d591b518a67960ae4132d233280d00ab5492b0c8b32103d8cf97b2eef9b176c97a527644978f2082a185dc8df3f1a78eaed27d9d71ff724b40fbcc08bbb0abed335ce8022a3d9795a995429c248b7bb68a6bd51a8fc353edf2be0c6d2adbc7470f5e9c469d9a5bc8d033261f6cb56ef2c8079186f2138d9a214fa3f7bf7e5c99e07c7130a60b43b918b58f28e3b629d221dc4861e6107df069bba32b6e1639b8d086686f78791eba8b35603a6d9d4ec280ae969225fe730ba7cf9a863ec2153c462624fa677027cb701598b452f898d0b04ce73931ad81c90ff5e2f6979b807e2d2576948938361fb1d1b918d90799ade5461320626e759fe3548a2e95680678051171077bfc90adf792f2f1ba7d83a051f283e8056ce7883a108bbbebd2363cda38631c980cecb1744dbf34c8d1400494eb0bf7b660afaee91730b1b64a784ae50e7208e90c06947967b3a4fe2b598abaa222e8598b6878e324c63d0807ddacdf33b604fc0da748ed8f912b1ddb1146f52a601b40b62592024c8dcd5fb7c2c31b0f4800b911a44915fa8ae8e2cdb9355f861d5b19bc573691c5471af7f837e6af30a8a203c0e3bd1990c3c8adbf547e9a51ad042f091d967e30e1340089279b8186cfb3f5577fc630ffb47f6e7510125539cae84336bce428321a989fe0e67e5c1907c0cb4b261dac42cdcb85778a391c3a3eb75579f6d0a23dd26d004ce7f208fb27fab7ed4257c229717894254b0bcd93482a32b0b1b20db39b85c32fa952c1f1cd2dd82ac91d7e05f8daec81c2c1195a081b0a90ee69f64f5122de3e024199aa55fa96f04830c1";
    fn hex(b: &[u8]) -> String { b.iter().map(|x| format!("{:02x}", x)).collect() }
    #[test]
    fn kat_empty_matches_python() { assert_eq!(hex(&hash30208(b"", b"kat")), KAT_EMPTY); }
    #[test]
    fn kat_abc_matches_python() { assert_eq!(hex(&hash30208(b"abc", b"kat")), KAT_ABC); }
}

#[cfg(test)]
mod prefix_tests {
    use super::{hash30208, hash30208_prefix, OUT_BYTES};

    const MSG: &[u8] = b"harmos-w30208-prefix-kat";
    const DOM: &[u8] = b"prefix-kat";

    #[test]
    fn prefix_matches_full_hash() {
        let full = hash30208(MSG, DOM);
        assert_eq!(full.len(), OUT_BYTES);
        for n in [8usize, 64usize, 256usize] {
            let got = hash30208_prefix(MSG, DOM, n);
            assert_eq!(got.len(), n);
            assert_eq!(got, full[..n].to_vec(), "prefix {} diverges from the full digest", n);
        }
    }

    #[test]
    fn prefix_full_width_matches_hash30208() {
        assert_eq!(hash30208_prefix(MSG, DOM, OUT_BYTES), hash30208(MSG, DOM));
    }

    #[test]
    fn prefix_zero_and_oversize_are_clamped() {
        assert!(hash30208_prefix(MSG, DOM, 0).is_empty());
        assert_eq!(
            hash30208_prefix(MSG, DOM, OUT_BYTES + 1024),
            hash30208(MSG, DOM)
        );
    }

    #[test]
    fn prefix_is_domain_separated() {
        let a = hash30208_prefix(MSG, b"domain-a", 8);
        let b = hash30208_prefix(MSG, b"domain-b", 8);
        assert_ne!(a, b, "domain tag must change the prefix");
    }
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
