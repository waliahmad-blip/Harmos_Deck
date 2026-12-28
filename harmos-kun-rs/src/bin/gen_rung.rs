//! Rung emitter: Q in, rung descriptor out.
//!
//! Every field comes from crate::profile_scale::profile_for through
//! crate::rung::rung_for. Nothing is typed here. The emitter refuses to
//! overwrite a manifest row whose numeric fields disagree with the freshly
//! computed descriptor, so a silent parameter drift cannot pass through.
//!
//! Usage:
//!   gen_rung --q 20000 --cap 8192
//!   gen_rung --all --write
//!   gen_rung --q 20000 --cap 8192 --write
use std::fs;
use std::path::PathBuf;
use std::process::ExitCode;

use harmos_kun_rs::rung::rung_for;

const DEFAULT_MANIFEST: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/../harmos-backend/dev/kun/rung_manifest.json");
const DEFAULT_CAP: u64 = 8192;
const SCHEMA: &str = "harmos.rung_manifest.v1";

/// The Q values the factory registers. A rung absent from this list is not
/// registered and the conformance gate never sees it.
const REGISTERED_Q: &[u64] = &[2000, 10000, 20000, 50000, 100000];

/// Module names are derived from the capacity, never typed per rung:
/// capacity 6144 gives wide_digest6144 and merkle6144.
fn module_names(capacity: usize) -> (String, String) {
    (format!("wide_digest{}", capacity), format!("merkle{}", capacity))
}
fn descriptor(q_target: u64, build_cap: u64, global_cap: u64) -> Result<serde_json::Value, String> {
    let r = rung_for(q_target, build_cap)?;
    let (digest, merkle) = module_names(r.capacity);
    Ok(serde_json::json!({
        "q_target": r.q_target,
        "q": r.q,
        "n0": r.n0,
        "degree": r.degree,
        "lanes": r.lanes,
        "capacity": r.capacity,
        "squeezes": r.squeezes,
        "out_bits": r.out_bits,
        "strides": r.strides,
        "required_query_cap": r.required_query_cap,
        "quantum": r.quantum,
        "status": r.status,
        "global_query_cap": global_cap,
        "buildable_under_global_cap": r.required_query_cap <= global_cap,
        "modules": {"digest": digest, "merkle": merkle},
    }))
}

const COMPARED: &[&str] = &[
    "q", "n0", "degree", "lanes", "capacity", "squeezes", "out_bits",
    "required_query_cap", "quantum", "strides",
];
fn merge(
    existing: Option<serde_json::Value>,
    fresh: Vec<serde_json::Value>,
) -> Result<serde_json::Value, String> {
    let mut rows: Vec<serde_json::Value> = existing
        .as_ref()
        .and_then(|v| v.get("rungs"))
        .and_then(|v| v.as_array())
        .cloned()
        .unwrap_or_default();
    for f in fresh {
        let qt = f
            .get("q_target")
            .and_then(|v| v.as_u64())
            .ok_or("fresh row has no q_target")?;
        let pos = rows
            .iter()
            .position(|r| r.get("q_target").and_then(|v| v.as_u64()) == Some(qt));
        match pos {
            Some(p) => {
                for key in COMPARED {
                    if rows[p].get(*key) != f.get(*key) {
                        return Err(format!(
                            "Q={} field {} disagrees: manifest {} vs computed {}",
                            qt,
                            key,
                            rows[p].get(*key).map(|v| v.to_string()).unwrap_or_else(|| "absent".to_string()),
                            f.get(*key).map(|v| v.to_string()).unwrap_or_else(|| "absent".to_string())
                        ));
                    }
                }
                rows[p] = f;
            }
            None => rows.push(f),
        }
    }
    rows.sort_by_key(|r| r.get("q_target").and_then(|v| v.as_u64()).unwrap_or(0));
    Ok(serde_json::json!({
        "schema": SCHEMA,
        "generated_by": "harmos-kun-rs/src/bin/gen_rung.rs",
        "rungs": rows,
    }))
}
fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let mut q: Option<u64> = None;
    let mut cap: u64 = DEFAULT_CAP;
    let mut all = false;
    let mut write = false;
    let mut manifest = PathBuf::from(DEFAULT_MANIFEST);
    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--q" => {
                i += 1;
                match args.get(i).and_then(|s| s.parse::<u64>().ok()) {
                    Some(v) => q = Some(v),
                    None => { eprintln!("gen_rung: --q needs a u64"); return ExitCode::from(2); }
                }
            }
            "--cap" => {
                i += 1;
                match args.get(i).and_then(|s| s.parse::<u64>().ok()) {
                    Some(v) => cap = v,
                    None => { eprintln!("gen_rung: --cap needs a u64"); return ExitCode::from(2); }
                }
            }
            "--manifest" => {
                i += 1;
                match args.get(i) {
                    Some(s) => manifest = PathBuf::from(s),
                    None => { eprintln!("gen_rung: --manifest needs a path"); return ExitCode::from(2); }
                }
            }
            "--all" => all = true,
            "--write" => write = true,
            other => { eprintln!("gen_rung: unknown argument {}", other); return ExitCode::from(2); }
        }
        i += 1;
    }
    let targets: Vec<u64> = if all {
        REGISTERED_Q.to_vec()
    } else {
        match q {
            Some(v) => vec![v],
            None => { eprintln!("gen_rung: pass --q <Q> or --all"); return ExitCode::from(2); }
        }
    };

    let mut fresh = Vec::new();
    for t in targets {
        let build_cap = if all { u64::MAX } else { cap };
        match descriptor(t, build_cap, cap) {
            Ok(v) => {
                println!("{}", serde_json::to_string_pretty(&v).unwrap_or_default());
                fresh.push(v);
            }
            Err(e) => {
                eprintln!("gen_rung: Q={} refused: {}", t, e);
                return ExitCode::from(3);
            }
        }
    }

    if !write {
        return ExitCode::SUCCESS;
    }

    let existing = fs::read_to_string(&manifest)
        .ok()
        .and_then(|s| serde_json::from_str(&s).ok());
    match merge(existing, fresh) {
        Ok(doc) => {
            let text = serde_json::to_string_pretty(&doc).unwrap_or_default();
            if let Err(e) = fs::write(&manifest, text + "\n") {
                eprintln!("gen_rung: cannot write {}: {}", manifest.display(), e);
                return ExitCode::from(4);
            }
            println!("WROTE {}", manifest.display());
            ExitCode::SUCCESS
        }
        Err(e) => {
            eprintln!("gen_rung: manifest disagreement: {}", e);
            ExitCode::from(5)
        }
    }
}
