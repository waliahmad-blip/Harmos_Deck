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

    const KAT_RHO: [u64; 34] = [1003961372, 1934279304, 1567765688, 2433725271, 1647011674, 530212661, 776732593, 623687597, 2102175794, 1510375473, 2113168463, 1879334006, 1206275488, 1413372799, 2244527865, 2552194239, 1169890131, 104255836, 3156440124, 1020322755, 397210473, 2313128592, 1196850092, 1680797455, 757769826, 1867217428, 471821261, 553115547, 2154385604, 1269643461, 693013242, 2242112598, 2975564829, 1565175183];

    const KAT_ALPHA: [u64; 34] = [2961968461, 3015401380, 1856672341, 1696282673, 852539899, 2945619660, 3078334822, 1249234965, 410358005, 1701761802, 3122187507, 325157296, 2642458605, 684206466, 505804409, 423246872, 697803661, 1623223498, 3100094264, 3176485159, 1759136242, 1024898047, 1677170392, 2880214628, 2460079945, 886537581, 2373894875, 2183663099, 46605734, 1895460087, 2251272306, 2003772774, 1635524600, 2348429462];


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
