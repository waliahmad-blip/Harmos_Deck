//! KUN-10000 release benchmark: prove and verify at q=2501, n0=4096.
fn main() {
    use harmos_kun_rs::{ext_field768 as E, fri10000, profile_kun10000 as P};
    let vals: Vec<E::Elem> = (0..P::N0).map(|i| {
        let mut e = [0u64; E::DEG];
        e[0] = (i + 1) as u64;
        for j in 1..E::DEG { e[j] = (i % 7) as u64; }
        e
    }).collect();
    let t0 = std::time::Instant::now();
    let pr = fri10000::prove(vals);
    let tp = t0.elapsed();
    let t1 = std::time::Instant::now();
    let ok = fri10000::verify(&pr);
    let tv = t1.elapsed();
    println!("q={} n0={} ok={} prove={:?} verify={:?} queries={}",
             P::Q_PROOF, P::N0, ok, tp, tv, pr.queries.len());
    assert!(ok);
}
