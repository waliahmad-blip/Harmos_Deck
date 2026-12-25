//! Width-34 exact-uniform challenge draw on HARMOS-W1536.
//! Mirror of harmos-backend/src/harmos/lib/kun/challenge_sites.py (_ext34_draw).

use crate::kun_digest::hash_digest;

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
        let out = hash_digest(&data, tag);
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

    const KAT_RHO: [u64; 34] = [2070689958, 254714995, 816405980, 407486133, 1922281270, 3159244235, 1583951088, 2984679945, 2989314564, 2952689981, 1884670893, 2170944011, 2075570403, 2048735582, 2103391921, 197754637, 3205219507, 479072082, 2297578443, 122346669, 2734995313, 194990956, 1238732647, 889336781, 3143838135, 2276103094, 1270396097, 1279562902, 1575589881, 1874000973, 2359691742, 2947877487, 833408102, 2812079460];

    const KAT_ALPHA: [u64; 34] = [3093331906, 1017657987, 3032009031, 586881180, 2532335303, 2646026372, 1074352843, 1201648775, 89131333, 2184314042, 1235422302, 630426216, 1694206171, 694848898, 1475181474, 563966514, 3154823727, 25645183, 2160578824, 1807625359, 1331679551, 772725375, 700600554, 834853996, 605127623, 456510649, 1618465568, 1149991418, 1310314388, 21487041, 2058590097, 2699614189, 1477050261, 2645626485];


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
