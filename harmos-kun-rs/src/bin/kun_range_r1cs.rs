//! kun range r1cs - KUN differential CLI (Rust side of the parity gate).
use harmos_kun_rs::section5_range_r1cs::{
    constraint_counts, limb_constraint_counts, lookup_constraint_counts,
    lookup_count, verify_witness, witness_assignment,
};

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 3 {
        eprintln!("usage: kun_range_r1cs counts <n> | limb_counts <n> <l> | lookup_counts <n> <l> | check <n> <value>");
        std::process::exit(2);
    }
    match args[1].as_str() {
        "counts" => {
            let n: usize = args[2].parse().expect("n");
            let (muls, linears) = constraint_counts(n).expect("counts");
            println!("{muls} {linears}");
        }
        "limb_counts" => {
            let n: usize = args[2].parse().expect("n");
            let l: usize = args[3].parse().expect("l");
            let (muls, linears, k) = limb_constraint_counts(n, l).expect("counts");
            println!("{muls} {linears} {k}");
        }
        "lookup_counts" => {
            let n: usize = args[2].parse().expect("n");
            let l: usize = args[3].parse().expect("l");
            let (muls, linears, k) = lookup_constraint_counts(n, l).expect("counts");
            println!("{muls} {linears} {k}");
        }
        "lookup_count" => {
            let n: usize = args[2].parse().expect("n");
            let l: usize = args[3].parse().expect("l");
            let k = lookup_count(n, l).expect("count");
            println!("{k}");
        }
        "check" => {
            let n: usize = args[2].parse().expect("n");
            let value: u128 = args[3].parse().expect("value");
            match witness_assignment(value, n) {
                Ok(w) => {
                    let ok = verify_witness(value, n, &w, 0.0).unwrap_or(false);
                    println!("{}", if ok { 1 } else { 0 });
                }
                Err(_) => println!("0"),
            }
        }
        other => { eprintln!("unknown mode: {other}"); std::process::exit(2); }
    }
}
