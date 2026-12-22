//! Width-34 exact-uniform challenge draw on HARMOS-W1536.
//! Mirror of harmos-backend/src/harmos/lib/kun/challenge_sites.py (_ext34_draw).

use crate::wide_digest1536::hash1536;

pub const FP: u64 = 3221225473;
pub const TAG_RHO_EXT34: &[u8] = b"kun/batch/rho/v4";
pub const TAG_ALPHA_EXT34: &[u8] = b"kun/batch/alpha/v4";

fn pow2_512_mod_fp() -> u64 {
    let mut acc: u128 = 1;
    for _ in 0..512 {
        acc = (acc * 2) % (FP as u128);
    }
    acc as u64
}

fn horner_mod_fp(limbs: &[u32; 16]) -> u64 {
    let mut acc: u128 = 0;
    for l in limbs.iter() {
        acc = (acc * (1u128 << 32) + (*l as u128)) % (FP as u128);
    }
    acc as u64
}

fn accept_and_reduce(chunk: &[u8; 64]) -> Option<u64> {
    let mut v = [0u32; 16];
    for i in 0..16 {
        v[i] = u32::from_be_bytes([chunk[4 * i], chunk[4 * i + 1],
                                   chunk[4 * i + 2], chunk[4 * i + 3]]);
    }
    let mut w = [0u32; 16];
    let mut carry: u64 = 1;
    for i in (0..16).rev() {
        let s = ((!v[i]) as u64) + carry;
        w[i] = (s & 0xFFFF_FFFF) as u32;
        carry = s >> 32;
    }
    let r = pow2_512_mod_fp();
    let top_zero = w[0..15].iter().all(|x| *x == 0);
    if top_zero && (w[15] as u64) <= r {
        return None;
    }
    Some(horner_mod_fp(&v))
}

pub fn ext34_draw(tag: &[u8], parts: &[&[u8]]) -> [u64; 34] {
    let mut coeffs: Vec<u64> = Vec::with_capacity(34);
    let mut blk: u32 = 0;
    while coeffs.len() < 34 {
        let mut data: Vec<u8> = Vec::new();
        for p in parts {
            data.extend_from_slice(p);
        }
        data.extend_from_slice(&blk.to_be_bytes());
        let out = hash1536(&data, tag);
        for j in 0..3 {
            let mut chunk = [0u8; 64];
            chunk.copy_from_slice(&out[64 * j..64 * j + 64]);
            if let Some(val) = accept_and_reduce(&chunk) {
                coeffs.push(val);
                if coeffs.len() == 34 {
                    break;
                }
            }
        }
        blk += 1;
    }
    let mut o = [0u64; 34];
    for i in 0..34 {
        o[i] = coeffs[i];
    }
    o
}

pub fn rho_base_ext34(root0: &[u8]) -> [u64; 34] {
    ext34_draw(TAG_RHO_EXT34, &[root0])
}

pub fn rho_q_ext34(root0: &[u8], idx0: u32) -> [u64; 34] {
    ext34_draw(TAG_RHO_EXT34, &[root0, &idx0.to_be_bytes()])
}

pub fn alpha_ext34(chain_root: &[u8], k: u32) -> [u64; 34] {
    ext34_draw(TAG_ALPHA_EXT34, &[chain_root, &k.to_be_bytes()])
}

#[cfg(test)]
mod tests {
    use super::*;

    const KAT_RHO: [u64; 34] = [750727447, 2417753653, 1518147101, 559962924, 1650506346, 2783789522, 923063524, 225751516, 2286721494, 589718405, 899984733, 149341238, 2151168135, 2462874277, 234868739, 591784466, 2352637820, 147418883, 1766848820, 2484695037, 3205295537, 1387634545, 2755965438, 780085570, 1833995587, 2086329068, 67165187, 1139565701, 977716008, 2952934530, 1501958758, 2810821093, 2099819355, 646440601];

    const KAT_ALPHA: [u64; 34] = [2594814176, 1242173760, 2338612944, 1946513985, 905594631, 2117671356, 1244772008, 2855838491, 1661558321, 2876358404, 2300031800, 2276629254, 2783534977, 501391725, 1008374610, 3063313102, 78866990, 614930339, 676737351, 306998973, 1805371099, 3099762376, 2142125347, 1409886006, 2090366298, 2079275531, 2075701569, 762569635, 1501639633, 2143783219, 802977152, 1937091454, 508348510, 1646454711];


    fn r0() -> Vec<u8> {
        (0u8..64).collect()
    }

    #[test]
    fn kat_rho_base_matches_python() {
        assert_eq!(rho_base_ext34(&r0()), KAT_RHO);
    }

    #[test]
    fn kat_alpha_matches_python() {
        assert_eq!(alpha_ext34(&r0(), 3), KAT_ALPHA);
    }

    #[test]
    fn domain_and_index_separation() {
        assert_ne!(rho_base_ext34(&r0()), alpha_ext34(&r0(), 3));
        assert_ne!(rho_q_ext34(&r0(), 7), rho_q_ext34(&r0(), 8));
    }
}
