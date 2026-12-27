//! kun fri - KUN differential CLI (Rust side of the parity gate).
use harmos_kun_rs::fri::{prove, prove_configured, verify, verify_configured, FriProof, FP, RawFriConfig};
use serde_json::{json, Value};

fn parse_evals(args: &[String]) -> Result<Vec<u64>, String> {
    args.iter()
        .map(|s| s.parse::<u64>().map_err(|e| format!("bad eval '{s}': {e}")))
        .collect()
}

fn hex_digest(v: &[u8; harmos_kun_rs::kun_digest::DIGEST_BYTES]) -> String {
    v.iter().map(|b| format!("{b:02x}")).collect()
}

fn proof_json_with_accept(proof: &FriProof, accept: bool) -> Value {
    let roots = proof.roots.iter().map(hex_digest).collect::<Vec<_>>();
    let queries: Vec<Vec<Value>> = proof
        .queries
        .iter()
        .map(|query| {
            query
                .iter()
                .map(|r| {
                    json!({
                        "idx": r.idx,
                        "idx2": r.idx2,
                        "v1": r.v1,
                        "v2": r.v2,
                        "path1": r.path1.iter().map(hex_digest).collect::<Vec<_>>(),
                        "path2": r.path2.iter().map(hex_digest).collect::<Vec<_>>()
                    })
                })
                .collect()
        })
        .collect();

    json!({
        "n0": proof.n0,
        "roots": roots,
        "final_values": proof.final_values,
        "queries": queries,
        "accept": accept
    })
}

fn proof_json(proof: &FriProof) -> Value {
    proof_json_with_accept(proof, verify(proof).unwrap_or(false))
}

fn apply_mutation(proof: &mut FriProof, mutation: &str) -> Result<(), String> {
    match mutation {
        "root-byte" => proof.roots[0][0] ^= 1,
        "final-value" => proof.final_values[0] = (proof.final_values[0] + 1) % FP,
        "final-noncanonical" => proof.final_values[0] = FP,
        "query-index" => {
            let n0 = proof.n0;
            let qr = &mut proof.queries[0][0];
            qr.idx = (qr.idx + 1) % n0;
        }
        "query-pair" => {
            let ni = proof.n0;
            let qr = &mut proof.queries[0][0];
            qr.idx2 = (qr.idx2 + 1) % ni;
        }
        "query-v1" => {
            let qr = &mut proof.queries[0][0];
            qr.v1 = (qr.v1 + 1) % FP;
        }
        "query-v2" => {
            let qr = &mut proof.queries[0][0];
            qr.v2 = (qr.v2 + 1) % FP;
        }
        "query-v1-noncanonical" => proof.queries[0][0].v1 = FP,
        "path1-byte" => proof.queries[0][0].path1[0][0] ^= 1,
        "path2-byte" => proof.queries[0][0].path2[0][0] ^= 1,
        "path1-truncate" => {
            proof.queries[0][0].path1.pop();
        }
        "path2-truncate" => {
            proof.queries[0][0].path2.pop();
        }
        "path1-extend" => proof.queries[0][0].path1.push([0u8; harmos_kun_rs::kun_digest::DIGEST_BYTES]),
        "path2-extend" => proof.queries[0][0].path2.push([0u8; harmos_kun_rs::kun_digest::DIGEST_BYTES]),
        "drop-query" => {
            proof.queries.remove(0);
        }
        "duplicate-query" => {
            let query = proof.queries[0].clone();
            proof.queries.push(query);
        }
        "drop-round" => {
            proof.queries[0].remove(0);
        }
        "duplicate-round" => {
            let round = proof.queries[0][0].clone();
            proof.queries[0].push(round);
        }
        "empty-queries" => proof.queries.clear(),
        "drop-root" => {
            proof.roots.remove(0);
        }
        "duplicate-root" => {
            let root = proof.roots[0];
            proof.roots.push(root);
        }
        "n0-double" => proof.n0 *= 2,
        "n0-half" => proof.n0 /= 2,
        "n0-invalid" => proof.n0 = 3,
        other => return Err(format!("unknown mutation: {other}")),
    }
    Ok(())
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 4 {
        eprintln!(
            "usage: kun_fri roots <N> <Q> <evals...> | full <N> <Q> <evals...> | \
             accept <N> <Q> <evals...> | mutate <N> <Q> <mutation> <evals...> | \
             tamperq <N> <Q> <round> <which> <newval> <evals...> | \
             tamperf <N> <Q> <pos> <newval> <evals...>"
        );
        std::process::exit(2);
    }

    let mode = args[1].clone();
    let n0: usize = args[2].parse().expect("N");
    let q: usize = args[3].parse().expect("Q");
    if mode == "deeproots" {
        // R5 deep parity vector: deeproots <N> <Q> <S> <evals...>
        // prints "roots_csv | term_values_sp | idxs_csv"
        let s: usize = args[4].parse().expect("S");
        let evals: Vec<u64> = args[5..].iter().map(|a| a.parse().expect("eval")).collect();
        let proof = harmos_kun_rs::fri::prove_deep(&evals, q, s, None).expect("prove_deep");
        let roots: Vec<String> = proof.roots.iter()
            .map(|r| r.iter().map(|b| format!("{:02x}", b)).collect()).collect();
        let finals: Vec<String> = proof.term_values.iter().map(|v| v.to_string()).collect();
        let idxs: Vec<String> = proof.queries.iter().map(|c| c[0].idx.to_string()).collect();
        println!("{} | {} | {}", roots.join(","), finals.join(" "), idxs.join(","));
        return;
    }
    let extra = match mode.as_str() {
        "tamperq" => 3,
        "tamperf" => 2,
        "configured-mutate" => 3,
        "mutate" => 1,
        "configured" => 2,
        _ => 0,
    };

    if args.len() < 4 + extra {
        eprintln!("missing arguments for mode {mode}");
        std::process::exit(2);
    }

    let params: Vec<String> = args[4..4 + extra].to_vec();
    let evals = match parse_evals(&args[4 + extra..]) {
        Ok(v) => v,
        Err(e) => {
            eprintln!("{e}");
            std::process::exit(2);
        }
    };

    if evals.len() != n0 {
        eprintln!("expected {n0} evals, got {}", evals.len());
        std::process::exit(2);
    }

    if mode == "configured" || mode == "configured-mutate" {
        let degree_bound: usize = params[0].parse().expect("D");
        let blowup: usize = params[1].parse().expect("B");
        let cfg = match RawFriConfig::new(n0, degree_bound, blowup, q) {
            Ok(cfg) => cfg,
            Err(e) => {
                eprintln!("{e}");
                std::process::exit(2);
            }
        };
        let mut proof = match prove_configured(&evals, cfg) {
            Ok(p) => p,
            Err(e) => {
                eprintln!("{e}");
                std::process::exit(1);
            }
        };
        if mode == "configured" {
            println!(
                "{}",
                serde_json::to_string(&proof_json_with_accept(
                    &proof,
                    verify_configured(&proof, cfg).unwrap_or(false)
                ))
                .expect("JSON serialization")
            );
            return;
        }
        if let Err(e) = apply_mutation(&mut proof, &params[2]) {
            eprintln!("{e}");
            std::process::exit(2);
        }
        println!(
            "{}",
            if verify_configured(&proof, cfg).unwrap_or(false) {
                1
            } else {
                0
            }
        );
        return;
    }
    let mut proof = match prove(&evals, q) {
        Ok(p) => p,
        Err(e) => {
            eprintln!("{e}");
            std::process::exit(1);
        }
    };

    match mode.as_str() {
        "roots" => {
            let roots_hex: Vec<String> = proof.roots.iter().map(hex_digest).collect();
            let idxs: Vec<String> = proof.queries.iter().map(|c| c[0].idx.to_string()).collect();
            println!(
                "{} | {} | {}",
                roots_hex.join(","),
                format!("{} {}", proof.final_values[0], proof.final_values[1]),
                idxs.join(",")
            );
        }
        "full" => {
            println!(
                "{}",
                serde_json::to_string(&proof_json(&proof)).expect("JSON serialization")
            );
        }
        "accept" => {
            println!(
                "{}",
                if verify(&proof).unwrap_or(false) {
                    1
                } else {
                    0
                }
            );
        }
        "mutate" => {
            if let Err(e) = apply_mutation(&mut proof, &params[0]) {
                eprintln!("{e}");
                std::process::exit(2);
            }
            println!(
                "{}",
                if verify(&proof).unwrap_or(false) {
                    1
                } else {
                    0
                }
            );
        }
        "tamperq" => {
            let round: usize = params[0].parse().expect("round");
            let which: usize = params[1].parse().expect("which");
            let newval: u64 = params[2].parse().expect("newval");
            if round >= proof.queries[0].len() {
                eprintln!("round {round} out of range");
                std::process::exit(2);
            }
            if which == 1 {
                proof.queries[0][round].v1 = newval;
            } else {
                proof.queries[0][round].v2 = newval;
            }
            println!(
                "{}",
                if verify(&proof).unwrap_or(false) {
                    1
                } else {
                    0
                }
            );
        }
        "tamperf" => {
            let pos: usize = params[0].parse().expect("pos");
            let newval: u64 = params[1].parse().expect("newval");
            if pos > 1 {
                eprintln!("final-value position {pos} out of range");
                std::process::exit(2);
            }
            proof.final_values[pos] = newval;
            println!(
                "{}",
                if verify(&proof).unwrap_or(false) {
                    1
                } else {
                    0
                }
            );
        }
        other => {
            eprintln!("unknown mode: {other}");
            std::process::exit(2);
        }
    }
}
