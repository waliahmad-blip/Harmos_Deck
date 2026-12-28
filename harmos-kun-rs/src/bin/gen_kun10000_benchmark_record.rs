//! KUN-10000 benchmark record: prove, verify, compact verify and sizes, measured in one process.
fn main() {
    use harmos_kun_rs::{ext_field768 as E, fri10000, fri10000_compact, profile_kun10000 as P};
    use std::time::Instant;

    let vals: Vec<E::Elem> = (0..P::N0)
        .map(|i| {
            let mut e = [0u64; E::DEG];
            e[0] = (i + 1) as u64;
            for j in 1..E::DEG {
                e[j] = (i % 7) as u64;
            }
            e
        })
        .collect();

    let t0 = Instant::now();
    let pr = fri10000::prove(vals);
    let prove_s = t0.elapsed().as_secs_f64();

    let t1 = Instant::now();
    let ok = fri10000::verify(&pr);
    let verify_s = t1.elapsed().as_secs_f64();

    let cp = fri10000_compact::compact(&pr);
    let t2 = Instant::now();
    let okc = fri10000_compact::verify_compact(&cp);
    let verify_compact_s = t2.elapsed().as_secs_f64();

    let (vb, ob) = cp.size_bytes();
    let raw_path: usize = pr
        .queries
        .iter()
        .map(|(_, ch)| ch.iter().map(|s| s.path.iter().map(|x| x.len()).sum::<usize>()).sum::<usize>())
        .sum();

    let rec = serde_json::json!({
        "profile_id": P::PROFILE_ID,
        "q_proof": P::Q_PROOF,
        "n0": P::N0,
        "threads": fri10000::verify_threads(),
        "prove_s": prove_s,
        "verify_s": verify_s,
        "verify_compact_s": verify_compact_s,
        "verify_ok": ok,
        "verify_compact_ok": okc,
        "compact_values_bytes": vb,
        "compact_opened_bytes": ob,
        "raw_paths_bytes": raw_path,
        "measured": true,
        "scope": "measured on this host in one process; arithmetic, not a security claim",
    });
    let path = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../harmos-backend/dev/kun/kun10000_benchmark_record.json");
    std::fs::write(&path, serde_json::to_string_pretty(&rec).expect("pretty") + "\n")
        .expect("write benchmark record");
    println!(
        "KUN10000_BENCH_WRITTEN prove_s={:.1} verify_s={:.1} verify_compact_s={:.1} ok={} okc={} values={} opened={} raw={}",
        prove_s, verify_s, verify_compact_s, ok, okc, vb, ob, raw_path
    );
    assert!(ok && okc, "benchmark proofs must verify");
}
