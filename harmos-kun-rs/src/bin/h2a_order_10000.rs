//! H2a per-site order record for KUN-10000, computed by EXECUTING both guards.
//! No `true` is trusted: order_enforced is the conjunction of four computed booleans.
fn main() {
    use harmos_kun_rs::{ext_field768 as E, fri10000, fri10000_compact, profile_kun10000 as P, wide_digest30208 as W};
    use std::collections::BTreeMap;

    let roots: Vec<Vec<u8>> = (0..13).map(|i| vec![i as u8; W::OUT_BYTES]).collect();
    let idx = fri10000::indices(&roots, P::N0, P::Q_PROOF);

    let queries: Vec<(usize, Vec<fri10000::ChainStep>)> =
        idx.iter().map(|i| (*i, Vec::new())).collect();
    let mut p = fri10000::Proof { roots: roots.clone(), final_val: [0u64; E::DEG], queries };
    let plain_derived = fri10000::canonical_indices_ok(&p);
    p.queries.swap(0, 1);
    let plain_swapped_rejected = !fri10000::canonical_indices_ok(&p);

    let mut cp = fri10000_compact::CompactProof {
        roots: roots.clone(),
        final_val: [0u64; E::DEG],
        queries: idx.clone(),
        opened: BTreeMap::new(),
        value_map: BTreeMap::new(),
    };
    let compact_derived = fri10000_compact::canonical_indices_ok(&cp);
    cp.queries.swap(0, 1);
    let compact_swapped_rejected = !fri10000_compact::canonical_indices_ok(&cp);

    let order_enforced = plain_derived && plain_swapped_rejected
        && compact_derived && compact_swapped_rejected;

    let body = serde_json::json!({
        "profile_id": P::PROFILE_ID,
        "branch": "B",
        "q_proof": P::Q_PROOF,
        "n0": P::N0,
        "enforced_at_verification": order_enforced,
        "plain_canonical_indices_ok": plain_derived,
        "plain_swapped_indices_rejected": plain_swapped_rejected,
        "compact_canonical_indices_ok": compact_derived,
        "compact_swapped_indices_rejected": compact_swapped_rejected,
        "enforcement_source": "harmos-kun-rs fri10000::canonical_indices_ok and fri10000_compact::canonical_indices_ok, executed",
        "claimable": false,
        "scope": "H2a per-site order lemma instantiated for KUN-10000; no delta, no FS security claim",
    });
    let payload = serde_json::to_string(&body).expect("json");
    let hash = W::hash30208(payload.as_bytes(), b"kun10000/h2a-order-record");
    let mut out = body.clone();
    out["record_hash"] = serde_json::Value::String(
        hash.iter().map(|b| format!("{:02x}", b)).collect(),
    );
    let path = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../harmos-backend/dev/kun/h2a_order_10000_record.json");
    std::fs::write(&path, serde_json::to_string_pretty(&out).expect("pretty") + "\n")
        .expect("write record");
    println!(
        "H2A_10000_RECORD_WRITTEN order_enforced={} plain_derived={} plain_rej={} compact_derived={} compact_rej={}",
        order_enforced, plain_derived, plain_swapped_rejected, compact_derived, compact_swapped_rejected
    );
    assert!(order_enforced, "H2a order must be enforced by both verifiers");
}
