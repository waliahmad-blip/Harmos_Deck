use harmos_kun_rs::fri::{prove, verify};

fn parse_evals(args: &[String]) -> Result<Vec<u64>, String> {
    args.iter()
        .map(|s| {
            s.parse::<u64>()
                .map_err(|e| format!("bad eval '{s}': {e}"))
        })
        .collect()
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 4 {
        eprintln!(
            "usage: kun_fri roots <N> <Q> <evals...> | accept <N> <Q> <evals...> | \
             tamperq <N> <Q> <round> <which> <newval> <evals...> | \
             tamperf <N> <Q> <pos> <newval> <evals...>"
        );
        std::process::exit(2);
    }
    let mode = args[1].clone();
    let n0: usize = args[2].parse().expect("N");
    let q: usize = args[3].parse().expect("Q");

    let (extra, _eval_args) = match mode.as_str() {
        "tamperq" => (3, 4),
        "tamperf" => (2, 4),
        _ => (0, 2),
    };
    let params: Vec<String> = args[4..4 + extra].to_vec();
    let evals = match parse_evals(&args[4 + extra..]) {
        Ok(v) => v,
        Err(e) => { eprintln!("{e}"); std::process::exit(2); }
    };
    if evals.len() != n0 {
        eprintln!("expected {n0} evals, got {}", evals.len());
        std::process::exit(2);
    }

    let mut proof = match prove(&evals, q) {
        Ok(p) => p,
        Err(e) => { eprintln!("{e}"); std::process::exit(1); }
    };

    match mode.as_str() {
        "roots" => {
            let roots_hex: Vec<String> =
                proof.roots.iter().map(|r| harmos_kun_rs::sha256::hex(r)).collect();
            let idxs: Vec<String> =
                proof.queries.iter().map(|c| c[0].idx.to_string()).collect();
            println!("{} | {} | {}", roots_hex.join(","), 
                format!("{} {}", proof.final_values[0], proof.final_values[1]),
                idxs.join(","));
        }
        "accept" => {
            println!("{}", if verify(&proof).unwrap_or(false) { 1 } else { 0 });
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
            println!("{}", if verify(&proof).unwrap_or(false) { 1 } else { 0 });
        }
        "tamperf" => {
            let pos: usize = params[0].parse().expect("pos");
            let newval: u64 = params[1].parse().expect("newval");
            proof.final_values[pos] = newval;
            println!("{}", if verify(&proof).unwrap_or(false) { 1 } else { 0 });
        }
        other => { eprintln!("unknown mode: {other}"); std::process::exit(2); }
    }
}
