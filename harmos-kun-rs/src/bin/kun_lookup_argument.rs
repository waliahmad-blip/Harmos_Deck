//! kun lookup argument - KUN differential CLI (Rust side of the parity gate).
use harmos_kun_rs::section5_lookup_argument::{
    constraint_counts, honest_lookup_totals, verify_witness, witness_assignment,
};

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 3 {
        eprintln!("usage: kun_lookup_argument counts <b> | totals <n> <b> | check <beta> <b> <limbs...>");
        std::process::exit(2);
    }
    match args[1].as_str() {
        "counts" => {
            let b: usize = args[2].parse().expect("b");
            let (m, l) = constraint_counts(b).expect("counts");
            println!("{m} {l}");
        }
        "totals" => {
            let n: usize = args[2].parse().expect("n");
            let b: usize = args[3].parse().expect("b");
            let (m, l, s) = honest_lookup_totals(n, b).expect("totals");
            println!("{m} {l} {s}");
        }
        "check" => {
            let beta: f64 = args[2].parse().expect("beta");
            let b: usize = args[3].parse().expect("b");
            let limbs: Vec<usize> = args[4..].iter().map(|s| s.parse().expect("limb")).collect();
            match witness_assignment(&limbs, b, beta) {
                Ok(w) => {
                    let ok = verify_witness(b, limbs.len(), beta, &w, 1e-6).unwrap_or(false);
                    println!("{}", if ok { 1 } else { 0 });
                }
                Err(_) => println!("0"),
            }
        }
        other => { eprintln!("unknown mode: {other}"); std::process::exit(2); }
    }
}
