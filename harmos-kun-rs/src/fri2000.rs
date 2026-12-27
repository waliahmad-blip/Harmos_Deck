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
        const PY_INDICES: [usize; 501] = [363, 76, 464, 119, 54, 439, 457, 163, 147, 389, 409, 509, 231, 40, 77, 149, 337, 132, 88, 267, 333, 208, 70, 162, 112, 220, 280, 113, 9, 89, 352, 24, 79, 453, 233, 458, 349, 334, 182, 252, 47, 483, 431, 410, 183, 172, 281, 229, 316, 55, 181, 261, 365, 387, 291, 425, 161, 498, 238, 42, 197, 388, 215, 426, 97, 49, 397, 496, 303, 156, 255, 35, 138, 104, 29, 37, 205, 279, 44, 72, 404, 504, 379, 109, 417, 290, 144, 95, 73, 313, 164, 493, 230, 490, 348, 224, 265, 31, 380, 285, 283, 23, 298, 242, 415, 412, 351, 326, 455, 381, 297, 282, 378, 276, 278, 65, 471, 107, 428, 452, 159, 393, 222, 479, 336, 80, 322, 166, 408, 314, 185, 19, 227, 59, 240, 151, 355, 391, 160, 243, 69, 171, 474, 170, 294, 63, 191, 248, 268, 405, 260, 320, 318, 416, 134, 246, 492, 254, 406, 146, 124, 158, 117, 341, 81, 219, 401, 386, 451, 296, 275, 411, 480, 186, 33, 486, 249, 422, 99, 476, 30, 140, 78, 295, 120, 32, 437, 460, 465, 432, 292, 136, 56, 304, 13, 133, 484, 126, 424, 60, 277, 83, 399, 495, 353, 251, 419, 499, 247, 443, 308, 446, 226, 394, 319, 430, 500, 289, 51, 106, 459, 287, 194, 435, 477, 259, 359, 187, 286, 390, 241, 244, 36, 74, 468, 403, 384, 153, 250, 305, 263, 325, 361, 375, 3, 324, 103, 338, 236, 155, 7, 84, 395, 370, 66, 346, 482, 339, 131, 284, 323, 253, 511, 441, 41, 489, 211, 438, 309, 114, 301, 328, 306, 18, 199, 152, 190, 108, 214, 485, 442, 347, 93, 1, 472, 360, 335, 175, 418, 141, 26, 193, 202, 407, 272, 273, 25, 507, 34, 376, 176, 180, 302, 53, 300, 168, 139, 45, 264, 67, 330, 129, 46, 57, 478, 475, 239, 96, 17, 8, 178, 368, 510, 145, 310, 434, 258, 90, 331, 462, 402, 447, 189, 61, 433, 122, 463, 6, 98, 38, 0, 354, 421, 127, 143, 165, 100, 400, 413, 312, 445, 369, 11, 101, 105, 444, 148, 420, 501, 169, 293, 92, 357, 179, 87, 329, 488, 266, 28, 223, 436, 274, 467, 195, 321, 270, 235, 86, 234, 123, 385, 232, 154, 43, 116, 192, 52, 213, 39, 22, 470, 85, 494, 367, 382, 505, 473, 2, 212, 68, 237, 362, 491, 383, 48, 374, 4, 317, 82, 414, 350, 450, 327, 206, 135, 245, 27, 448, 209, 503, 269, 64, 203, 307, 372, 167, 481, 257, 427, 345, 91, 508, 102, 225, 217, 94, 150, 218, 461, 271, 311, 15, 128, 21, 184, 201, 5, 121, 449, 506, 356, 174, 364, 487, 216, 10, 344, 497, 221, 288, 454, 373, 342, 157, 299, 20, 392, 228, 196, 398, 371, 118, 456, 130, 502, 204, 14, 58, 440, 198, 315, 177, 142, 62, 262, 358, 207, 173, 200, 111, 340, 12, 469, 466, 137, 188, 343, 377, 16, 396, 50];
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
