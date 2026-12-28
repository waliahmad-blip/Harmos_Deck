//! KUN-10000 primitive timing: hash30208 on a full-width message, indices at q, one verify_path.
//! Used to size the verifier cost before deciding where the heavy tests belong.
fn main() {
    use harmos_kun_rs::{merkle30208 as M, fri10000, profile_kun10000 as P, wide_digest30208 as W};
    use std::time::Instant;

    let msg = vec![7u8; W::OUT_BYTES];
    let t0 = Instant::now();
    for _ in 0..200 {
        let _ = W::hash30208(&msg, b"bench");
    }
    let hash_us = t0.elapsed().as_secs_f64() * 1e6 / 200.0;

    let roots: Vec<Vec<u8>> = (0..13).map(|i| vec![i as u8; W::OUT_BYTES]).collect();
    let t1 = Instant::now();
    let idx = fri10000::indices(&roots, P::N0, P::Q_PROOF);
    let idx_ms = t1.elapsed().as_secs_f64() * 1e3;

    let leaves: Vec<Vec<u8>> = (0..P::N0).map(|i| vec![(i % 251) as u8; M::OUT]).collect();
    let t2 = Instant::now();
    let tree = M::Tree::build(leaves.clone());
    let build_s = t2.elapsed().as_secs_f64();
    let root = tree.root();
    let path = tree.path(0);
    let t3 = Instant::now();
    let ok = M::verify_path(&root, &leaves[0], 0, &path, P::N0);
    let path_us = t3.elapsed().as_secs_f64() * 1e6;

    let depth = path.len() as f64;
    let est = (P::Q_PROOF as f64) * depth * (path_us / 1e6);
    println!(
        "hash30208_3776B_us={:.1} build_tree_{}_leaves_s={:.1} indices_q{}_ms={:.1} verify_path_depth{}_us={:.1} ok={}",
        hash_us, P::N0, build_s, idx.len(), idx_ms, path.len(), path_us, ok
    );
    println!(
        "extrapolated_verify_core_s={:.1} (q * depth * one verify_path, excludes leaf hashing)",
        est
    );
}
