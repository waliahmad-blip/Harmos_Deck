//! KUN-2000 FRI in Rust: prove and verify over F(FP^128) with HARMOS-W6144.
//! n0 = 512 evaluations, fold factor 2, 9 rounds, q = 501 distinct queries.
use crate::challenge_sites128 as CS;
use crate::ext_field128 as E;
use crate::fold128 as F;
use crate::merkle6144 as M;
use crate::profile_kun2000 as P;
use crate::wide_digest6144 as W;

pub const N0: usize = P::N0;
pub const Q: usize = P::Q_PROOF;
const DEEP: &[u8] = b"kun/fri/deep/v5-2000";

pub fn enc(e: &E::Elem) -> Vec<u8> {
    let mut v = Vec::with_capacity(E::DEG * 4);
    for c in e.iter() {
        v.extend_from_slice(&(*c as u32).to_be_bytes());
    }
    v
}

pub fn leaf(e: &E::Elem) -> Vec<u8> {
    M::leaf_of_bytes(&enc(e))
}

fn alpha_of(roots: &[Vec<u8>], k: u32) -> E::Elem {
    CS::alpha_elem(&roots[roots.len() - 1], k)
}

pub fn indices(roots: &[Vec<u8>], n0: usize, q: usize) -> Vec<usize> {
    let mut seed_in = Vec::new();
    for r in roots {
        seed_in.extend_from_slice(r);
    }
    let seed = W::hash6144(&seed_in, DEEP);
    let mut out: Vec<usize> = Vec::with_capacity(q);
    let mut ctr: u32 = 0;
    while out.len() < q {
        let mut m = seed.clone();
        m.extend_from_slice(&ctr.to_be_bytes());
        let h = W::hash6144(&m, DEEP);
        let mut v: u64 = 0;
        for b in h.iter().take(8) {
            v = (v << 8) | *b as u64;
        }
        let idx = (v % n0 as u64) as usize;
        if !out.contains(&idx) {
            out.push(idx);
        }
        ctr += 1;
    }
    out
}

#[derive(Clone)]
pub struct ChainStep {
    pub idx: usize,
    pub v0: E::Elem,
    pub v1: E::Elem,
    pub path: Vec<Vec<u8>>,
}

pub struct Proof {
    pub roots: Vec<Vec<u8>>,
    pub final_val: E::Elem,
    pub queries: Vec<(usize, Vec<ChainStep>)>,
}

pub fn prove(vals: Vec<E::Elem>) -> Proof {
    assert_eq!(vals.len(), N0);
    let mut cur = vals;
    let mut roots: Vec<Vec<u8>> = Vec::new();
    let mut levels: Vec<Vec<E::Elem>> = Vec::new();
    let mut trees: Vec<M::Tree> = Vec::new();
    loop {
        let leaves: Vec<Vec<u8>> = cur.iter().map(leaf).collect();
        let tree = M::Tree::build(leaves);
        roots.push(tree.root());
        levels.push(cur.clone());
        trees.push(tree);
        if cur.len() == 1 {
            break;
        }
        let a = alpha_of(&roots, roots.len() as u32);
        cur = F::fold(&cur, &a, 2);
    }
    let idxs = indices(&roots, N0, Q);
    let mut queries = Vec::with_capacity(Q);
    for i in idxs {
        let mut chain = Vec::new();
        let mut j = i;
        for l in 0..(levels.len() - 1) {
            let j0 = j & !1usize;
            let pair = (levels[l][j0], levels[l][j0 + 1]);
            let path = trees[l].path(j0);
            chain.push(ChainStep { idx: j, v0: pair.0, v1: pair.1, path });
            j /= 2;
        }
        queries.push((i, chain));
    }
    Proof { roots, final_val: levels.last().unwrap()[0], queries }
}

pub fn verify(proof: &Proof) -> bool {
    if proof.queries.len() != Q {
        return false;
    }
    let mut seen: Vec<usize> = proof.queries.iter().map(|(i, _)| *i).collect();
    seen.sort_unstable();
    seen.dedup();
    if seen.len() != Q {
        return false;
    }
    let want = indices(&proof.roots, N0, Q);
    let got: Vec<usize> = proof.queries.iter().map(|(i, _)| *i).collect();
    if got != want {
        return false;
    }
    let nlev = proof.roots.len();
    for (i, chain) in proof.queries.iter() {
        if chain.len() != nlev - 1 {
            return false;
        }
        let mut j = *i;
        let mut expected: Option<E::Elem> = None;
        for l in 0..(nlev - 1) {
            let st = &chain[l];
            if st.idx != j {
                return false;
            }
            let count = N0 >> l;
            let j0 = j & !1usize;
            if let Some(e) = expected {
                let want = if j % 2 == 0 { st.v0 } else { st.v1 };
                if e != want {
                    return false;
                }
            }
            if !M::verify_path(&proof.roots[l], &leaf(&st.v0), j0, &st.path, count) {
                return false;
            }
            if leaf(&st.v1) != st.path[0] {
                return false;
            }
            let a = alpha_of(&proof.roots[..l + 1], (l + 1) as u32);
            let folded = F::fold(&[st.v0, st.v1], &a, 2);
            expected = Some(folded[0]);
            j /= 2;
        }
        if expected != Some(proof.final_val) {
            return false;
        }
    }
    true
}

#[cfg(test)]
mod tests {
    use super::*;

    fn vals() -> Vec<E::Elem> {
        (0..N0)
            .map(|i| {
                let mut e = [0u64; E::DEG];
                e[0] = (i + 1) as u64;
                for j in 1..E::DEG {
                    e[j] = (i % 7) as u64;
                }
                e
            })
            .collect()
    }

    #[test]
    fn roundtrip_verifies() {
        let pr = prove(vals());
        assert!(verify(&pr));
    }

    #[test]
    fn tampered_final_is_rejected() {
        let mut pr = prove(vals());
        let mut bad = [0u64; E::DEG];
        bad[0] = 1;
        pr.final_val = bad;
        assert!(!verify(&pr));
    }

    #[test]
    fn truncated_chain_is_rejected() {
        let mut pr = prove(vals());
        if let Some((_, chain)) = pr.queries.first_mut() {
            chain.pop();
        }
        assert!(!verify(&pr));
    }
}

#[cfg(test)]
mod bench {
    use super::*;
    #[test]
    fn bench_q501() {
        let vals: Vec<E::Elem> = (0..N0)
            .map(|i| {
                let mut e = [0u64; E::DEG];
                e[0] = (i + 1) as u64;
                for j in 1..E::DEG { e[j] = (i % 7) as u64; }
                e
            })
            .collect();
        let t0 = std::time::Instant::now();
        let pr = prove(vals);
        let tp = t0.elapsed();
        let t1 = std::time::Instant::now();
        let ok = verify(&pr);
        let tv = t1.elapsed();
        let mut elem_bytes: usize = 0;
        let mut path_bytes: usize = 0;
        for (_, chain) in &pr.queries {
            for st in chain {
                elem_bytes += 2 * E::DEG * 4;
                path_bytes += st.path.iter().map(|p| p.len()).sum::<usize>();
            }
        }
        println!("RUST bench q={} prove={:?} verify={:?} ok={}", Q, tp, tv, ok);
        println!("RUST proof elements={:.2} MB paths={:.2} MB total={:.2} MB",
                 elem_bytes as f64 / 1e6, path_bytes as f64 / 1e6,
                 (elem_bytes + path_bytes) as f64 / 1e6);
    }
}

#[cfg(test)]
mod h2a_order {
    use super::*;

    fn vals() -> Vec<E::Elem> {
        (0..N0)
            .map(|i| {
                let mut e = [0u64; E::DEG];
                e[0] = (i + 1) as u64;
                for j in 1..E::DEG { e[j] = (i % 7) as u64; }
                e
            })
            .collect()
    }

    #[test]
    fn indices_match_python_reference_kat() {
        const PY_INDICES: [usize; 501] = [495, 484, 250, 214, 18, 155, 500, 279, 265, 125, 88, 381, 68, 332, 46, 489, 401, 444, 493, 473, 284, 407, 159, 181, 234, 347, 61, 305, 351, 228, 81, 28, 257, 239, 382, 283, 264, 110, 53, 274, 208, 485, 421, 499, 304, 4, 482, 233, 276, 191, 173, 415, 425, 386, 225, 21, 491, 343, 94, 198, 72, 346, 171, 426, 144, 433, 92, 175, 188, 143, 0, 377, 3, 31, 468, 481, 372, 326, 266, 166, 99, 490, 434, 200, 316, 226, 362, 33, 195, 40, 52, 97, 446, 112, 161, 409, 146, 24, 451, 417, 176, 398, 443, 192, 12, 23, 102, 252, 317, 469, 295, 294, 162, 242, 253, 459, 496, 467, 348, 215, 202, 255, 296, 301, 368, 204, 118, 403, 29, 487, 427, 408, 359, 323, 133, 361, 79, 350, 36, 42, 478, 104, 267, 45, 275, 185, 158, 209, 201, 177, 440, 263, 465, 126, 431, 117, 352, 329, 135, 402, 221, 262, 212, 298, 313, 232, 249, 354, 371, 184, 197, 457, 1, 41, 127, 178, 179, 420, 58, 203, 501, 470, 199, 114, 218, 392, 486, 341, 315, 483, 38, 121, 270, 141, 156, 307, 476, 400, 86, 480, 69, 251, 22, 303, 380, 93, 342, 367, 235, 245, 375, 2, 288, 87, 318, 376, 479, 13, 272, 508, 445, 105, 73, 10, 374, 269, 170, 47, 455, 84, 463, 74, 261, 120, 151, 286, 43, 247, 142, 220, 441, 422, 360, 453, 268, 207, 236, 287, 355, 248, 106, 187, 506, 27, 471, 456, 59, 435, 339, 63, 273, 424, 140, 314, 511, 90, 182, 243, 325, 237, 157, 291, 334, 25, 206, 131, 196, 103, 167, 180, 150, 466, 302, 364, 328, 44, 139, 80, 419, 404, 306, 67, 336, 321, 474, 497, 216, 160, 153, 331, 227, 186, 393, 429, 395, 391, 95, 136, 259, 462, 448, 357, 190, 505, 449, 387, 256, 231, 64, 312, 438, 509, 51, 17, 132, 458, 172, 89, 116, 461, 423, 147, 124, 108, 254, 5, 373, 55, 229, 194, 48, 96, 113, 30, 310, 32, 210, 134, 437, 14, 416, 115, 464, 37, 6, 324, 148, 83, 7, 271, 363, 241, 20, 138, 149, 460, 281, 492, 337, 258, 510, 418, 169, 349, 353, 34, 57, 477, 174, 344, 452, 507, 163, 213, 442, 370, 327, 230, 494, 472, 406, 358, 428, 320, 82, 49, 137, 394, 297, 219, 405, 128, 85, 366, 70, 488, 280, 98, 475, 62, 436, 365, 397, 168, 145, 378, 223, 205, 60, 35, 388, 293, 11, 75, 211, 222, 299, 379, 356, 432, 193, 285, 396, 389, 390, 152, 122, 39, 130, 454, 101, 335, 9, 246, 345, 109, 311, 119, 15, 450, 260, 338, 289, 369, 430, 498, 410, 224, 439, 100, 330, 66, 111, 412, 399, 385, 19, 123, 77, 282, 50, 56, 319, 189, 238, 333, 16, 217, 129, 414, 240, 26, 244, 413, 107, 383, 384, 76, 340, 504, 503, 309, 183, 300, 65, 71, 290, 91, 322, 411, 154];
        let roots: Vec<Vec<u8>> = (0..(usize::BITS - N0.leading_zeros()) as usize)
            .map(|i| vec![i as u8; W::OUT_BYTES])
            .collect();
        assert_eq!(indices(&roots, N0, Q), PY_INDICES.to_vec());
    }

    #[test]
    fn swapped_query_indices_are_rejected() {
        let mut pr = prove(vals());
        assert!(verify(&pr));
        pr.queries.swap(0, 1);
        assert!(!verify(&pr));
    }

    #[test]
    fn tampered_root_changes_indices_and_is_rejected() {
        let mut pr = prove(vals());
        pr.roots[0][0] ^= 1;
        assert!(!verify(&pr));
    }
}
